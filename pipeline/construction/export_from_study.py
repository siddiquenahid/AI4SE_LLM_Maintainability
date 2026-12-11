"""One-time migration: export pairs from the original study workspace into pairs/<pair_id>/.

usage: python3 construction/export_from_study.py --study /path/to/maintainability-study

Reads the study's current registry (stage9-expansion/manifests/effective/: 154 pairs, 176 tasks)
and the stage10 candidates (stage10-tier-a/: 13 pairs, 13 tasks). It never writes to the study tree.

Every file a task refers to is copied under a role-based name (see ROLES), and paths inside the
copied JSON records are rewritten to be relative to the pair or task folder. The run fails if a
referenced file has no role, or if two different files would land on the same name.
pairs/MANIFEST.jsonl records each exported file's sha256 together with its original path and sha256.
The only content changes are path rewrites in JSON records and removal of one sentence from the
stage9 prompts (see PROMPT_SENTENCE).
"""
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAIRS = REPO / 'pairs'
PROMPT_SENTENCE = ' The upstream reference/tests are evidence for the stated interpretation, not an independent universal oracle.'
PATH_RX = re.compile(r'^[\w.@+-]+(/[\w.@+-]+)+$')

# (regex on the field key with variants written as {v}, destination template). First match wins.
# Keys are prefixed with "task." (task record) or "spec." (grader specification).
ROLES = [
    (r'task\.prompt_paths\.{v}', 'prompt.{v}.txt'),
    (r'task\.variant_specific_context_paths\.{v}', 'context.{v}{ext}'),
    (r'task\.contract_paths\.{v}', 'contract.{v}.txt'),
    (r'(task\.private_reference_paths|spec\.reference_paths|spec\.references)\.{v}', 'grading/reference.{v}{ext}'),
    (r'task\.previous_private_reference_paths\.{v}', 'grading/reference-before-review.{v}{ext}'),
    (r'task\.private_reference_patch_paths\.{v}', 'grading/reference.{v}.patch'),
    (r'(task|spec)\.private_upstream_test_paths\.{v}', 'grading/tests/dataset-tests.{v}.py'),
    (r'(task|spec)\.private_active_test_paths\.{v}', 'grading/tests/active-tests.{v}.py'),
    (r'task\.negative_controls\.{v}\.path', 'grading/controls/wrong.{v}{ext}'),
    (r'spec\.controls\.{v}\.(?P<label>\w+)', 'grading/controls/{label}.{v}{ext}'),
    (r'(spec\.expected_observations|spec\.observations|task\.execution_receipts)\.{v}', 'grading/expected/observations.{v}.json'),
    (r'spec\.qualification_pair\.logs\.reference\.{v}', 'grading/expected/reference-run.{v}.json'),
    (r'spec\.qualification_pair\.logs\.starting\.{v}', 'grading/expected/starting-run.{v}.json'),
    (r'spec\.qualification_pair\.reference_paths\.{v}', 'grading/program.{v}.py'),
    (r'(task|spec)\.(region_correspondence|visible_intervention_after_mask)\.{v}\.prefix_path', 'grading/mask/prefix.{v}{ext}'),
    (r'(task|spec)\.(region_correspondence|visible_intervention_after_mask)\.{v}\.suffix_path', 'grading/mask/suffix.{v}{ext}'),
    (r'task\.upstream_request_path', 'grading/upstream-request.json'),
    (r'task\.grading_specification', 'grading/spec.json'),
]
ROLES = [(re.compile('^' + k.replace('{v}', '(?P<v>v[01])') + '$'), d) for k, d in ROLES]
# Provenance-only paths: reports and validation logs from the study tree. Not shipped (history is kept minimal).
UNSHIPPED = re.compile(r'^(spec\.scorer|spec\.validation|task\.validation_results|task\.review_report)$')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def rows(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]

def grader_family(task, origin):
    tt = task['task_type']
    if tt == 'qa':
        return 'qa-json-numeric' if origin == 'stage3-degradation' else 'qa-json-typed'
    return {
        'stage3-degradation': 'java-slice-stage3', 'stage7-swe-expansion': 'java-slice-stage7',
        'stage8-swe-replacement': 'java-slice-stage8', 'stage4-editing': 'python-edit-stage4',
        'review-2026-11-13': 'python-edit-review1113', 'stage6-maintenance-expansion/batch1': 'python-edit-stage6a',
        'stage6-maintenance-expansion/batch2': 'python-edit-stage6b', 'stage9-expansion': 'python-probe-stage9',
    }[origin]

def origin_of(spec_path):
    s = spec_path.split('/')
    return s[0] + ('/' + s[1] if s[0].startswith('stage6') else '')

def answer_format(task, lang):
    return {'qa': 'json', 'feature_edit': 'complete_source', 'bug_repair': 'complete_source',
            'masked_completion': 'code_fragment'}[task['task_type']] + f' ({lang})' * (task['task_type'] != 'qa')

class Exporter:
    def __init__(self, study):
        self.study = study
        self.manifest = []

    def copy(self, src_rel, dest, status='copied-identical', transform=None):
        data = (self.study / src_rel).read_bytes()
        out = transform(data) if transform else data
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.read_bytes() != out:
            raise SystemExit(f'collision: {dest} from {src_rel}')
        dest.write_bytes(out)
        self.manifest.append(dict(path=str(dest.relative_to(REPO)), sha256=sha(out), original_path=src_rel,
                                  original_sha256=sha(data), status=status if out != data else 'copied-identical'))

    def write_json(self, dest, obj, original=None):
        dest.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(obj, indent=1, ensure_ascii=False) + '\n'
        dest.write_text(text)
        self.manifest.append(dict(path=str(dest.relative_to(REPO)), sha256=sha(text.encode()), original_path=original,
                                  original_sha256=sha((self.study / original).read_bytes()) if original else None,
                                  status='rewritten-paths' if original else 'generated'))

    def export_task(self, task, spec, task_dir, extra_files=()):
        """Map every file path in the task record and grader spec to a role file under task_dir."""
        mapping, unshipped = {}, set()

        def walk(o, key):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, f'{key}.{k}')
            elif isinstance(o, list):
                for v in o:
                    walk(v, key + '[]')
            elif isinstance(o, str) and PATH_RX.match(o) and (self.study / o).is_file():
                if UNSHIPPED.match(key):
                    unshipped.add(o)
                    return
                for rx, tmpl in ROLES:
                    m = rx.match(key)
                    if m:
                        g = m.groupdict()
                        dest = tmpl.format(v=g.get('v', ''), label=g.get('label', ''), ext=Path(o).suffix)
                        if o in mapping:
                            return  # first role assigned wins (e.g. a reference used twice)
                        if dest in mapping.values():
                            raise SystemExit(f'{task["task_id"]}: two files map to {dest} (second: {o} via {key})')
                        mapping[o] = dest
                        return
                raise SystemExit(f'{task["task_id"]}: no role for {key} = {o}')

        walk(task, 'task')
        walk(spec, 'spec')
        for src, dest in extra_files:
            mapping[src] = dest
        is_stage9_prompt = task['task_id'].startswith('expand9-')
        for src, dest in mapping.items():
            if dest == 'grading/spec.json':
                continue
            if dest.startswith('prompt.') and is_stage9_prompt:
                def strip(b):
                    t = b.decode()
                    assert t.count(PROMPT_SENTENCE) <= 1, (src, t.count(PROMPT_SENTENCE))
                    return t.replace(PROMPT_SENTENCE, '').encode()
                self.copy(src, task_dir / dest, 'prompt-sentence-removed', strip)
            else:
                self.copy(src, task_dir / dest)

        def rewrite(o):
            if isinstance(o, dict):
                return {k: rewrite(v) for k, v in o.items()}
            if isinstance(o, list):
                return [rewrite(v) for v in o]
            if isinstance(o, str) and o in mapping:
                return mapping[o]
            return o
        return mapping, unshipped, rewrite

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--study', required=True, type=Path)
    a = ap.parse_args()
    study = a.study.resolve()
    ex = Exporter(study)
    tiers = {r['pair_id']: r for r in rows(REPO / 'pairs/tiers.jsonl')}
    stage10_ids = {r['original_id']: r['pair_id'] for r in tiers.values() if r.get('original_id')}
    eff = study / 'stage9-expansion/manifests/effective'
    pairs = rows(eff / 'current-pairs.jsonl')
    tasks = rows(eff / 'current-tasks.jsonl')
    dataset_tests = load_dataset_tests(study)
    for d in PAIRS.iterdir() if PAIRS.exists() else []:
        if d.is_dir():
            shutil.rmtree(d)
    index = []

    def export_pair(p, ptasks, origin_label, rename=None):
        pid = rename or p['pair_id']
        pdir = PAIRS / pid
        lang = 'java' if p['variant_paths']['v0'].endswith('.java') else 'python'
        pmap = {}
        for v in ['v0', 'v1']:
            dest = f'{v}{Path(p["variant_paths"][v]).suffix}'
            ex.copy(p['variant_paths'][v], pdir / dest)
            pmap[p['variant_paths'][v]] = dest
        ex.copy(p['patch_path'], pdir / 'change.patch')
        pmap[p['patch_path']] = 'change.patch'
        tier = tiers[pid]
        task_summaries = []
        for t, spec, extra in ptasks:
            origin = origin_of(t['grading_specification'])
            tdir = pdir / 'tasks' / t['task_type']
            mapping, unshipped, rewrite = ex.export_task(t, spec, tdir, extra)
            family = grader_family(t, origin)
            tid = t['task_id'] if not rename else t['task_id'].replace(p['pair_id'], pid)
            rec = rewrite(t)
            rec.update(task_id=tid, pair_id=pid)
            meta = dict(
                grader=family,
                answer_format=answer_format(t, lang),
                language=lang,
                source_stage=origin_label or origin,
                original_task_id=t['task_id'],
                recommended=tid in tier['usable_tasks'],
                test_origin=classify_tests(t, spec, family, p, dataset_tests, study),
                prompt_edits=(['Removed the sentence "' + PROMPT_SENTENCE.strip() + '" (decision 2026-11-16).']
                              if any(m['status'] == 'prompt-sentence-removed' and m['path'].startswith(str((tdir).relative_to(REPO)) + '/prompt.')
                                     for m in ex.manifest) else []),
                unshipped_provenance_paths=sorted(unshipped),
                note='Paths in this file and grading/spec.json are relative to this task folder. '
                     'Paths that still start with "stage" or "review-" point into the original study workspace and are not shipped.',
            )
            ex.write_json(tdir / 'task.json', dict(meta, record=rec), None)
            ex.write_json(tdir / 'grading/spec.json', rewrite(spec), t['grading_specification'])
            task_summaries.append(dict(task_id=tid, task_type=t['task_type'], grader=family, recommended=meta['recommended']))
        prec = {k: v for k, v in p.items()}
        prec.update(pair_id=pid, variant_paths={v: pmap[p['variant_paths'][v]] for v in ['v0', 'v1']}, patch_path='change.patch')
        if 'rejected_attempt' in prec:
            prec['rejected_attempt'] = '(not shipped) ' + prec['rejected_attempt']
        meta = dict(pair_id=pid, original_pair_id=p['pair_id'], dataset=tier['dataset'], language=lang,
                    base_id=p.get('base_id'), factor=p.get('factor'), tier=tier['tier'], tier_reason=tier['reason'],
                    tier_condition=tier['condition'], review_count=tier['review_count'],
                    tier_note='Tier = one reviewer\'s recommendation; see docs/TIERS.md.',
                    tasks=task_summaries,
                    note='Paths starting with "stage" or "review-" inside "record" point into the original study workspace and are not shipped.')
        ex.write_json(pdir / 'pair.json', dict(meta, record=prec))
        index.append(dict(pair_id=pid, dataset=tier['dataset'], language=lang, tier=tier['tier'],
                          tasks=[s['task_type'] for s in task_summaries]))

    by_pair = {}
    for t in tasks:
        spec_path = study / t['grading_specification']
        spec = json.loads(spec_path.read_text()) if spec_path.suffix == '.json' else {}
        by_pair.setdefault(t['pair_id'], []).append((t, spec, ()))
    for p in pairs:
        export_pair(p, by_pair[p['pair_id']], None)
    for ds in ['mbpp', 'swe']:
        base = study / f'stage10-tier-a/{ds}'
        st = {t['pair_id']: t for t in rows(base / 'manifests/tasks.jsonl')}
        for p in rows(base / 'manifests/pairs.jsonl'):
            t = st[p['pair_id']]
            spec = json.loads((study / t['grading_specification']).read_text())
            extra = []
            if ds == 'swe':
                for v in ['v0', 'v1']:
                    extra.append((f'stage10-tier-a/swe/harnesses/{p["pair_id"]}/{v}.java', f'grading/key-derivation/driver.{v}.java'))
            export_pair(p, [(t, spec, tuple(extra))], 'stage10-tier-a', stage10_ids[p['pair_id']])
    (PAIRS / 'index.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in sorted(index, key=lambda r: r['pair_id'])))
    (PAIRS / 'MANIFEST.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in ex.manifest))
    verify(ex, study)
    print(f'exported {len(index)} pairs, {sum(len(r["tasks"]) for r in index)} tasks, {len(ex.manifest)} files')

def verify(ex, study):
    bad = [m for m in ex.manifest if m['status'] == 'copied-identical' and m['sha256'] != m['original_sha256']]
    assert not bad, bad[:3]
    removed = [m for m in ex.manifest if m['status'] == 'prompt-sentence-removed']
    for m in removed:
        assert PROMPT_SENTENCE.strip() not in (REPO / m['path']).read_text()
    assert len(removed) == 100, len(removed)  # 50 stage9 QA/edit/repair tasks x 2 variants; prompts-r2 never had it
    print('verified: copied files match originals; prompts with sentence removed:', len(removed))

# ---------------------------------------------------------------- test origin

def load_dataset_tests(study):
    import ast as _ast
    D = {}
    for f in ['canitedit', 'humanevalfix-python', 'humaneval-plus', 'mbpp-plus']:
        p = study / f'data/processed/{f}.jsonl'
        for l in p.read_text().splitlines():
            r = json.loads(l)
            if 'tests' in r:
                D[r['id']] = dict(tests=r['tests'])
            else:
                u = r['upstream'] if isinstance(r['upstream'], dict) else _ast.literal_eval(r['upstream'])
                D[r['id']] = dict(tests=u.get('test') or u.get('assertion'), base_input=u.get('base_input'),
                                  plus_input=u.get('plus_input'))
    return D

STUDY_CHECKS = {
    'qa-json-numeric': 'Answer key: a JSON object written by the study, derived by executing v0/v1 on study-chosen inputs. Grading compares the parsed answer with the key (numbers within 1e-9; int/float interchangeable). No dataset tests are used.',
    'qa-json-typed': 'Answer key: a JSON object written by the study, derived by executing v0/v1 on study-chosen inputs (for SWE: study-written Java drivers with study-written collaborator stubs). Grading compares the parsed answer with the key using exact typed equality; duplicate keys rejected. No dataset tests are used.',
    'java-slice-stage3': 'The completed Java source is compiled with study-written collaborator stubs and a study-written driver (generated by the vendored stage2 java_checks.py); its outputs must equal those of the original variant. No dataset tests (SWE-Refactor ships none for these slices).',
    'java-slice-stage7': 'The completed method slice is compiled with study-written stubs and driver (vendored stage7 java_checks.py) and its records must equal grading/expected/observations.<v>.json. No dataset tests.',
    'java-slice-stage8': 'Same approach as stage7 with the stage8 harness (vendored stage8 java_checks.py). No dataset tests.',
    'python-edit-stage4': 'Two parts: (1) the dataset\'s own tests (grading/tests/dataset-tests.<v>.py, byte-identical to the dataset); (2) study-written behavior checks for the profile_key in the vendored stage4 profiles.py (preservation of existing behavior and the requested change).',
    'python-edit-review1113': 'Same as python-edit-stage4 with the revised review-2026-11-13 profiles (profiles_overlay.py).',
    'python-edit-stage6a': 'Two parts: (1) the dataset\'s own tests (grading/tests/dataset-tests.<v>.py, byte-identical to the dataset); (2) study-written observation cases for the profile_key in the vendored stage6 batch1 profiles.',
    'python-edit-stage6b': 'Two parts: (1) the dataset\'s tests as the grader runs them (grading/tests/active-tests.<v>.py; identical to the dataset copy dataset-tests.<v>.py except where noted); (2) study-written observation cases for the profile_key in the vendored stage6 batch2 profiles.py.',
    'python-probe-stage9': 'Two parts: (1) the dataset\'s own assertion script, run unmodified (grading/spec.json -> qualification_pair.spec.tests); (2) probe cases (qualification_pair.cases) whose observed results must equal the recorded reference run. Each probe is labeled by origin below.',
}

def classify_tests(t, spec, family, p, D, study):
    out = dict(summary=STUDY_CHECKS[family], dataset_tests=None, study_checks=None)
    if family.startswith('python-edit'):
        files = {}
        for key, label in [('private_upstream_test_paths', 'dataset-tests'), ('private_active_test_paths', 'active-tests')]:
            for v, path in (t.get(key) or {}).items():
                up = D.get(p['base_id'], {}).get('tests')
                s = (study / path).read_text()
                files[f'grading/tests/{label}.{v}.py'] = ('identical to dataset tests' if s == up else
                                                          'MODIFIED by the study (differs from dataset tests)')
        out['dataset_tests'] = files
        out['study_checks'] = f'profile_key={t.get("profile_key")!r} in the vendored {family} profiles'
    elif 'qualification_pair' in spec:  # stage9 QA / probe tasks
        q = spec['qualification_pair']
        s = q['spec']
        rec = D.get(s['upstream_id']) or D.get(s['upstream_id'].replace('humanevalfix-python/', 'humanevalfix-python/Python/'))
        up = rec and rec.get('tests')
        out['dataset_tests'] = {'qualification_pair.spec.tests': 'identical to dataset tests' if s['tests'] == up else
                                'MODIFIED or not matched to the dataset record'}
        src = rec or {}
        if s['dataset'] == 'humanevalfix-python':
            # HumanEvalFix problems are HumanEval problems; EvalPlus (HumanEval+) holds their base/plus inputs.
            src = D.get('humaneval-plus/HumanEval/' + str(s['number'])) or {}
        base = [json.dumps(x) for x in src.get('base_input') or []]
        plus = set(json.dumps(x) for x in src.get('plus_input') or [])
        labels = {}
        for c in q['cases']:
            if 'args' in c:
                a = json.dumps(c['args'])
                labels[c['id']] = ('dataset base_input' if a in base else 'dataset plus_input' if a in plus else 'study-authored') + (' (from HumanEval+)' if s['dataset'] == 'humanevalfix-python' and (a in base or a in plus) else '')
            else:
                labels[c['id']] = 'study-authored'
        if family.startswith('qa-'):
            ids = spec.get('case_ids') or list(labels)
            out['dataset_tests'] = None
            out['study_checks'] = {'question_input_origin': {i: labels[i] for i in ids if i in labels},
                                   'note': 'Q&A questions are calls on these inputs; the answer key was produced by executing v0/v1.'}
        else:
            out['study_checks'] = {'probe_case_origin': labels}
    return out

if __name__ == '__main__':
    main()

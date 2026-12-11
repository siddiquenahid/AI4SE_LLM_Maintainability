"""Build the generated variant pairs (proposal section 4): original + one variant per maintainability property.

  cd swebench_featbench/pipeline
  construction/variants/.venv/bin/python construction/variants/build.py            # validate only -> report
  construction/variants/.venv/bin/python construction/variants/build.py --write    # also write pairs/gen-*/ + cohort
Reads the source pairs, tiers and graders of the main repository; writes pairs/gen-* and cohorts/generated.txt into
swebench_featbench/pipeline/ (which swebench_featbench/pipeline/run.py adds to the main repository).

Sources: the 50 usable Python bug-repair / feature-edit originals (v0 of their existing pair). For each original and
each transformation in transforms.TRANSFORMS:
  1. make the variant of the original, and the same transformation of the task's reference solution;
  2. keep the variant only if ALL checks pass (otherwise it is skipped and the reason is recorded):
     a. it compiles;
     b. grader equivalence: graded as an answer to the original task, the variant gets exactly the same verdict and
        per-case details as the original (a repair variant still shows the target bug and adds no failure; a feature
        variant keeps existing behavior and still fails the new acceptance checks);
     c. the transformed reference passes the task (the task stays solvable; its answer key comes from execution);
     d. differential test (diff_test.py): original vs variant, and reference vs transformed reference, give the same
        observations on every recorded and mutated input;
     e. the transformation does not remove or rename an identifier that the task's request text names (checked after
        the fact; the request never steers the transformation).
Writes construction/variants/report.json (every attempt and its outcome). With --write also pairs/gen-<t>-<base>/
(v0 = original, v1 = variant; grading material reused from the source task, v1 references/controls generated),
and cohorts/generated.txt. Needs libcst (requirements.lock). Runs trusted benchmark code without a sandbox.
"""
import argparse, concurrent.futures, difflib, hashlib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]       # swebench_featbench/pipeline/: the generated pairs and their cohort are written here
REPO = OUT.parents[1]       # the main repository: source pairs, tiers and graders (read only)
if OUT.name != 'pipeline' or OUT.parent.name != 'swebench_featbench':
    raise SystemExit('run this file from swebench_featbench/pipeline/construction/variants/, not from a copy')
sys.path.insert(0, str(HERE))
import transforms as T  # noqa: E402

PY = sys.executable  # graders and the differential test are standard-library code; one interpreter (>= 3.12) for all
VOLATILE = re.compile(r'rss|resource|limits|python|platform|seconds|peak|elapsed|duration|time', re.I)
SLUG = {'naming': 'naming', 'control_flow': 'control-flow', 'decomposition': 'decomposition', 'duplication': 'duplication'}
FACTOR = {'naming': 'generated: descriptive local names -> neutral names (v1, v2, ...)',
          'control_flow': 'generated: conditions nested more deeply (split and-conditions, elif -> else-if, guards -> else)',
          'decomposition': 'generated: single-use helper functions inlined into their caller',
          'duplication': 'generated: multi-use helper logic copied into every caller'}


def sources():
    tiers = {json.loads(l)['pair_id']: json.loads(l) for l in (REPO / 'pairs/tiers.jsonl').read_text().splitlines() if l}
    out = []
    for pj in sorted((REPO / 'pairs').glob('*/pair.json')):
        p = json.loads(pj.read_text())
        if p['language'] != 'python' or not tiers.get(p['pair_id'], {}).get('usable'):
            continue
        for t in p['tasks']:
            if t['task_type'] in ('bug_repair', 'feature_edit') and t.get('recommended'):
                out.append(dict(pair=p, task=t, task_dir=pj.parent / 'tasks' / t['task_type']))
    return out


def base_slug(base_id):
    d, _, n = base_id.rpartition('/')
    return ('c' if d.startswith('canitedit') else 'h' if 'humanevalfix' in d else d.split('/')[0]) + n


def grade(task_dir, text, tmp):
    f = Path(tmp) / f'answer-{hashlib.sha1(text.encode()).hexdigest()[:12]}.txt'
    f.write_text(text)
    r = subprocess.run([PY, '-B', str(REPO / 'graders/grade.py'), str(task_dir), 'v0', str(f)],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return {'grading_error': r.stderr[-1500:]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def normalized(x):
    if isinstance(x, dict):
        return {k: normalized(v) for k, v in sorted(x.items()) if not VOLATILE.search(k)}
    if isinstance(x, list):
        return [normalized(v) for v in x]
    return x


def test_sources(task_dir, tmp):
    """Dataset test code + probe snippets for the differential test (written to files)."""
    files = sorted(str(p) for p in (task_dir / 'grading/tests').glob('*.v0.py')) if (task_dir / 'grading/tests').exists() else []
    spec = json.loads((task_dir / 'grading/spec.json').read_text())
    q = spec.get('qualification_pair')
    if q:
        entry = q['spec']['entry']
        snippets = [q['spec']['tests']] + [c['probe'] if 'probe' in c else f'{entry}(*{c["args"]!r})' for c in q['cases']]
        for i, s in enumerate(snippets):
            f = Path(tmp) / f'probe{i}.py'
            f.write_text(s)
            files.append(str(f))
    return files


def differential(a_src, b_src, tests, tmp, tag):
    d = Path(tmp) / f'diff-{tag}'
    d.mkdir()
    (d / 'a.py').write_text(a_src)
    (d / 'b.py').write_text(b_src)
    env = {'PYTHONHASHSEED': '0', 'PATH': '/usr/bin:/bin'}
    dt = str(HERE / 'diff_test.py')
    r = subprocess.run([PY, '-B', dt, 'record', 'a.py', 'cases.pkl', *tests], cwd=d, capture_output=True, text=True,
                       timeout=600, env=env)
    if r.returncode != 0:
        return dict(equal=False, reason='record failed', stderr=r.stderr[-800:])
    info = json.loads(r.stdout.strip().splitlines()[-1])
    for prog, out in (('a.py', 'a.json'), ('b.py', 'b.json')):
        r = subprocess.run([PY, '-B', dt, 'replay', prog, 'cases.pkl', out], cwd=d, capture_output=True, text=True,
                           timeout=900, env=env)
        if r.returncode != 0:
            return dict(equal=False, reason=f'replay failed ({prog})', stderr=r.stderr[-800:])
    sys.path.insert(0, str(HERE))
    from diff_test import compare
    return {**info, **compare(d / 'a.json', d / 'b.json')}


def names_removed(t, info, src, var):
    """Identifiers the transformation took away from the code."""
    if t == 'naming':
        return [r['old'] for r in info.get('renamed', [])]
    if t in ('decomposition', 'duplication'):
        # every inlined helper counts: a kept public helper no longer controls the behavior the request may ask about
        return list(info.get('helpers', []))
    return []


def names_code(name, text):
    """Does the request refer to this identifier as code? Plain words (key, day, file) do not count: only names that
    look like identifiers (underscore, digit, inner capital) or that are quoted or in backticks."""
    if not re.search(r'\b' + re.escape(name) + r'\b', text):
        return False
    if re.search(r'[_0-9]|[a-z][A-Z]', name):
        return True
    return bool(re.search(r'[`\'"]' + re.escape(name) + r'[`\'"(]', text))


def attempt(s, t):
    p, task, task_dir = s['pair'], s['task'], s['task_dir']
    rec = json.loads((task_dir / 'task.json').read_text())['record']
    src = (REPO / 'pairs' / p['pair_id'] / 'v0.py').read_text()
    ref = (task_dir / rec['private_reference_paths']['v0']).read_text()
    out = dict(source_pair=p['pair_id'], source_task=task['task_id'], base_id=p['base_id'], dataset=p['dataset'],
               task_type=task['task_type'], transform=t, pair_id=f'gen-{SLUG[t]}-{base_slug(p["base_id"])}')
    try:
        var, info = T.apply(t, src)
    except Exception as e:
        return {**out, 'status': 'transform_error', 'reason': f'{type(e).__name__}: {e}'[:300]}
    out['transform_info'] = info
    if not info['applied']:
        return {**out, 'status': 'not_applicable'}
    try:
        ref_var, rinfo = T.apply(t, ref)
    except Exception as e:
        return {**out, 'status': 'rejected', 'reason': f'reference transform error: {type(e).__name__}: {e}'[:300]}
    out['reference_transform_info'] = rinfo
    checks = {}
    try:
        compile(var, 'variant.py', 'exec')
        compile(ref_var, 'reference.py', 'exec')
        checks['compiles'] = True
    except SyntaxError as e:
        return {**out, 'status': 'rejected', 'reason': f'does not compile: {e}', 'checks': checks}
    with tempfile.TemporaryDirectory(prefix='variant-') as tmp:
        g0, g1, gr = grade(task_dir, src, tmp), grade(task_dir, var, tmp), grade(task_dir, ref_var, tmp)
        same = ('grading_error' not in g0 and 'grading_error' not in g1 and g0['passed'] == g1['passed']
                and normalized(g0['details']) == normalized(g1['details']))
        checks['grader_equivalence'] = same
        checks['original_passes'] = g0.get('passed')
        checks['transformed_reference_passes'] = bool(gr.get('passed'))
        tests = test_sources(task_dir, tmp)
        d1 = differential(src, var, tests, tmp, 'program')
        d2 = differential(ref, ref_var, tests, tmp, 'reference') if rinfo['applied'] else dict(equal=True, note='reference unchanged')
        checks['differential_program'] = {k: v for k, v in d1.items() if k != 'first_mismatch'}
        checks['differential_reference'] = {k: v for k, v in d2.items() if k != 'first_mismatch'}
    instr = rec.get('instruction', '')
    named = sorted({n for n in names_removed(t, info, src, var) if names_code(n, instr)})
    checks['request_names_kept'] = not named
    reasons = []
    if not same:
        reasons.append('grader verdict/details differ from the original'
                       + (f' ({g1.get("grading_error", "")[:200]})' if 'grading_error' in g1 else ''))
    if g0.get('passed'):
        reasons.append('original already passes its task (nothing to repair)')
    if not gr.get('passed'):
        reasons.append('transformed reference does not pass')
    if not d1.get('equal'):
        reasons.append(f'differential test (program): {d1.get("reason") or str(d1.get("mismatches")) + " mismatches"}')
        out['first_mismatch_program'] = d1.get('first_mismatch')
    if not d2.get('equal'):
        reasons.append(f'differential test (reference): {d2.get("reason") or str(d2.get("mismatches")) + " mismatches"}')
    if named:
        reasons.append(f'removes identifiers named in the request: {named}')
    if d1.get('compared', 1) == 0:
        reasons.append('differential test compared no inputs')
    out.update(checks=checks, status='rejected' if reasons else 'accepted', reasons=reasons)
    out['_variant'], out['_reference_variant'] = var, ref_var
    return out


# ----------------------------------------------------------------------------------------------- writing
def remap_v1(o, v1_paths):
    """In every {"v0": path, "v1": path} map: v1 -> the generated file for prompts/contexts/references, else v0's file."""
    if isinstance(o, dict):
        if set(o) >= {'v0', 'v1'} and isinstance(o['v0'], str) and isinstance(o['v1'], str):
            o = dict(o)
            o['v1'] = v1_paths.get(o['v0'], o['v0'])
            return o
        return {k: remap_v1(v, v1_paths) for k, v in o.items()}
    if isinstance(o, list):
        return [remap_v1(v, v1_paths) for v in o]
    return o


def referenced(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from referenced(v)
    elif isinstance(o, list):
        for v in o:
            yield from referenced(v)
    elif isinstance(o, str) and o.startswith(('grading/', 'prompt.', 'context.')):
        yield o


def write_pair(a):
    src_pair = json.loads((REPO / 'pairs' / a['source_pair'] / 'pair.json').read_text())
    task_type = a['task_type']
    sdir = REPO / 'pairs' / a['source_pair'] / 'tasks' / task_type
    pdir = OUT / 'pairs' / a['pair_id']
    if pdir.exists():
        shutil.rmtree(pdir)
    tdir = pdir / 'tasks' / task_type
    src = (REPO / 'pairs' / a['source_pair'] / 'v0.py').read_text()
    var = a['_variant']
    tdir.mkdir(parents=True)
    (pdir / 'v0.py').write_text(src)
    (pdir / 'v1.py').write_text(var)
    (pdir / 'change.patch').write_text(''.join(difflib.unified_diff(src.splitlines(True), var.splitlines(True),
                                                                   'v0.py', 'v1.py')))
    task = json.loads((sdir / 'task.json').read_text())
    spec = json.loads((sdir / 'grading/spec.json').read_text())
    rec = task['record']
    ref_v0 = rec['private_reference_paths']['v0']
    v1_paths = {rec['prompt_paths']['v0']: 'prompt.v1.txt', ref_v0: 'grading/reference.v1.py',
                rec['variant_specific_context_paths']['v0']: 'context.v1.py'}
    # copy only what the v0 side and the (remapped) v1 side reference
    rec2 = remap_v1(rec, v1_paths)
    spec2 = remap_v1(spec, v1_paths)
    for rel in set(referenced(rec2)) | set(referenced(spec2)) | {'grading/spec.json'}:
        f = sdir / rel
        if f.exists() and rel not in v1_paths.values():
            (tdir / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, tdir / rel)
    for d in ('tests', 'expected'):  # whole dataset-test / expected-log folders, v0 files only
        if (sdir / 'grading' / d).exists():
            for f in (sdir / 'grading' / d).iterdir():
                if '.v1.' not in f.name and not (tdir / 'grading' / d / f.name).exists():
                    (tdir / 'grading' / d).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, tdir / 'grading' / d / f.name)
    prompt0 = (sdir / rec['prompt_paths']['v0']).read_text()
    assert prompt0.count(src) == 1, f'{a["pair_id"]}: program text not found exactly once in the prompt'
    (tdir / 'prompt.v0.txt').write_text(prompt0)
    (tdir / 'prompt.v1.txt').write_text(prompt0.replace(src, var))
    (tdir / 'context.v0.py').write_text(src)
    (tdir / 'context.v1.py').write_text(var)
    (tdir / 'grading/reference.v1.py').write_text(a['_reference_variant'])
    controls = tdir / 'grading/controls'
    controls.mkdir(exist_ok=True)
    for f in ((sdir / 'grading/controls').iterdir() if (sdir / 'grading/controls').exists() else []):
        if '.v0.' in f.name:
            shutil.copy2(f, controls / f.name)
    (controls / 'wrong.v1.py').write_text(var)  # the unchanged variant does not solve the task
    if not (controls / 'wrong.v0.py').exists():
        (controls / 'wrong.v0.py').write_text(src)
    for k in ('region_correspondence', 'reference_hashes', 'measurements', 'negative_controls', 'review_report',
              'review_status', 'model_experiment_status', 'unshipped_provenance_paths'):
        rec2.pop(k, None)
    rec2.update(task_id=f'{a["pair_id"]}/{task_type}', pair_id=a['pair_id'],
                negative_controls={'v0': {'path': 'grading/controls/wrong.v0.py', 'fault': 'unchanged original'},
                                   'v1': {'path': 'grading/controls/wrong.v1.py', 'fault': 'unchanged variant'}},
                generated_from=a['source_task'],
                reference_hashes={v: hashlib.sha256((tdir / p).read_bytes()).hexdigest()
                                  for v, p in rec2['private_reference_paths'].items()})
    if 'region_correspondence' in spec2:
        spec2.pop('region_correspondence')
    task.update(record=rec2, original_task_id=a['source_task'], recommended=True, prompt_edits=[],
                note='Generated by construction/variants/build.py from ' + a['source_task'] + '. v0 = the original program,'
                     ' v1 = the variant; grading material is the source task\'s v0 material (behavior is identical).')
    task.pop('unshipped_provenance_paths', None)
    (tdir / 'task.json').write_text(json.dumps(task, indent=1) + '\n')
    (tdir / 'grading/spec.json').write_text(json.dumps(spec2, indent=1) + '\n')
    pair = dict(pair_id=a['pair_id'], original_pair_id=a['source_pair'], dataset=src_pair['dataset'], language='python',
                base_id=src_pair['base_id'], factor=FACTOR[a['transform']], tier='G',
                tier_reason='Generated variant; accepted by the automatic checks in construction/variants/build.py '
                            '(grader equivalence, transformed reference passes, differential test). Not hand-reviewed.',
                tier_condition='', review_count=0, tier_note='Tier G = generated and machine-validated; see docs/VARIANTS.md.',
                tasks=[dict(task_id=f'{a["pair_id"]}/{task_type}', task_type=task_type, grader=task['grader'],
                            recommended=True)],
                note='Generated pair. v0 is byte-identical to the v0 of ' + a['source_pair'] + '.',
                record=dict(pair_id=a['pair_id'], base_id=src_pair['base_id'], variant_ids=['v0', 'v1'],
                            variant_paths={'v0': 'v0.py', 'v1': 'v1.py'}, factor=FACTOR[a['transform']],
                            transformation=a['transform'], transformation_info=a['transform_info'],
                            construction_intent=f'generated_{a["transform"]}',
                            construction_method='construction/variants/transforms.py (LibCST); checks in build.py',
                            declared_baseline=a['source_pair'] + '/v0', source_modified_by_study=True,
                            patch_path='change.patch',
                            patch_hash=hashlib.sha256((pdir / 'change.patch').read_bytes()).hexdigest(),
                            checks=a['checks']))
    (pdir / 'pair.json').write_text(json.dumps(pair, indent=1) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--only', help='comma-separated source pair ids (debugging)')
    args = ap.parse_args()
    srcs = sources()
    if args.only:
        srcs = [s for s in srcs if s['pair']['pair_id'] in args.only.split(',')]
    work = [(s, t) for s in srcs for t in T.TRANSFORMS]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as ex:
        results = list(ex.map(lambda st: attempt(*st), work))
    report = [{k: v for k, v in r.items() if not k.startswith('_')} for r in results]
    (HERE / 'report.json').write_text(json.dumps(report, indent=1) + '\n')
    summary = {}
    for r in results:
        summary.setdefault(r['transform'], {}).setdefault(r['status'], 0)
        summary[r['transform']][r['status']] += 1
    print(json.dumps(summary, indent=1))
    for r in results:
        if r['status'] in ('rejected', 'transform_error'):
            print('REJECTED', r['pair_id'], '|', '; '.join(r.get('reasons') or [r.get('reason', '')]))
    if args.write:
        for old in (OUT / 'pairs').glob('gen-*'):
            shutil.rmtree(old)
        accepted = [r for r in results if r['status'] == 'accepted']
        for r in accepted:
            write_pair(r)
        (OUT / 'cohorts/generated.txt').write_text(
            '# Generated variant pairs (construction/variants/build.py); one per accepted (original, transformation).\n'
            + ''.join(f'{r["pair_id"]}\n' for r in sorted(accepted, key=lambda r: r['pair_id'])))
        print(f'wrote {len(accepted)} pairs and cohorts/generated.txt')


if __name__ == '__main__':
    main()

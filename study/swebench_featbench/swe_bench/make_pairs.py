"""Write the SWE-bench variants as pairs in the main repository's layout (pairs/<pair_id>/v0.py, v1.py, ...).

  construction/variants/.venv/bin/python swebench_featbench/swe_bench/make_pairs.py --inputs DIR [--only ID,ID]

DIR/<instance_id>.json holds the files the task's fix touches, at the base commit, and the functions that the
original's traced test run calls (variants_llm/prepare.py output; for the 25 SWE-bench tasks of the earlier set:
swebench_featbench/variants_llm/work/inputs). For every task, rule (rules.TRANSFORMS) and changed file:
  pairs/swebench-<instance_id>-<rule>[-<file stem>]/
    v0.py         the original file
    v1.py         the variant: the rule applied inside the functions the tests call (the confirmed scope of
                  variants/repo_variants.py, so the differential test can check every change)
    change.patch  v0 -> v1
    pair.json     dataset, rule, file, base commit, the rewrites made, the scope, and the check status
The file stem is added only when the variant changes more than one file of the task (with parent folders when two
changed files have the same stem: -base-client, -postgresql-client).

Whether v1 behaves like v0 is decided by the 5 checks on a lab machine (the task's tests, the transformed
reference, the differential test, ...). Their result is read from the lab runs whose variant is byte-identical to
v1 (earlier_check); without one, pair.json says "not checked yet".
An accepted pair of a task whose fix touches one file also gets tasks/bug_repair/ (prompt and grading, task_files.py)
and goes into cohorts/: swebench-oneshot.txt (file + issue fit the one-shot prompt) and swebench-agent.txt (all of them).
Accepted pairs of tasks whose fix touches several files get no tasks/ folder: the repo-tests grader replaces one file.

Model-made variants (Claude Haiku 5.5, ../variants_llm/) checked by a lab run (variants_runs/swe-llm-*/variants,
`run.py repo-variants --llm-gen`) become pairs the same way: pairs/swebench-<instance_id>-<property>-haiku[-<file>]/,
v1 = v0 with that run's checked variant.patch, construction_intent llm_generated_<property> (their own analysis
groups llm-*), cohorts swebench-haiku-oneshot.txt and swebench-haiku-agent.txt.
"""
import argparse, difflib, json, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SF = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SF / 'variants'))
import rules  # noqa: E402
import task_files  # noqa: E402
import repo_variants as R  # noqa: E402


class _Whole:
    TRANSFORMS = rules.TRANSFORMS
    apply = staticmethod(rules.apply)


class _Scoped:
    apply = staticmethod(rules.apply_scoped)


R.T, R.S = _Whole, _Scoped      # the confirmed-scope code of repo_variants.py, with this run's rules
# Tasks whose files hold values tools/check_private.py refuses (public benchmark text that looks private: e-mails in
# copyright comments, an example home path in a docstring). Their pairs are git-ignored (../.gitignore), so they stay
# out of the cohorts: a clone without them must still validate. Listed in pairs/not-in-git.txt.
NOT_IN_GIT = {'pylint-dev__pylint-4970', 'sphinx-doc__sphinx-10466', 'django__django-16454'}
OUT = HERE / 'pairs'
COHORTS = HERE / 'cohorts'
SLUG = {'naming': 'naming', 'control_flow_extended': 'control-flow', 'decomposition': 'decomposition',
        'duplication': 'duplication'}
TIER_NOTE = {'G': 'Tier G = generated and machine-validated (the 5 checks); not hand-reviewed.',
             'rejected': 'Rejected by the 5 checks: not usable; kept for the record.',
             'draft': 'Draft: generated, the 5 checks have not run yet; not usable.'}
FACTOR = {'naming': 'generated: descriptive local names -> neutral names (v1, v2, ...)',
          'control_flow_extended': 'generated: control flow made harder to follow (8 rewrites, see rules.py)',
          'decomposition': 'generated: single-use helpers inlined into their caller',
          'duplication': 'generated: multi-use helpers copied into every caller'}


def stable(x):
    """The rules' details with dict keys and string lists sorted (the rules collect some of them in sets, so their
    order changes from run to run); lists of records (e.g. naming's old -> new list) keep their order."""
    if isinstance(x, dict):
        return {k: stable(x[k]) for k in sorted(x)}
    if isinstance(x, list):
        return sorted(x) if all(isinstance(v, str) for v in x) else [stable(v) for v in x]
    return x


HAIKU = ('naming', 'control_flow', 'decomposition', 'duplication')    # variants_llm/ properties
HAIKU_SLUG = {'naming': 'naming', 'control_flow': 'control-flow', 'decomposition': 'decomposition',
              'duplication': 'duplication'}
HAIKU_FACTOR = {'naming': 'model-made (Claude Haiku 5.5): descriptive local names -> short generic names',
                'control_flow': 'model-made (Claude Haiku 5.5): control flow made harder to follow (the 8 rewrites)',
                'decomposition': 'model-made (Claude Haiku 5.5): helpers used once inlined into their caller',
                'duplication': 'model-made (Claude Haiku 5.5): helpers used several times copied into every caller'}
GEN = SF / 'variants_llm/work/swe-full-gen'     # generate.py output (git-ignored): prompt version and model notes


def haiku_check(iid, prop):
    """The newest lab check of the model-made variant (variants_runs/swe-llm-*/variants, variants_llm/llm_checks.py)."""
    found = None
    for root in sorted(SF.glob('variants_runs/swe-llm-*/variants')):
        d = root / iid / prop
        if (d / 'check.json').exists():
            found = d
    return found


def apply_patch(original, patch):
    """{file: text} after applying a unified diff to the original files (git apply in a temporary folder)."""
    with tempfile.TemporaryDirectory() as t:
        for f, text in original.items():
            if text is not None:
                (Path(t) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(t) / f).write_text(text)
        (Path(t) / '.v.patch').write_text(patch)
        r = subprocess.run(['git', 'apply', '.v.patch'], cwd=t, capture_output=True, text=True)
        if r.returncode:
            raise ValueError(f'variant.patch does not apply: {r.stderr.strip()[:200]}')
        return {f: ((Path(t) / f).read_text() if (Path(t) / f).exists() else None) for f in original}


def file_label(f, changed):
    """The file's stem, or (when another changed file has the same stem) as many parent folders as make it unique:
    django/db/backends/base/client.py -> base-client next to postgresql-client."""
    parts = Path(f).with_suffix('').parts
    for k in range(1, len(parts) + 1):
        label = '-'.join(parts[-k:])
        if all('-'.join(Path(g).with_suffix('').parts[-k:]) != label for g in changed if g != f):
            return label
    return '-'.join(parts)


def earlier_check(iid, rule, f, v0, v1):
    """The 5 checks of a lab run whose variant of this file is byte-identical to v1: the 2026-11-24 run
    (variants_results/, original rules: naming, decomposition and duplication are unchanged since) or a fetched run
    of check_variants.py (variants_runs/swe-*/variants/, this folder's rules). The newest matching run wins."""
    roots = [SF / 'variants_results', *sorted(SF.glob('variants_runs/swe-*/variants'))]
    found = None
    for root in roots:
        d = root / iid / rule
        if not (d / 'check.json').exists() or not (d / 'variant.patch').exists():
            continue
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / f
            p.parent.mkdir(parents=True)
            p.write_text(v0)
            r = subprocess.run(['git', 'apply', '--include', f, str(d / 'variant.patch')], cwd=t, capture_output=True)
            if r.returncode or p.read_text() != v1:
                continue
        c = json.loads((d / 'check.json').read_text())
        found = {'status': c['status'], 'reasons': c.get('reasons', []), '_dir': d,
                 'source': f'{(d / "check.json").relative_to(SF.parent)} (that run\'s variant of this file is '
                           'byte-identical to v1.py)'}
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inputs', required=True, type=Path)
    ap.add_argument('--only')
    ap.add_argument('--tasks-root', type=Path, default=SF / 'tasks',
                    help='task folders with index.json and probe results (full run: variants_runs/<id>/tasks)')
    a = ap.parse_args()
    task_files.use_tasks_root(a.tasks_root)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    summary, counts, lists, cohort = [], {}, {}, {}
    for p in sorted(a.inputs.glob('*.json')):
        j = json.loads(p.read_text())
        if not j['benchmark'].startswith('swe') or (a.only and j['instance_id'] not in a.only.split(',')):
            continue
        iid, files = j['instance_id'], list(j['files'])
        original = j['files']
        called = set(j['called']) if not j.get('trace_problems') else set()
        row = {'instance_id': iid}
        for rule in rules.TRANSFORMS:
            try:
                scope, content, info = R.confirmed_scope(files, original, rule, called)
            except SyntaxError as e:    # the lab run records the same case as status "error"
                row[rule] = f'no variant: the rule\'s output does not compile ({e.msg}, line {e.lineno})'
                continue
            changed = [f for f in files if original[f] is not None and content.get(f) not in (None, original[f])]
            if not changed:
                why = ('the rule changes nothing in this file' if not info['whole_file_changed_functions'] else
                       f'none of the {info["whole_file_changed_functions"]} functions it changes is called by the tests')
                row[rule] = f'no variant: {why}'
                continue
            infos, _ = R.transform_texts(original, rule, scope)
            ids = []
            for f in changed:
                pid = f'swebench-{iid}-{SLUG[rule]}' + (f'-{file_label(f, changed)}' if len(changed) > 1 else '')
                d = OUT / pid
                d.mkdir()
                (d / 'v0.py').write_text(original[f])
                (d / 'v1.py').write_text(content[f])
                (d / 'change.patch').write_text(''.join(difflib.unified_diff(
                    original[f].splitlines(True), content[f].splitlines(True), f'a/{f}', f'b/{f}')))
                rec = stable({k: v for k, v in infos[f].items() if k != 'applied'})
                chk = earlier_check(iid, rule, f, original[f], content[f])
                status = chk['status'] if chk else 'not checked yet'
                counts[status] = counts.get(status, 0) + 1
                lists.setdefault(status, []).append(pid)
                if iid in NOT_IN_GIT:
                    lists.setdefault('not in git', []).append(pid)
                check_dir = chk.pop('_dir') if chk else None
                task_entries, note = [], None
                if status == 'accepted' and len(files) == 1:
                    entry, fits = task_files.write(d, pid, iid, f, original[f], content[f], check_dir)
                    task_entries = [entry]
                    if iid not in NOT_IN_GIT:
                        cohort.setdefault('swebench-agent', []).append(pid)
                    if fits and iid not in NOT_IN_GIT:
                        cohort.setdefault('swebench-oneshot', []).append(pid)
                elif status == 'accepted':
                    note = (f'no tasks/ folder: the fix of {iid} touches {len(files)} files and the repo-tests grader '
                            'replaces one')
                tier, reason = {
                    'accepted': ('G', 'Generated by a universal LibCST rule; passed the 5 behavior checks.'),
                    'rejected': ('rejected', 'Generated by a universal LibCST rule; failed a behavior check: '
                                             + '; '.join(chk['reasons'] if chk else [])),
                }.get(status, ('draft', 'Generated by a universal LibCST rule; the 5 behavior checks have not run yet.'))
                (d / 'pair.json').write_text(json.dumps({
                    'pair_id': pid, 'original_pair_id': None, 'dataset': 'swe-bench-verified', 'language': 'python',
                    'base_id': f'swe-bench-verified/{iid}', 'factor': FACTOR[rule], 'tier': tier,
                    'tier_reason': reason, 'tier_condition': '', 'review_count': 0,
                    'tier_note': TIER_NOTE[tier],
                    'tasks': task_entries,
                    'note': f'v0 = `{f}` of {j["repo"]} at {j["base_commit"][:12]}; v1 = the {rule} variant.',
                    'record': {
                        'pair_id': pid, 'instance_id': iid, 'repo': j['repo'], 'base_commit': j['base_commit'],
                        'python': j['python'], 'file': f, 'other_files_changed': [g for g in changed if g != f],
                        'variant_paths': {'v0': 'v0.py', 'v1': 'v1.py'}, 'transformation': rule,
                        'construction_intent': f'repo_generated_{rule}',
                        'construction_method': 'swebench_featbench/swe_bench/rules.py (LibCST), applied inside the '
                                               'functions the tests call (confirmed scope)',
                        'rewrites': infos[f]['applied'], 'details': rec,
                        'scope': {'confirmed_functions': scope.get(f, []),
                                  'dropped_functions': [x for x in info['dropped_functions'] if x.startswith(f + '::')],
                                  'whole_file_changed_functions': info['whole_file_changed_functions']},
                        'checks': chk or {'status': 'not checked yet',
                                          'needed': 'compiles, test equivalence, transformed reference, issue names, '
                                                    'differential test (on a lab machine)'},
                        'patch_path': 'change.patch', **({'no_tasks_reason': note} if note else {})}},
                    indent=1) + '\n')
                ids.append(pid)
            row[rule] = ids
        for prop in HAIKU:                      # the model-made variants of the same task, checked the same way
            key = f'haiku_{prop}'
            cdir = haiku_check(iid, prop)
            if cdir is None:
                continue
            c = json.loads((cdir / 'check.json').read_text())
            if c['status'] not in ('accepted', 'rejected'):
                row[key] = f'no variant: {"; ".join(c.get("reasons") or [c["status"]])}'
                continue
            content = apply_patch(original, (cdir / 'variant.patch').read_text())
            changed = [f for f in files if original[f] is not None and content.get(f) not in (None, original[f])]
            gdir = GEN / iid / prop
            req = json.loads((gdir / 'request.json').read_text()) if (gdir / 'request.json').exists() else {}
            notes = (json.loads((gdir / 'edits.json').read_text())['answer'].get('notes', '')
                     if (gdir / 'edits.json').exists() else '')
            ids = []
            for f in changed:
                pid = f'swebench-{iid}-{HAIKU_SLUG[prop]}-haiku' + (f'-{file_label(f, changed)}' if len(changed) > 1 else '')
                d = OUT / pid
                d.mkdir()
                (d / 'v0.py').write_text(original[f])
                (d / 'v1.py').write_text(content[f])
                (d / 'change.patch').write_text(''.join(difflib.unified_diff(
                    original[f].splitlines(True), content[f].splitlines(True), f'a/{f}', f'b/{f}')))
                status = c['status']
                counts[status] = counts.get(status, 0) + 1
                lists.setdefault(status, []).append(pid)
                if iid in NOT_IN_GIT:
                    lists.setdefault('not in git', []).append(pid)
                task_entries, note = [], None
                if status == 'accepted' and len(files) == 1:
                    entry, fits = task_files.write(d, pid, iid, f, original[f], content[f], cdir)
                    task_entries = [entry]
                    if iid not in NOT_IN_GIT:
                        cohort.setdefault('swebench-haiku-agent', []).append(pid)
                    if fits and iid not in NOT_IN_GIT:
                        cohort.setdefault('swebench-haiku-oneshot', []).append(pid)
                elif status == 'accepted':
                    note = (f'no tasks/ folder: the fix of {iid} touches {len(files)} files and the repo-tests grader '
                            'replaces one')
                tier, reason = (('G', 'Made by Claude Haiku 5.5 (variants_llm/prompts.py); passed the 5 behavior checks.')
                                if status == 'accepted' else
                                ('rejected', 'Made by Claude Haiku 5.5; failed a behavior check: ' + '; '.join(c['reasons'])))
                gen = c.get('generation', {})
                (d / 'pair.json').write_text(json.dumps({
                    'pair_id': pid, 'original_pair_id': None, 'dataset': 'swe-bench-verified', 'language': 'python',
                    'base_id': f'swe-bench-verified/{iid}', 'factor': HAIKU_FACTOR[prop], 'tier': tier,
                    'tier_reason': reason, 'tier_condition': '', 'review_count': 0,
                    'tier_note': TIER_NOTE[tier],
                    'tasks': task_entries,
                    'note': f'v0 = `{f}` of {j["repo"]} at {j["base_commit"][:12]}; v1 = the model-made {prop} variant.',
                    'record': {
                        'pair_id': pid, 'instance_id': iid, 'repo': j['repo'], 'base_commit': j['base_commit'],
                        'python': j['python'], 'file': f, 'other_files_changed': [g for g in changed if g != f],
                        'variant_paths': {'v0': 'v0.py', 'v1': 'v1.py'}, 'transformation': prop,
                        'construction_intent': f'llm_generated_{prop}',
                        'construction_method': 'swebench_featbench/variants_llm/ (generate.py, prompts.py): one request '
                                               'to the model per task and property, its edits put into v0 (splice.py) '
                                               'and kept only inside the functions the tests call',
                        'generation': {'model': gen.get('model'), 'prompt_version': req.get('prompt_version'),
                                       'effort': req.get('effort'), 'tier': gen.get('tier'),
                                       'input_tokens': gen.get('input_tokens'), 'output_tokens': gen.get('output_tokens'),
                                       'cost_usd': gen.get('cost_usd'), 'edits_proposed': gen.get('edits'),
                                       'edits_applied': gen.get('applied'), 'edits_ignored': gen.get('ignored'),
                                       'model_notes': notes},
                        'scope': c.get('scope', {}),
                        'checks': {'status': status, 'reasons': c.get('reasons', []),
                                   'source': f'{(cdir / "check.json").relative_to(SF.parent)}'},
                        'patch_path': 'change.patch', **({'no_tasks_reason': note} if note else {})}},
                    indent=1) + '\n')
                ids.append(pid)
            row[key] = ids
        summary.append(row)
        print(iid.ljust(26), '  '.join(f'{r}={len(v) if isinstance(v, list) else 0}' for r, v in row.items()
                                       if r != 'instance_id'))
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=1) + '\n')
    for status, ids in lists.items():   # one pair ID per line, like the main repository's cohorts/*.txt
        (OUT / f'{status.replace(" ", "-")}.txt').write_text(''.join(i + '\n' for i in sorted(ids)))
    if COHORTS.exists():
        shutil.rmtree(COHORTS)
    COHORTS.mkdir()
    head = {'swebench-oneshot': '# Accepted SWE-bench pairs (swe_bench/make_pairs.py) whose file + issue fit a one-shot answer.\n',
            'swebench-agent': '# All accepted single-file SWE-bench pairs (swe_bench/make_pairs.py), for agent mode.\n',
            'swebench-haiku-oneshot': '# Accepted model-made (Claude Haiku 5.5) SWE-bench pairs whose file + issue fit a '
                                      'one-shot answer.\n',
            'swebench-haiku-agent': '# All accepted single-file model-made (Claude Haiku 5.5) SWE-bench pairs, for agent '
                                    'mode.\n'}
    for name, ids in cohort.items():
        (COHORTS / f'{name}.txt').write_text(head[name] + ''.join(i + '\n' for i in sorted(ids)))
    print('cohorts:', {k: len(v) for k, v in cohort.items()})
    n = sum(len(v) for r in summary for k, v in r.items() if isinstance(v, list))
    print(f'{n} pairs written to {OUT.relative_to(SF.parent)}: {counts}')


if __name__ == '__main__':
    main()

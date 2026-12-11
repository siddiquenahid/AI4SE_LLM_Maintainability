"""Turn the accepted repository-task variants into pairs for the run pipeline (one-shot, complete-file answers).

  python3 swebench_featbench/pipeline/construction/repo_pairs/build.py --inputs DIR [--write]

Reads, without changing them:
  swebench_featbench/variants_results/       the accepted rule-based variants (5 checks passed; repo_variants.py)
  swebench_featbench/tasks/<b>/<id>/         task.json, gold.patch, test.patch, problem_statement.md (fetch_texts.py)
  DIR/<instance_id>.json                     the touched files at the base commit (variants_llm/prepare.py output)
Without --write it only reports what it would build. With --write it replaces swebench_featbench/pipeline/pairs/repo-* and
writes swebench_featbench/pipeline/cohorts/repo-generated.txt.

A variant becomes a pair when the task touches ONE file and that file plus the issue text are at most MAX_CHARS
characters, so the whole file fits in the prompt and again in the answer (the one-shot format of the other edit
tasks: the model returns the complete file). The others need agent mode.

Per pair (layout of docs/PAIRS.md):
  v0.py / v1.py        the original file / the variant
  tasks/<bug_repair|feature_edit>/
    prompt.v<k>.txt    the issue text and the file; v0 and v1 prompts differ only in the code shown
    context.v<k>.py    the starting file (must FAIL)
    grading/spec.json  how the repo-tests grader runs the task's own tests
    grading/tests/test.patch          the benchmark's test patch, byte-identical
    grading/reference.v0.py           the gold-patched file (must PASS)
    grading/reference.v1.py           the transformed reference (the fix in the variant's code; must PASS)
    grading/controls/malformed.v<k>.py  the starting file with a syntax error (must FAIL)
Standard library and git only. The answer keys are never written by hand: success is the benchmark's own rule
(every FAIL_TO_PASS and every checked PASS_TO_PASS test passes).
"""
import argparse, hashlib, json, re, shutil, subprocess, tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]     # swebench_featbench/pipeline/: the pairs and their cohort are written here
SF = OUT.parent
if OUT.name != 'pipeline' or SF.name != 'swebench_featbench':
    raise SystemExit('run this file from swebench_featbench/pipeline/construction/repo_pairs/, not from a copy')
PAIRS = OUT / 'pairs'
COHORT = OUT / 'cohorts/repo-generated.txt'
MAX_CHARS = 30000            # file + issue text; ~10K tokens, so prompt + a 16,384-token answer fit 32,768
PROPS = {'naming': 'naming', 'control_flow': 'control-flow', 'decomposition': 'decomposition', 'duplication': 'duplication'}
FACTOR = {'naming': 'generated: descriptive local names -> neutral names (v1, v2, ...)',
          'control_flow': 'generated: conditions nested more deeply',
          'decomposition': 'generated: single-use helpers inlined',
          'duplication': 'generated: shared helpers copied into every caller'}
PROMPT = """Edit the Python file to resolve the issue below. Return only the complete Python source of the file, \
without Markdown fences or explanations.

The file is `{path}` from the {repo} repository. The rest of the repository stays as it is and cannot be edited, so \
the change must be made in this file.

Issue:
{issue}

File `{path}`:
```python
{code}
```
"""


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def apply(path, text, patch):
    """Apply a unified diff to one file's text with git apply; returns the new text."""
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        p = subprocess.run(['git', 'apply', '--whitespace=nowarn', '-'], cwd=d, input=patch if patch.endswith('\n') else patch + '\n',
                           text=True, capture_output=True)
        if p.returncode:
            raise ValueError(f'patch does not apply to {path}: {p.stderr[:300]}')
        return f.read_text()


def checked_p2p(t):
    """The PASS_TO_PASS tests the grader checks: all for SWE-bench, those in the probe's test files for FeatBench."""
    if t['benchmark'].startswith('swe'):
        return list(t['PASS_TO_PASS'])
    files = set(t['probe']['test_files'])
    return [n for n in t['PASS_TO_PASS'] if n.split('::')[0] in files]


def build(inputs):
    index = {e['instance_id']: e for e in json.loads((SF / 'tasks/index.json').read_text())}
    summary = json.loads((SF / 'variants_results/summary.json').read_text())
    out, skipped = [], []
    for s in summary:
        iid = s['instance_id']
        acc = [p for p, r in s.get('results', {}).items() if r.get('status') == 'accepted']
        if not acc:
            continue
        folder = SF / index[iid]['folder']
        t = json.loads((folder / 'task.json').read_text())
        if len(s['touched_files']) != 1:
            skipped.append((iid, acc, f'touches {len(s["touched_files"])} files'))
            continue
        path = s['touched_files'][0]
        issue = (folder / 'problem_statement.md').read_text().strip()
        v0 = json.loads((inputs / f'{iid}.json').read_text())['files'][path]
        if len(v0) + len(issue) > MAX_CHARS:
            skipped.append((iid, acc, f'file + issue = {len(v0) + len(issue)} characters > {MAX_CHARS}'))
            continue
        gold = apply(path, v0, (folder / 'gold.patch').read_text())
        for prop in acc:
            vdir = SF / 'variants_results' / iid / prop
            check = json.loads((vdir / 'check.json').read_text())
            v1 = apply(path, v0, (vdir / 'variant.patch').read_text())
            ref1 = apply(path, v1, (vdir / 'reference.patch').read_text()) if (vdir / 'reference.patch').read_text().strip() else v1
            out.append(dict(iid=iid, prop=prop, t=t, folder=folder, path=path, issue=issue, v0=v0, v1=v1, gold=gold,
                            ref1=ref1, check=check, variant_patch=(vdir / 'variant.patch').read_text()))
    return out, skipped


def write_pair(x):
    iid, prop, t = x['iid'], x['prop'], x['t']
    pid = f'repo-{PROPS[prop]}-{iid}'
    ttype = 'bug_repair' if t['benchmark'].startswith('swe') else 'feature_edit'
    pdir = PAIRS / pid
    shutil.rmtree(pdir, ignore_errors=True)
    tdir = pdir / 'tasks' / ttype
    (tdir / 'grading/tests').mkdir(parents=True)
    (tdir / 'grading/controls').mkdir()
    (pdir / 'v0.py').write_text(x['v0'])
    (pdir / 'v1.py').write_text(x['v1'])
    (pdir / 'change.patch').write_text(x['variant_patch'])
    for v, code in (('v0', x['v0']), ('v1', x['v1'])):
        (tdir / f'prompt.{v}.txt').write_text(PROMPT.format(path=x['path'], repo=t['repo'], issue=x['issue'], code=code.rstrip('\n')))
        (tdir / f'context.{v}.py').write_text(code)
        (tdir / f'grading/controls/malformed.{v}.py').write_text(code + '\n)\n')
    (tdir / 'grading/reference.v0.py').write_text(x['gold'])
    (tdir / 'grading/reference.v1.py').write_text(x['ref1'])
    shutil.copyfile(x['folder'] / 'test.patch', tdir / 'grading/tests/test.patch')
    task_id = f'{pid}/{ttype}'
    p2p = checked_p2p(t)
    spec = dict(task_id=task_id, instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], base_commit=t['base_commit'],
                target=x['path'], test_command_kind=t['probe']['test_command_kind'], test_files=t['probe']['test_files'],
                FAIL_TO_PASS=t['FAIL_TO_PASS'], PASS_TO_PASS=p2p, test_patch='grading/tests/test.patch', timeout_seconds=480,
                environment='$MAINT_REPO_WORK/tasks/<instance_id>/{repo,venv}, built by `run.py repo-variants` '
                            '(swebench_featbench/README.md, step 2)',
                output='Complete UTF-8 Python file for `target`; no fence/indentation/syntax repair.',
                acceptance='The answer replaces `target`; with the benchmark test patch applied, every FAIL_TO_PASS test and '
                           'every PASS_TO_PASS test listed here passes (the SWE-bench rule).')
    (tdir / 'grading/spec.json').write_text(json.dumps(spec, indent=1) + '\n')
    checks = x['check']['checks']
    record = dict(task_id=task_id, pair_id=pid, task_type=ttype,
                  instruction=f'Resolve the issue in `{x["path"]}` ({t["repo"]} {t["benchmark"]} {iid}).',
                  prompt_paths=dict(v0='prompt.v0.txt', v1='prompt.v1.txt'),
                  variant_specific_context_paths=dict(v0='context.v0.py', v1='context.v1.py'),
                  private_reference_paths=dict(v0='grading/reference.v0.py', v1='grading/reference.v1.py'),
                  private_test_patch='grading/tests/test.patch', grading_specification='grading/spec.json',
                  negative_controls=dict(v0=dict(path='grading/controls/malformed.v0.py', fault='syntax error appended'),
                                         v1=dict(path='grading/controls/malformed.v1.py', fault='syntax error appended')),
                  reference_origin='v0: the benchmark gold patch; v1: the gold patch with the variant carried over '
                                   '(the transformed reference of repo_variants.py check 3)',
                  lengths={v: dict(prompt_bytes=len((tdir / f'prompt.{v}.txt').read_bytes())) for v in ('v0', 'v1')},
                  reference_hashes=dict(v0=sha(x['gold']), v1=sha(x['ref1'])))
    task = dict(grader='repo-tests', answer_format='complete_source (python)', language='python',
                source_stage='swebench_featbench/variants_results (2026-11-24)', original_task_id=f'{t["benchmark"]}/{iid}',
                recommended=True,
                test_origin=dict(summary='Only dataset tests: the benchmark test patch (byte-identical) and its FAIL_TO_PASS / '
                                         'PASS_TO_PASS lists, run in the task\'s own environment.',
                                 dataset_tests={'grading/tests/test.patch': 'identical to the benchmark test_patch'},
                                 study_checks='none'),
                prompt_edits=[], note=f'Generated by construction/repo_pairs/build.py from swebench_featbench/variants_results/{iid}/{prop}.',
                record=record)
    (tdir / 'task.json').write_text(json.dumps(task, indent=1) + '\n')
    pair = dict(pair_id=pid, original_pair_id=None, dataset=t['benchmark'], language='python', base_id=f'{t["benchmark"]}/{iid}',
                factor=FACTOR[prop], tier='G',
                tier_reason='Generated repository variant; accepted by the five checks of swebench_featbench/variants/repo_variants.py '
                            '(compiles, test equivalence, transformed reference, issue names kept, differential test). Not hand-reviewed.',
                tier_condition='', review_count=0, tier_note='Tier G = generated and machine-validated.',
                tasks=[dict(task_id=task_id, task_type=ttype, grader='repo-tests', recommended=True)],
                note=f'v0 = `{x["path"]}` of {t["repo"]} at {t["base_commit"][:12]}; v1 = the {prop} variant.',
                record=dict(pair_id=pid, base_id=f'{t["benchmark"]}/{iid}', variant_ids=['v0', 'v1'],
                            variant_paths=dict(v0='v0.py', v1='v1.py'), factor=FACTOR[prop], transformation=prop,
                            file=x['path'], instance_id=iid, construction_intent=f'repo_generated_{prop}',
                            construction_method='construction/variants/transforms.py (LibCST), file level, confirmed scope; '
                                                'swebench_featbench/variants/repo_variants.py',
                            source_modified_by_study=True, patch_path='change.patch', patch_hash=sha(x['variant_patch']),
                            checks=dict(compiles=checks['compiles'], test_equivalence=checks['test_equivalence']['equal'],
                                        transformed_reference=checks['transformed_reference']['passes'],
                                        request_names_kept=checks['request_names_kept'],
                                        differential=checks['differential']['equal'],
                                        differential_calls_compared=checks['differential'].get('calls_compared'))))
    (pdir / 'pair.json').write_text(json.dumps(pair, indent=1) + '\n')
    return pid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--inputs', required=True, type=Path)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    out, skipped = build(a.inputs)
    by = {}
    for x in out:
        by[x['prop']] = by.get(x['prop'], 0) + 1
    print(f'{len(out)} pairs from {len({x["iid"] for x in out})} tasks: {by}')
    print(f'{sum(len(s[1]) for s in skipped)} accepted variants left for agent mode ({len(skipped)} tasks):')
    for iid, acc, why in skipped:
        print(f'  {iid:40} {len(acc)} variants  {why}')
    if a.write:
        for old in PAIRS.glob('repo-*'):
            shutil.rmtree(old)
        ids = sorted(write_pair(x) for x in out)
        COHORT.write_text('# Repository pairs (construction/repo_pairs/build.py): accepted rule-based variants of SWE-bench Verified\n'
                          '# and FeatBench-Verified tasks whose single touched file fits a one-shot complete-file answer. Tier G.\n'
                          + '\n'.join(ids) + '\n')
        print(f'wrote {len(ids)} pairs and {COHORT.relative_to(SF.parent)}')


if __name__ == '__main__':
    main()

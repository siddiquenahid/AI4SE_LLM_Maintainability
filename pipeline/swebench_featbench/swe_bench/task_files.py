"""Prompt and grading (tasks/bug_repair/) for an accepted SWE-bench pair; used by make_pairs.py.

The same files, prompt text and grader (repo-tests) as the earlier repository pairs
(pipeline/construction/repo_pairs/build.py, pipeline/pairs/repo-*):
  tasks/bug_repair/
    prompt.v0.txt, prompt.v1.txt       the issue text and the file; the two differ only in the code shown
    context.v0.py, context.v1.py       the starting file (must FAIL)
    task.json                          grader repo-tests, answer format, record
    grading/spec.json                  how repo-tests runs the task's own tests
    grading/tests/test.patch           the benchmark's test patch, byte-identical
    grading/reference.v0.py            the gold-patched file (must PASS)
    grading/reference.v1.py            the transformed reference: the fix in the variant's code (check 3; must PASS)
    grading/controls/malformed.v*.py   the starting file with a syntax error appended (must FAIL)
Nothing here is written by hand: references come from the benchmark's gold patch and the lab run's reference.patch.
The issue text in the prompts is the benchmark's, with private values replaced (redact(); recorded in prompt_edits).
Only for tasks whose fix touches ONE file: repo-tests writes the answer over one target file.
"""
import hashlib, json, re, shutil, sys
from pathlib import Path

SF = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SF / 'pipeline/construction/repo_pairs'))
import build as RP  # noqa: E402  (PROMPT, apply, checked_p2p, MAX_CHARS)

TASKS_ROOT = SF / 'tasks'       # make_pairs.py --tasks-root changes it (use_tasks_root)
INDEX = {}


def use_tasks_root(root):
    """Read the task folders (task.json with probe, gold.patch, test.patch, problem_statement.md) from root/index.json."""
    global TASKS_ROOT, INDEX
    TASKS_ROOT = Path(root).resolve()
    INDEX = {e['instance_id']: e for e in json.loads((TASKS_ROOT / 'index.json').read_text())}


use_tasks_root(TASKS_ROOT)
TTYPE = 'bug_repair'


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


# Privacy redaction of the issue text (option 1, 2026-11-25). The issues are public, but they quote their reporters'
# home paths and e-mail addresses, which tools/check_private.py refuses to commit. The same patterns as that check
# are replaced by placeholders; the code shown in the prompt is never changed, and the original values are not kept.
PLACEHOLDER_USERS = {'USER', 'user', 'me', 'you', 'name', 'username', '<user>', 'runner', 'example'}
EXAMPLE_EMAIL = re.compile(r'(^|\.)example\.(com|org|net|edu)$|noreply|users\.noreply\.github\.com$')
REDACT = [
    ('access token', re.compile(r'\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|'
                                r'hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,})'),
     lambda m: '<token>'),
    ('home path', re.compile(r'(?<![\w.-])/(home|Users)/([A-Za-z0-9._-]+)'),
     lambda m: m.group(0) if m.group(2) in PLACEHOLDER_USERS else f'/{m.group(1)}/<user>'),
    # a name with spaces only when a backslash follows it (C:\\Users\\Jane Doe\\...), else one word
    ('home path (Windows)', re.compile(r'(?i)\b([A-Z]:\\+Users\\+)(?:([^\\\r\n"\'<>|]+?)(?=\\)|([A-Za-z0-9._-]+))'),
     lambda m: m.group(0) if (m.group(2) or m.group(3)) in PLACEHOLDER_USERS else f'{m.group(1)}<user>'),
    ('e-mail', re.compile(r'\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b'),
     lambda m: m.group(0) if EXAMPLE_EMAIL.search(m.group(1).lower()) else '<email>'),
]


def redact(text):
    """(text with private values replaced, [{kind, replaced}] for task.json -> prompt_edits)."""
    edits = []
    for kind, rx, repl in REDACT:
        n = 0

        def sub(m):
            nonlocal n
            new = repl(m)
            n += new != m.group(0)
            return new
        text = rx.sub(sub, text)
        if n:
            edits.append(dict(kind=kind, replaced=n))
    return text, edits


def task_folder(iid):
    return TASKS_ROOT / INDEX[iid]['folder'].split('tasks/', 1)[1]


def one_shot_fits(iid, v0):
    """File + issue text within the one-shot limit of the earlier repository pairs (prompt + a whole-file answer
    fit the model's 32,768-token context). Longer pairs need agent mode."""
    issue = (task_folder(iid) / 'problem_statement.md').read_text().strip()
    return len(v0) + len(issue) <= RP.MAX_CHARS, len(v0) + len(issue)


def write(pdir, pid, iid, path, v0, v1, check_dir):
    """Write pdir/tasks/bug_repair/; returns the task entry for pair.json."""
    folder = task_folder(iid)
    t = json.loads((folder / 'task.json').read_text())
    issue, edits = redact((folder / 'problem_statement.md').read_text().strip())
    gold = RP.apply(path, v0, (folder / 'gold.patch').read_text())
    rp = (check_dir / 'reference.patch').read_text()
    ref1 = RP.apply(path, v1, rp) if rp.strip() else v1
    tdir = pdir / 'tasks' / TTYPE
    (tdir / 'grading/tests').mkdir(parents=True)
    (tdir / 'grading/controls').mkdir()
    for v, code in (('v0', v0), ('v1', v1)):
        (tdir / f'prompt.{v}.txt').write_text(RP.PROMPT.format(path=path, repo=t['repo'], issue=issue,
                                                               code=code.rstrip('\n')))
        (tdir / f'context.{v}.py').write_text(code)
        (tdir / f'grading/controls/malformed.{v}.py').write_text(code + '\n)\n')
    (tdir / 'grading/reference.v0.py').write_text(gold)
    (tdir / 'grading/reference.v1.py').write_text(ref1)
    shutil.copyfile(folder / 'test.patch', tdir / 'grading/tests/test.patch')
    task_id = f'{pid}/{TTYPE}'
    spec = dict(task_id=task_id, instance_id=iid, benchmark=t['benchmark'], repo=t['repo'], base_commit=t['base_commit'],
                target=path, test_command_kind=t['probe']['test_command_kind'], test_files=t['probe']['test_files'],
                FAIL_TO_PASS=t['FAIL_TO_PASS'], PASS_TO_PASS=RP.checked_p2p(t), test_patch='grading/tests/test.patch',
                timeout_seconds=480,
                environment='$MAINT_REPO_WORK/tasks/<instance_id>/{repo,venv}, built by `run.py repo-variants` '
                            '(swebench_featbench/README.md, step 2)',
                output='Complete UTF-8 Python file for `target`; no fence/indentation/syntax repair.',
                acceptance='The answer replaces `target`; with the benchmark test patch applied, every FAIL_TO_PASS test and '
                           'every PASS_TO_PASS test listed here passes (the SWE-bench rule).')
    (tdir / 'grading/spec.json').write_text(json.dumps(spec, indent=1) + '\n')
    fits, chars = one_shot_fits(iid, v0)
    record = dict(task_id=task_id, pair_id=pid, task_type=TTYPE,
                  instruction=f'Resolve the issue in `{path}` ({t["repo"]} {t["benchmark"]} {iid}).',
                  prompt_paths=dict(v0='prompt.v0.txt', v1='prompt.v1.txt'),
                  variant_specific_context_paths=dict(v0='context.v0.py', v1='context.v1.py'),
                  private_reference_paths=dict(v0='grading/reference.v0.py', v1='grading/reference.v1.py'),
                  private_test_patch='grading/tests/test.patch', grading_specification='grading/spec.json',
                  negative_controls=dict(v0=dict(path='grading/controls/malformed.v0.py', fault='syntax error appended'),
                                         v1=dict(path='grading/controls/malformed.v1.py', fault='syntax error appended')),
                  reference_origin='v0: the benchmark gold patch; v1: the gold patch with the variant carried over '
                                   '(the transformed reference of check 3, from the lab run\'s reference.patch)',
                  one_shot=dict(fits=fits, file_plus_issue_chars=chars, limit_chars=RP.MAX_CHARS,
                                note='over the limit: run in agent mode (the whole file does not fit prompt + answer)'),
                  lengths={v: dict(prompt_bytes=len((tdir / f'prompt.{v}.txt').read_bytes())) for v in ('v0', 'v1')},
                  reference_hashes=dict(v0=sha(gold), v1=sha(ref1)))
    task = dict(grader='repo-tests', answer_format='complete_source (python)', language='python',
                source_stage=f'swebench_featbench/{check_dir.relative_to(SF).as_posix()}',
                original_task_id=f'{t["benchmark"]}/{iid}', recommended=True,
                test_origin=dict(summary='Only dataset tests: the benchmark test patch (byte-identical) and its FAIL_TO_PASS / '
                                         'PASS_TO_PASS lists, run in the task\'s own environment.',
                                 dataset_tests={'grading/tests/test.patch': 'identical to the benchmark test_patch'},
                                 study_checks='none'),
                prompt_edits=[dict(edit='privacy redaction of the issue text (task_files.redact): reporters\' home paths, '
                                        'e-mail addresses and tokens replaced by <user>, <email>, <token>; the code is '
                                        'unchanged', replaced=edits)] if edits else [],
                unshipped_provenance_paths=[],
                note='Generated by swebench_featbench/swe_bench/make_pairs.py (task_files.py).',
                record=record)
    (tdir / 'task.json').write_text(json.dumps(task, indent=1) + '\n')
    return dict(task_id=task_id, task_type=TTYPE, grader='repo-tests', recommended=True), fits

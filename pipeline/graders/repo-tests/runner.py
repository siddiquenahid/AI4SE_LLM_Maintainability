"""Run one repository task's tests on a candidate file (called by adapter.py; standard library only).

  python3 runner.py JOB.json

Must run where REPO is a throwaway view: inside the grading sandbox (the grade stage mounts a temporary overlay on the
repository) or inside `bwrap --tmp-overlay REPO` (adapter.py does this for self-tests). Every write here goes to that
overlay; the task environment itself never changes.
Steps: reset the repository to the base commit, write the candidate over the target file, apply the benchmark's test
patch, run the task's test command, print {"results": {test: status}, "returncode", "tail"} as one JSON line.
The test commands and result parsers are those of swebench_featbench/selection/probe.py, which checked that every
task reproduces with them.
"""
import json, os, re, subprocess, sys
from pathlib import Path


def parse_pytest(out):
    res = {}
    for line in out.splitlines():
        m = re.match(r'^(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS) (.+?)(?: - .*)?$', line)
        if m:
            status, name = m.groups()
            res[name.strip()] = {'XPASS': 'PASSED', 'XFAIL': 'FAILED'}.get(status, status)
    return res


DJ_STATUS = r'(ok|FAIL|ERROR|skipped[^\n]*?|expected failure|unexpected success)'


def dj_status(st):
    return ('PASSED' if st in ('ok', 'unexpected success') else 'SKIPPED' if st.startswith('skipped') else
            'FAILED' if st in ('FAIL', 'expected failure') else 'ERROR')


def parse_django(out):
    res = {}
    for m in re.finditer(r'(\w+ \([\w.]+\)) \.\.\. ' + DJ_STATUS + r'(?=\s|$)', out):
        res[m.group(1)] = dj_status(m.group(2))
    lines = out.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r'^(.+?) \.\.\. ' + DJ_STATUS + r'\s*$', line)
        if m and ' ... ' not in m.group(1) and i > 0 and re.match(r'^\w+ \([\w.]+\)$', lines[i - 1]):
            res.setdefault(m.group(1), dj_status(m.group(2)))
            res.setdefault(lines[i - 1], dj_status(m.group(2)))
    return res


def parse_sympy(out):
    res = {}
    for m in re.finditer(r'^(test_\w+) (ok|F|E|f|s|X|w)\b', out, re.M):
        res[m.group(1)] = {'ok': 'PASSED', 'F': 'FAILED', 'E': 'ERROR', 'f': 'FAILED', 's': 'SKIPPED', 'X': 'PASSED'}.get(m.group(2), 'FAILED')
    return res


def command(kind, vpy, test_files):
    if kind == 'django':
        labels = [f[len('tests/'):-3].replace('/', '.') for f in test_files if f.startswith('tests/')]
        return [vpy, 'tests/runtests.py', '--verbosity', '2', '--settings=test_sqlite', '--parallel', '1', *labels], parse_django
    if kind == 'sympy':
        return [vpy, 'bin/test', '-C', '--verbose', *test_files], parse_sympy
    return [vpy, '-m', 'pytest', '-rA', '-p', 'no:cacheprovider', '-o', 'addopts=', *test_files], parse_pytest


def git(repo, *args):
    return subprocess.run(['git', '-c', f'safe.directory={repo}', '-C', str(repo), *args], capture_output=True, text=True)


def main():
    job = json.loads(Path(sys.argv[1]).read_text())
    repo = Path(job['repo'])
    out = dict(results={}, returncode=None, tail='')
    r = git(repo, 'reset', '-q', '--hard', job['base_commit'])
    if r.returncode:
        out['setup_error'] = f'cannot reset the repository to the base commit: {r.stderr[-300:]}'
        print(json.dumps(out))
        return
    if os.environ.get('MAINT_REPO_OVERLAY') != str(repo):   # never touch the real task environment
        out['setup_error'] = 'not inside a temporary overlay of the repository'
        print(json.dumps(out))
        return
    test_dirs = sorted({str(Path(f).parent) for f in job['test_files']} - {'.', ''})
    if test_dirs:   # untracked leftovers where the test patch adds files (never the repository root: egg-info lives there)
        git(repo, 'clean', '-q', '-fd', '--', *test_dirs)
    (repo / job['target']).write_text(Path(job['answer']).read_text())
    patch = Path(job['test_patch']).read_text()
    r = subprocess.run(['git', '-c', f'safe.directory={repo}', 'apply', '--whitespace=nowarn', '-'], cwd=repo,
                       input=patch if patch.endswith('\n') else patch + '\n', capture_output=True, text=True)
    if r.returncode:
        out['setup_error'] = f'the test patch does not apply: {r.stderr[-300:]}'
        print(json.dumps(out))
        return
    cmd, parse = command(job['kind'], job['venv_python'], job['test_files'])
    env = dict(os.environ, LANG='C.UTF-8', LC_ALL='C.UTF-8', PYTHONIOENCODING='utf8', PYTHONDONTWRITEBYTECODE='1',
               PYTHONWARNINGS='ignore::UserWarning,ignore::SyntaxWarning,ignore::DeprecationWarning')
    try:
        p = subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True, timeout=job['timeout_seconds'])
        text = p.stdout + p.stderr
        out.update(results=parse(text), returncode=p.returncode, tail=text[-3000:])
    except subprocess.TimeoutExpired:
        out.update(timeout=True)
    print(json.dumps(out))


if __name__ == '__main__':
    main()

"""Run the study pipeline with everything this folder adds, while the main repository stays exactly as committed.

  python3 swebench_featbench/pipeline/run.py <the usual run.py arguments>, for example
        run --config configs/agent-demo-10.json --model qwen3-coder-30b-a3b-awq --server NAME --run-id ID --detach
        status|fetch|stop --run-id ID      pairs validate      graders selftest      repo-variants --server NAME ...
  python3 swebench_featbench/pipeline/run.py test     the unit tests of the combined tree (main tests + this folder's)
  python3 swebench_featbench/pipeline/run.py build    only rebuild the combined tree

Every call first rebuilds the combined tree swebench_featbench/pipeline/.build/ (git-ignored), then runs its run.py:
  1. the main repository's files as they are on disk (not .git/, runs/, local/, swebench_featbench/);
  2. this folder's new files at the same paths (stages/agent.py, graders/repo-tests/, construction/, pairs/gen-*,
     pairs/repo-*, cohorts/, configs/, models/, docs/, tests/). A file the main repository has too is an error;
  3. shared-code.patch: the changes to run.py, stages/*.py and graders/selftest.py that these additions need. If it no
     longer applies (the main code changed at the same lines), nothing runs until the patch is updated;
  4. swebench_featbench/ itself (without pipeline/, runs/, variants_runs/ and work folders);
  5. links: runs/ -> swebench_featbench/runs/, local/ -> the main local/ (private profiles),
     swebench_featbench/variants_runs/ -> the real folder. So new runs and fetched results land in this folder.
Only changed files are copied. Never edit .build/ (it is overwritten): edit this folder.
shared-docs.patch is the matching text for the main docs (README.md, CLAUDE.md, docs/, contracts/, .gitignore); it is
not applied, it is kept for when the two parts are merged.
"""
import os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent          # swebench_featbench/pipeline/
SF = HERE.parent                                # swebench_featbench/
MAIN = SF.parent                                # the main repository
BUILD = HERE / '.build'
PATCH = HERE / 'shared-code.patch'
JUNK_DIRS = {'__pycache__', '.venv', '.git'}
OWN = {'run.py', 'README.md', 'shared-code.patch', 'shared-docs.patch', '.build'}   # this folder's own files
LINKS = {Path('runs'): SF / 'runs', Path('local'): MAIN / 'local',
         Path('swebench_featbench/variants_runs'): SF / 'variants_runs'}


def walk(root, skip_top=(), skip_rel=()):
    """Paths (relative to root) of the files under root, without caches, environments and the given names."""
    for dirpath, dirs, names in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        top = rel == Path('.')
        dirs[:] = sorted(d for d in dirs if d not in JUNK_DIRS and not (top and d in skip_top)
                         and (rel / d).as_posix() not in skip_rel)
        for n in sorted(names):
            if n == '.DS_Store' or n.endswith('.pyc') or (top and n in skip_top):
                continue
            yield rel / n


def plan():
    """{path inside .build: source file}."""
    want = {r: MAIN / r for r in walk(MAIN, skip_top={'runs', 'local', 'swebench_featbench'})}
    for r in walk(HERE, skip_top=OWN):
        if r in want:
            raise SystemExit(f'{r} exists in the main repository and in swebench_featbench/pipeline/: '
                             'the main repository now has this file too; rename or merge it (nothing was run)')
        want[r] = HERE / r
    # the SWE-bench pairs (swebench-*) of swe_bench/ and their cohorts, at the main repository's paths: pairs/ (one change,
    # make_pairs.py) and all-four/ (two to four changes together, make_combined_all_pairs.py) both go to pairs/
    swe = SF / 'swe_bench'
    for top, sub in ((Path('pairs'), swe / 'pairs'), (Path('pairs'), swe / 'all-four'), (Path('cohorts'), swe / 'cohorts')):
        if not sub.is_dir():
            continue
        for r in walk(sub):
            if top == Path('pairs') and (len(r.parts) == 1 or not r.parts[0].startswith('swebench-')
                                         or not (sub / r.parts[0] / 'tasks').is_dir()):
                continue    # only pair folders with prompt and grading (accepted, one-file fix); not accepted.txt etc.
            if top / r in want:
                raise SystemExit(f'{top / r} exists twice (main repository or pipeline/, and swe_bench/): rename it '
                                 '(nothing was run)')
            want[top / r] = sub / r
    for r in walk(SF, skip_top={'pipeline', 'runs', 'variants_runs'}, skip_rel={'variants_llm/work'}):
        want[Path('swebench_featbench') / r] = SF / r
    return want


def same(src, dst):
    if dst.is_symlink() or not dst.is_file():
        return False
    a, b = src.stat(), dst.stat()
    return a.st_size == b.st_size and int(a.st_mtime) == int(b.st_mtime)


def build():
    want = plan()
    patched = {Path(l[len('+++ b/'):].strip()) for l in PATCH.read_text().splitlines() if l.startswith('+++ b/')}
    BUILD.mkdir(exist_ok=True)
    for r in LINKS:     # a real folder where a link belongs would hold data: never delete it, stop instead
        p = BUILD / r
        if p.exists() and not p.is_symlink():
            raise SystemExit(f'{p} is a real folder, expected a link: move its contents to {LINKS[r]} and delete it')
    # Remove what is no longer wanted. os.walk does not follow links, so nothing behind runs/ or local/ is touched.
    for dirpath, dirs, names in os.walk(BUILD, topdown=False):
        rel = Path(dirpath).relative_to(BUILD)
        for n in names + dirs:
            p, r = Path(dirpath) / n, rel / n
            if p.is_symlink():
                if r not in LINKS:
                    p.unlink()
            elif p.is_dir():
                if not any(p.iterdir()):
                    p.rmdir()
            elif r not in want:
                p.unlink()
    for r, src in want.items():
        dst = BUILD / r
        if r in patched or not same(src, dst):
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.is_symlink() or dst.exists():
                dst.unlink()
            shutil.copy2(src, dst)
    # .build/ is inside the main repository's folder: git must not find that repository, or `git apply` would read the
    # paths as relative to its root and silently skip them. The ceiling stops git's search at .build/ itself.
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(HERE))
    env.pop('GIT_DIR', None)
    env.pop('GIT_WORK_TREE', None)
    r = subprocess.run(['git', 'apply', '--whitespace=nowarn', str(PATCH)], cwd=BUILD, env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit('shared-code.patch no longer applies to the main code (it changed at the same lines); '
                         f'nothing was run. Update the patch.\n{r.stderr.strip()}')
    unchanged = sorted(str(p) for p in patched if (BUILD / p).read_bytes() == (MAIN / p).read_bytes())
    if unchanged:
        raise SystemExit(f'shared-code.patch did not change {", ".join(unchanged)}; nothing was run')
    for r, target in LINKS.items():
        p = BUILD / r
        target.mkdir(exist_ok=True)
        link = os.path.relpath(target, p.parent)
        if not (p.is_symlink() and os.readlink(p) == link):
            if p.is_symlink():
                p.unlink()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.symlink_to(link)


def main():
    args = sys.argv[1:]
    build()
    if args == ['build']:
        print(f'combined tree ready: {BUILD.relative_to(MAIN)}')
        return
    if args[:1] == ['test']:
        argv = [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', *args[1:]]
    else:
        argv = [sys.executable, '-B', 'run.py', *args]
    sys.exit(subprocess.run(argv, cwd=BUILD).returncode)


if __name__ == '__main__':
    main()

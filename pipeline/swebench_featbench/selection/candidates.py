"""Ordered candidate lists for the repository-scale tasks (25 SWE-bench Verified repairs + 25 FeatBench-Verified features).

  python3 swebench_featbench/selection/candidates.py OUT.json [--first PROBED.json]

Selection rule (applied by probe.py --select): walk each benchmark's candidates in this order and accept a task when it
reproduces without Docker (probe.py) and its repository is below the cap; stop at 25 per benchmark. The order is a
seeded shuffle (seed 20261123) of the eligible tasks; tasks already probed in the first feasibility round (--first) keep
their place at the front, in their original order.

Eligibility (documented exclusions):
  SWE-bench Verified: pure-Python repositories only (django, sympy, sphinx, pytest, pylint, requests, flask, seaborn,
    xarray); astropy, matplotlib and scikit-learn need compiled extensions built from old sources. Django < 4.0 needs
    Python 3.6, which uv cannot install.
  FeatBench-Verified: all tasks except conan tasks whose FAIL_TO_PASS tests are under test/functional/ (they need
    external build tools such as cmake and meson).
SWE-bench environments come from the official per-instance environment.yml (SWE-bench repository, resources/).
Standard library only; downloads public benchmark metadata from Hugging Face and GitHub.
"""
import argparse, json, random, re, time, urllib.request

SEED = 20261123
PURE = {'django/django', 'sympy/sympy', 'sphinx-doc/sphinx', 'pytest-dev/pytest', 'pylint-dev/pylint', 'psf/requests',
        'pallets/flask', 'mwaskom/seaborn', 'pydata/xarray'}
CAPS = {'swe-bench-verified': 10, 'featbench-verified': 6}
YML = 'https://raw.githubusercontent.com/SWE-bench/SWE-bench/{}/swebench/resources/swebench-og/{}/{}/environment.yml'


def get(url):
    for i in range(5):
        try:
            return urllib.request.urlopen(url, timeout=60).read()
        except Exception as e:
            err = e
            time.sleep(5 * (i + 1))
    raise err


def rows(ds):
    out, off = [], 0
    while True:
        d = json.loads(get(f'https://datasets-server.huggingface.co/rows?dataset={ds}&config=default&split=test'
                           f'&offset={off}&length=100'))
        out += [r['row'] for r in d['rows']]
        off += 100
        if off >= d['num_rows_total']:
            return out


def as_list(x):
    return json.loads(x) if isinstance(x, str) else x


def revision(kind, name):
    """Commit sha of a Hugging Face dataset or of a GitHub repository's main branch (recorded for reproducibility)."""
    if kind == 'dataset':
        return json.loads(get(f'https://huggingface.co/api/datasets/{name}'))['sha']
    return json.loads(get(f'https://api.github.com/repos/{name}/commits/main'))['sha']


def swe_env(iid, swebench_sha):
    org_repo, num = iid.rsplit('-', 1)
    y = get(YML.format(swebench_sha, org_repo, num)).decode()
    py = re.search(r'^\s*-\s*python=(\d+\.\d+)', y, re.M).group(1)
    pkgs, inpip = [], False
    for line in y.splitlines():
        s = line.strip()
        if s.startswith('- pip:'):
            inpip = True
            continue
        if inpip and s.startswith('- '):
            pkgs.append(s[2:].strip())
            continue
        m = re.match(r'-\s*([A-Za-z0-9_.\-]+)=([^=]+)=(py\S+)$', s)   # conda Python packages (build string py...)
        if m and m.group(1) not in ('python', 'pip', 'setuptools', 'wheel'):
            pkgs.append(f'{m.group(1)}=={m.group(2)}')
    return py, pkgs, y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--first', help='tasks.json of the first probe round (kept at the front, in order)')
    ap.add_argument('--swe-envs', type=int, default=120, help='fetch environment.yml for this many SWE candidates')
    a = ap.parse_args()
    first = json.load(open(a.first)) if a.first else []
    revs = {'princeton-nlp/SWE-bench_Verified': revision('dataset', 'princeton-nlp/SWE-bench_Verified'),
            'PGCodeLLM/FeatBench-Verified': revision('dataset', 'PGCodeLLM/FeatBench-Verified'),
            'SWE-bench/SWE-bench (environment.yml)': revision('repo', 'SWE-bench/SWE-bench')}
    first_ids = [t['instance_id'] for t in first]
    swe = [r for r in rows('princeton-nlp/SWE-bench_Verified')
           if r['repo'] in PURE and not (r['repo'] == 'django/django' and float(r['version']) < 4.0)]
    feat = [r for r in rows('PGCodeLLM/FeatBench-Verified')
            if not (r['repo'] == 'conan-io/conan' and any('/functional/' in x for x in as_list(r['FAIL_TO_PASS'])))]
    rng = random.Random(SEED)
    out = []
    for name, pool in (('swe-bench-verified', swe), ('featbench-verified', feat)):
        by_id = {r['instance_id']: r for r in pool}
        head = [i for i in first_ids if i in by_id]
        rest = sorted(set(by_id) - set(head))
        rng.shuffle(rest)
        for k, iid in enumerate(head + rest):
            r = by_id[iid]
            t = dict(benchmark=name, order=k, instance_id=iid, repo=r['repo'], base_commit=r['base_commit'],
                     version=r['version'], created_at=r.get('created_at'), patch=r['patch'], test_patch=r['test_patch'],
                     FAIL_TO_PASS=as_list(r['FAIL_TO_PASS']), PASS_TO_PASS=as_list(r['PASS_TO_PASS']),
                     python=None, packages=[])
            if name.startswith('swe') and k < a.swe_envs:
                t['python'], t['packages'], t['environment_yml'] = swe_env(iid, revs['SWE-bench/SWE-bench (environment.yml)'])
            out.append(t)
        print(f'{name}: {len(pool)} eligible')
    json.dump(dict(seed=SEED, caps=CAPS, target_per_benchmark=25, revisions=revs, candidates=out), open(a.out, 'w'))


if __name__ == '__main__':
    main()

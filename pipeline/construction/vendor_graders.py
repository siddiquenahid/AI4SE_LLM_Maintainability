"""One-time migration: copy the validated grader code from the study workspace into graders/<family>/vendor/.

usage: python3 construction/vendor_graders.py --study /path/to/maintainability-study

Files are copied verbatim, then a small list of exact text patches is applied (PATCHES). Every
patch must match exactly once, or the script stops. graders/<family>/vendor/VENDORED.json records
each file's original path and sha256, the patches applied, and the resulting sha256.
The patches only:
  * replace the hard-coded macOS JDK path with jdk_locator.jdk_bin() (MAINT_JAVA_HOME/JAVA_HOME/javac on PATH),
  * disable the stage7/stage8 result caches (they returned stored results by program hash and
    wrote files into the study tree),
  * point cross-stage imports at the vendored copies instead of the study tree,
  * (2026-11-18) let the stage6a/6b workers serialize result values that JSON cannot represent (e.g. a
    candidate returning its own Directory object where None is expected) as {"unserializable": <type>},
    instead of crashing after the verdict was already computed. Verdicts are computed before serialization
    and are unchanged; previously such answers ended as grading errors.
Grading logic itself is unchanged.
"""
import argparse, hashlib, json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JDK_LINE = "JDK=Path('/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home/bin')"
JDK_NEW = "JDK=__import__('jdk_locator').jdk_bin()"

FAMILIES = {
    'python-probe-stage9': {'worker.py': 'stage9-expansion/worker.py'},
    'python-edit-stage4': {f: f'stage4-editing/{f}' for f in ['runtime.py', 'worker.py', 'profiles.py', 'common.py']},
    'python-edit-review1113': {'worker.py': 'review-2026-11-13/worker.py', 'profiles_overlay.py': 'review-2026-11-13/profiles_overlay.py',
                               'common.py': 'review-2026-11-13/common.py', 'review_grade.py': 'review-2026-11-13/grade.py',
                               'stage4_profiles.py': 'stage4-editing/profiles.py'},
    'python-edit-stage6a': {f: f'stage6-maintenance-expansion/batch1/{f}' for f in ['runtime.py', 'worker.py', 'profiles.py', 'common.py']},
    'python-edit-stage6b': {f: f'stage6-maintenance-expansion/batch2/{f}' for f in ['runtime.py', 'worker.py', 'profiles.py', 'common.py']},
    'java-slice-stage3': {'java_checks.py': 'stage2-strengthening/java_checks.py', 'common.py': 'stage2-strengthening/common.py'},
    'java-slice-stage7': {f: f'stage7-swe-expansion/{f}' for f in ['java_checks.py', 'common.py', 'fixtures.py']},
    'java-slice-stage8': {'java_checks.py': 'stage8-swe-replacement/java_checks.py', 'common.py': 'stage8-swe-replacement/common.py',
                          'fixtures.py': 'stage8-swe-replacement/fixtures.py', 'stage7_fixtures.py': 'stage7-swe-expansion/fixtures.py',
                          'freeze_sources.py': 'stage8-swe-replacement/freeze_sources.py'},
}

SAFE_DUMP_OLD = "print(json.dumps(result,ensure_ascii=False,allow_nan=False))"
SAFE_DUMP_NEW = ("print(json.dumps(result,ensure_ascii=False,allow_nan=False,"
                 "default=lambda o:{'unserializable':type(o).__name__}))  # [vendored] no crash after the verdict")

PATCHES = {
    ('python-edit-stage6a', 'worker.py'): [(SAFE_DUMP_OLD, SAFE_DUMP_NEW)],
    ('python-edit-stage6b', 'worker.py'): [(SAFE_DUMP_OLD, SAFE_DUMP_NEW)],
    ('python-edit-review1113', 'profiles_overlay.py'): [
        ("from common import ROOT", "from common import ROOT, OUT"),
        ("ROOT/'stage4-editing/profiles.py'", "OUT/'stage4_profiles.py'"),
    ],
    ('java-slice-stage3', 'common.py'): [(JDK_LINE, JDK_NEW)],
    ('java-slice-stage7', 'common.py'): [(JDK_LINE, JDK_NEW)],
    ('java-slice-stage8', 'common.py'): [(JDK_LINE, JDK_NEW)],
    ('java-slice-stage7', 'java_checks.py'): [
        ("    if cache.exists():return json.loads(cache.read_text()),code,spans\n",
         "    # [vendored] result cache disabled: always compile and run\n"),
        ("    dump(f'validation/cache/{digest}.json',result)\n", "    # [vendored] cache write removed\n"),
    ],
    ('java-slice-stage8', 'java_checks.py'): [
        (" if cache.exists():return json.loads(cache.read_text()),code,spans\n",
         " # [vendored] result cache disabled: always compile and run\n"),
        ("result['wall_seconds']=time.monotonic()-started;dump(f'validation/cache/{digest}.json',result)",
         "result['wall_seconds']=time.monotonic()-started"),
    ],
    ('java-slice-stage8', 'fixtures.py'): [
        ("ROOT/'stage7-swe-expansion/fixtures.py'", "OUT/'stage7_fixtures.py'"),
        ("r=__import__('json').loads((OUT/f'inspection/records/{INDEX[key]}/record.json').read_text());name=r['classNameBefore'].split('.')[-1]",
         "name=CLASS_NAMES[key]"),
    ],
}

JDK_LOCATOR = '''"""Locate the JDK bin directory used by the Java graders.

Order: $MAINT_JAVA_HOME/bin, $JAVA_HOME/bin, then the directory of `javac` on PATH (symlinks resolved).
The study validated these graders on JDK 17; docs/SETUP.md explains how to check another version.
"""
import os, shutil
from pathlib import Path


def jdk_bin():
    for var in ('MAINT_JAVA_HOME', 'JAVA_HOME'):
        if os.environ.get(var):
            return Path(os.environ[var]) / 'bin'
    javac = shutil.which('javac')
    if not javac:
        raise RuntimeError('javac not found: install a JDK or set MAINT_JAVA_HOME')
    return Path(os.path.realpath(javac)).parent
'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--study', required=True, type=Path)
    study = ap.parse_args().study.resolve()
    for fam, files in FAMILIES.items():
        vdir = REPO / 'graders' / fam / 'vendor'
        vdir.mkdir(parents=True, exist_ok=True)
        record = []
        for name, src in files.items():
            data = (study / src).read_text()
            text = data
            applied = []
            for old, new in PATCHES.get((fam, name), []):
                n = text.count(old)
                if n != 1:
                    raise SystemExit(f'{fam}/{name}: patch matched {n} times: {old[:80]!r}')
                text = text.replace(old, new)
                applied.append(dict(old=old, new=new))
            if fam == 'java-slice-stage8' and name == 'fixtures.py':
                text += '\n# [vendored] class names copied from inspection/records/<index>/record.json (classNameBefore)\n'
                names = {}
                for line in (study / 'stage8-swe-replacement/freeze_sources.py').read_text().splitlines():
                    if line.startswith('SELECTED='):
                        for i, key in eval(line.split('=', 1)[1]):
                            r = json.loads((study / f'stage8-swe-replacement/inspection/records/{i}/record.json').read_text())
                            names[key] = r['classNameBefore'].split('.')[-1]
                text += 'CLASS_NAMES=' + json.dumps(names, sort_keys=True) + '\n'
                applied.append(dict(old='(append)', new='CLASS_NAMES table'))
            (vdir / name).write_text(text)
            record.append(dict(file=name, original_path=src, original_sha256=sha(data.encode()),
                               vendored_sha256=sha(text.encode()), patches=applied))
        if fam.startswith('java-'):
            (vdir / 'jdk_locator.py').write_text(JDK_LOCATOR)
            record.append(dict(file='jdk_locator.py', original_path=None, note='new helper'))
        (vdir / 'VENDORED.json').write_text(json.dumps(dict(family=fam, files=record), indent=1) + '\n')
        print(fam, len(files), 'files,', sum(len(r.get('patches', [])) for r in record), 'patches')


if __name__ == '__main__':
    main()

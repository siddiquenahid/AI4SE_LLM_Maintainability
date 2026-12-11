"""variants/repo_variants.py (the 5 checks, unchanged) with the rules of this folder (rules.py).

  PYTHON_WITH_LIBCST check_variants.py [--rule R ...] <the arguments of repo_variants.py>

Without --rule: all four rules of rules.TRANSFORMS (naming, control_flow_extended, decomposition, duplication).
--rule R (repeatable) keeps only those, e.g. --rule control_flow_extended for the new rule alone.
Started by variants/run_variants.py --rules swe_bench (run.py repo-variants --rules swe_bench).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'variants'))
import rules  # noqa: E402
import repo_variants as R  # noqa: E402

argv, keep = sys.argv[1:], []
while '--rule' in argv:
    i = argv.index('--rule')
    keep.append(argv[i + 1])
    del argv[i:i + 2]
unknown = [r for r in keep if r not in rules.TRANSFORMS]
if unknown:
    raise SystemExit(f'unknown rule(s) {unknown}; the rules are {rules.TRANSFORMS}')


class _Whole:
    TRANSFORMS = tuple(r for r in rules.TRANSFORMS if not keep or r in keep)
    apply = staticmethod(rules.apply)


class _Scoped:
    apply = staticmethod(rules.apply_scoped)


R.T, R.S = _Whole, _Scoped
sys.argv = [sys.argv[0], *argv]
if __name__ == '__main__':
    R.main()

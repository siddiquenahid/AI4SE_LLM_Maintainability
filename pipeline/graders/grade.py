"""Grades one answer to one task, on the original (v0) or the rewritten (v1) code.
Usage: python3 graders/grade.py TASK_DIR VARIANT ANSWER_FILE
"""
import importlib.util, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from _lib import TaskContext  # noqa: E402


def load_adapter(family):
    fam_dir = HERE / family
    vendor = fam_dir / 'vendor'
    if vendor.is_dir():
        sys.path.insert(0, str(vendor))
    spec = importlib.util.spec_from_file_location(f'adapter_{family.replace("-", "_")}', fam_dir / 'adapter.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grade(task_dir, variant, answer):
    if variant not in ('v0', 'v1'):
        raise ValueError('variant must be v0 or v1')
    ctx = TaskContext(task_dir)
    adapter = load_adapter(ctx.family)
    started = time.monotonic()
    details = adapter.grade(ctx, variant, answer)
    return dict(task_id=ctx.record['task_id'], variant=variant, grader=ctx.family,
                passed=bool(details.get('passed')), grading_seconds=round(time.monotonic() - started, 3),
                details=details)


def main():
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    task_dir, variant, answer_file = sys.argv[1:]
    try:
        out = grade(task_dir, variant, Path(answer_file).read_text())
    except Exception as e:
        print(json.dumps(dict(error=type(e).__name__, message=str(e))))
        sys.exit(2)
    print(json.dumps(out, default=str))


if __name__ == '__main__':
    main()

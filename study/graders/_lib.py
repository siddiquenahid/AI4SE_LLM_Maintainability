"""Shared helpers for grader adapters: task loading and strict JSON comparison."""
import json
from pathlib import Path


class TaskContext:
    """Everything an adapter needs, resolved from an exported task folder (pairs/<pair>/tasks/<type>/)."""

    def __init__(self, task_dir):
        self.dir = Path(task_dir).resolve()
        self.meta = json.loads((self.dir / 'task.json').read_text())
        self.record = self.meta['record']
        self.spec = json.loads((self.dir / 'grading/spec.json').read_text())
        self.pair_dir = self.dir.parents[1]
        self.pair = json.loads((self.pair_dir / 'pair.json').read_text())
        self.family = self.meta['grader']
        self.original_task_id = self.meta['original_task_id']
        self.original_pair_id = self.original_task_id.split('/')[0]

    def path(self, rel):
        """Resolve a path stored in task.json / spec.json (relative to the task folder)."""
        return self.dir / rel


def strict_json(s):
    """json.loads that rejects duplicate keys and NaN/Infinity."""
    def obj(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError('duplicate key')
            d[k] = v
        return d

    def bad(x):
        raise ValueError('nonfinite number')
    return json.loads(s, object_pairs_hook=obj, parse_constant=bad)


def typed_equal(a, b):
    """Exact structural equality with exact types (1 != 1.0, True != 1); dict key order ignored."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(typed_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(typed_equal(x, y) for x, y in zip(a, b))
    return a == b

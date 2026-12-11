"""swebench_featbench/variants_llm/splice.py: applying a model's function edits and keeping only confirmed changes."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'swebench_featbench' / 'variants_llm'))
import splice  # noqa: E402

SRC = '''import os


def _norm(path):
    return path.replace("\\\\", "/")


class Store:
    def save(self, name):
        cleaned = _norm(name)
        text = """keep
  this"""
        return cleaned + text

    def load(self, name):
        cleaned_name = _norm(name)
        return cleaned_name

    def unused(self, value):
        doubled = value * 2
        return doubled

    @property
    def size(self):
        return 1

    @size.setter
    def size(self, value):
        self._size = value
'''

ANSWER = '''<function file="m.py" name="Store.save">
    def save(self, name):
        x = name.replace("\\\\", "/")
        text = """keep
  this"""
        return x + text
</function>
<function file="m.py" name="Store.load">
def load(self, name):
    s = name.replace("\\\\", "/")
    return s
</function>
<function file="m.py" name="Store.unused">
    def unused(self, value):
        tmp = value * 2
        return tmp
</function>
<function file="m.py" name="Store.size#2">
    @size.setter
    def size(self, value):
        self._size = value
</function>
<function file="m.py" name="Store.load">
    def load(self, other):
        return other
</function>
<inlined file="m.py" name="_norm"/>
<removed file="m.py" name="_norm"/>
<notes>inlined _norm</notes>'''


class SpliceTest(unittest.TestCase):
    def setUp(self):
        self.ans = splice.parse_answer(ANSWER)
        self.orig = {'m.py': SRC}

    def test_parse(self):
        self.assertEqual(len(self.ans['edits']), 5)
        self.assertEqual(self.ans['removed'], [('m.py', '_norm')])
        self.assertEqual(self.ans['notes'], 'inlined _norm')

    def test_build_reindents_and_keeps_strings(self):
        contents, applied, ignored, removed = splice.build(self.orig, self.ans['edits'][:3], self.ans['removed'])
        out = contents['m.py']
        self.assertIn('    def load(self, name):\n        s = name.replace', out)   # re-indented from column 0
        self.assertIn('"""keep\n  this"""', out)                                    # string content untouched
        self.assertNotIn('def _norm', out)
        self.assertEqual(removed, [('m.py', '_norm')])
        ns = {}
        exec(compile(out, 'm.py', 'exec'), ns)
        self.assertEqual(ns['Store']().save('a\\b'), 'a/bkeep\n  this')

    def test_signature_change_is_ignored(self):
        _, applied, ignored, _ = splice.build(self.orig, self.ans['edits'][4:5], [])
        self.assertEqual(applied, [])
        self.assertIn('parameters', ignored[0][1])

    def test_confirm_drops_uncalled(self):
        called = {'m.py::Store.save', 'm.py::Store.load', 'm.py::Store.size#2', 'm.py::_norm'}
        contents, kept, removed, info = splice.confirm(['m.py'], self.orig, self.ans['edits'][:3], self.ans['removed'], called, called)
        self.assertNotIn('tmp = value', contents['m.py'])          # Store.unused is not called: not allowed, ignored
        self.assertEqual(sorted(e['name'] for e in kept), ['Store.load', 'Store.save'])
        # if the helper itself was never called, it is put back and its callers' edits are dropped
        called2 = called - {'m.py::_norm'}
        contents2, kept2, removed2, info2 = splice.confirm(['m.py'], self.orig, self.ans['edits'][:3], self.ans['removed'], called2, None)
        self.assertEqual(contents2['m.py'].count('def _norm'), 1)
        self.assertEqual(removed2, [])
        self.assertNotIn('Store.save', [e['name'] for e in kept2])

    def test_removed_identifiers_and_reference(self):
        called = {'m.py::Store.save', 'm.py::Store.load', 'm.py::_norm'}
        contents, kept, removed, _ = splice.confirm(['m.py'], self.orig, self.ans['edits'][:2], self.ans['removed'], called, called)
        self.assertIn('cleaned_name', splice.removed_identifiers(['m.py'], self.orig, contents))
        gold = {'m.py': SRC.replace('cleaned_name = _norm(name)\n        return cleaned_name',
                                    'cleaned_name = _norm(name)\n        return cleaned_name.lower()')}
        ref, in_gold = splice.reference(['m.py'], self.orig, gold, contents, kept, removed, self.ans['inlined'])
        self.assertIn('cleaned_name.lower()', ref['m.py'])        # the fixed function keeps its gold form
        self.assertIn('x = name.replace', ref['m.py'])            # the variant's other change is carried over
        self.assertIn('def _norm', ref['m.py'])                   # gold's load still calls the helper
        self.assertEqual(in_gold, ['m.py::Store.load'])


if __name__ == '__main__':
    unittest.main()

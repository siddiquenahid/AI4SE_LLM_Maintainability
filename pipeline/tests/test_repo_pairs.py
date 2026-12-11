"""Repository pairs (pairs/repo-*, construction/repo_pairs/build.py) and the repo-tests grader's sandbox wiring.
Grading itself needs the task environments (a lab machine); see graders/selftest.py with MAINT_REPO_WORK."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'stages'))
import grade as G  # noqa: E402

PAIRS = sorted((ROOT / 'pairs').glob('repo-*'))
SF = ROOT / 'swebench_featbench'
INDEX = {e['instance_id']: e for e in json.loads((SF / 'tasks/index.json').read_text())}


def task_dir(p):
    return next(x for x in (p / 'tasks').iterdir() if x.is_dir())


class RepoPairsTest(unittest.TestCase):
    def test_there_are_pairs_and_a_cohort(self):
        self.assertGreater(len(PAIRS), 0)
        cohort = [l for l in (ROOT / 'cohorts/repo-generated.txt').read_text().splitlines() if l and not l.startswith('#')]
        self.assertEqual(sorted(cohort), [p.name for p in PAIRS])

    def test_prompts_differ_only_in_the_code(self):
        for p in PAIRS:
            td = task_dir(p)
            target = json.loads((td / 'grading/spec.json').read_text())['target']
            marker = f'File `{target}`:\n```python\n'
            heads, codes = [], []
            for v in ('v0', 'v1'):
                text = (td / f'prompt.{v}.txt').read_text()
                head, code = text.rsplit(marker, 1)      # the issue text itself may contain fences
                self.assertTrue(code.endswith('\n```\n'), p.name)
                heads.append(head)
                codes.append(code[:-len('\n```\n')])
                self.assertEqual(codes[-1], (p / f'{v}.py').read_text().rstrip('\n'), p.name)
            self.assertEqual(heads[0], heads[1], p.name)

    def test_nothing_private_or_answer_in_the_prompt(self):
        for p in PAIRS:
            td = task_dir(p)
            prompt = (td / 'prompt.v0.txt').read_text()
            gold = (td / 'grading/reference.v0.py').read_text()
            self.assertNotEqual(gold.rstrip('\n'), (p / 'v0.py').read_text().rstrip('\n'), p.name)
            self.assertNotIn(gold.rstrip('\n'), prompt, p.name)
            self.assertNotIn('test.patch', prompt)

    def test_dataset_tests_are_byte_identical(self):
        for p in PAIRS:
            td = task_dir(p)
            spec = json.loads((td / 'grading/spec.json').read_text())
            src = SF / INDEX[spec['instance_id']]['folder'] / 'test.patch'
            self.assertEqual((td / 'grading/tests/test.patch').read_bytes(), src.read_bytes(), p.name)
            for k in ('instance_id', 'base_commit', 'target', 'test_command_kind', 'test_files', 'FAIL_TO_PASS', 'PASS_TO_PASS'):
                self.assertIn(k, spec)

    def test_v0_reference_is_the_gold_patch(self):
        p = PAIRS[0]
        td = task_dir(p)
        spec = json.loads((td / 'grading/spec.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / spec['target']
            f.parent.mkdir(parents=True)
            f.write_text((p / 'v0.py').read_text())
            gold = (SF / INDEX[spec['instance_id']]['folder'] / 'gold.patch').read_text()
            subprocess.run(['git', 'apply', '-'], cwd=d, input=gold if gold.endswith('\n') else gold + '\n', text=True, check=True)
            self.assertEqual(f.read_text(), (td / 'grading/reference.v0.py').read_text())

    def test_own_direction_groups(self):
        sys.path.insert(0, str(ROOT / 'stages'))
        import package
        for p in PAIRS:
            intent = json.loads((p / 'pair.json').read_text())['record']['construction_intent']
            self.assertTrue(package.DIRECTION[intent].startswith('repo-'), p.name)


class SandboxWiringTest(unittest.TestCase):
    def run_dir(self):
        d = Path(tempfile.mkdtemp())
        (d / 'bundle').mkdir()
        (d / 'bundle/pairs').symlink_to(ROOT / 'pairs')
        return d

    def test_other_tasks_get_no_repository_mounts(self):
        job = dict(task_dir='pairs/gen-naming-h20/tasks/bug_repair')
        self.assertEqual(G.repo_task(self.run_dir(), dict(server={}), job), ([], {}))

    def test_repository_tasks_get_a_temporary_overlay(self):
        td = task_dir(PAIRS[0])
        iid = json.loads((td / 'grading/spec.json').read_text())['instance_id']
        job = dict(task_dir=str(td.relative_to(ROOT)))
        args, env = G.repo_task(self.run_dir(), dict(server=dict(repo_work='/w')), job)
        repo = f'/w/tasks/{iid}/repo'
        self.assertEqual(args, ['--ro-bind', '/w', '/w', '--overlay-src', repo, '--tmp-overlay', repo])
        self.assertEqual(env, dict(MAINT_REPO_WORK='/w', MAINT_REPO_OVERLAY=repo))
        argv = G.bwrap_argv(dict(python='/usr/bin/python3'), '/box/x', 'v0', self.run_dir(), '/tmp/a', (args, env))
        self.assertIn('--unshare-all', argv)
        self.assertLess(argv.index('--tmp-overlay'), argv.index('/box/graders/grade.py'))

    def test_selftest_skips_without_environments(self):
        env = {k: v for k, v in os.environ.items() if k != 'MAINT_REPO_WORK'}
        r = subprocess.run([sys.executable, '-B', str(ROOT / 'graders/selftest.py'), '--grader', 'repo-tests'],
                           capture_output=True, text=True, env=env)
        self.assertIn('skipped', r.stdout)
        self.assertIn('TOTAL 0/0', r.stdout)


if __name__ == '__main__':
    unittest.main()

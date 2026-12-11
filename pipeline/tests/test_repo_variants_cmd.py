"""`run.py repo-variants`: task folders -> probe input, readiness of task environments, default machine paths."""
import argparse, json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'swebench_featbench' / 'variants'))
sys.path.insert(0, str(ROOT))
import run_variants as RV  # noqa: E402
import run  # noqa: E402

INDEX = json.loads((ROOT / 'swebench_featbench/tasks/index.json').read_text())


def folder(benchmark):
    e = next(e for e in INDEX if e['benchmark'].startswith(benchmark))
    return ROOT / 'swebench_featbench' / e['folder']


class ProbeTaskTest(unittest.TestCase):
    def test_swe_bench_task_has_the_recipe(self):
        f = folder('swe')
        t = RV.probe_task(f)
        for k in ('instance_id', 'repo', 'base_commit', 'FAIL_TO_PASS', 'PASS_TO_PASS', 'python', 'packages',
                  'environment_yml', 'patch', 'test_patch'):
            self.assertIn(k, t)
        self.assertEqual(t['patch'], (f / 'gold.patch').read_text())
        self.assertEqual(t['test_patch'], (f / 'test.patch').read_text())
        self.assertTrue(t['python'])

    def test_featbench_task_resolves_by_date(self):
        t = RV.probe_task(folder('featbench'))
        self.assertTrue(t['created_at'])
        self.assertNotIn('environment_yml', t)   # FeatBench publishes no recipe; probe.py picks the Python itself

    def test_every_selected_task_converts(self):
        for e in INDEX:
            RV.probe_task(ROOT / 'swebench_featbench' / e['folder'])


class ReadyTest(unittest.TestCase):
    def test_ready_needs_files_and_a_reproduced_result(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            self.assertFalse(RV.ready(w, 'x'))
            (w / 'tasks/x/repo/.git').mkdir(parents=True)
            (w / 'tasks/x/venv/bin').mkdir(parents=True)
            (w / 'tasks/x/venv/bin/python').write_text('')
            self.assertFalse(RV.ready(w, 'x'))                    # no probe result yet
            (w / 'results.jsonl').write_text(json.dumps(dict(instance_id='x', status='reproduced')) + '\n')
            self.assertTrue(RV.ready(w, 'x'))
            with open(w / 'results.jsonl', 'a') as f:            # the latest result counts
                f.write(json.dumps(dict(instance_id='x', status='error')) + '\n')
            self.assertFalse(RV.ready(w, 'x'))


class PathsTest(unittest.TestCase):
    def test_defaults_follow_the_profile(self):
        prof = dict(remote_root='/srv/lab/maintainability-repro', model_dirs=['/scratch/u/maintainability-models'],
                    vllm_python='/srv/lab/maintainability-data/envs/vllm-0.34.0/bin/python', setup=dict(uv='/srv/lab/.local/bin/uv'))
        args = argparse.Namespace(work=None)
        self.assertEqual(run.repo_variant_paths(prof, args),
                         ('/scratch/u/maint-repo-work', '/srv/lab/maintainability-data/envs/libcst-1.8.6', '/srv/lab/.local/bin/uv'))
        prof['repo_work'] = '/scratch/u/other'
        self.assertEqual(run.repo_variant_paths(prof, args)[0], '/scratch/u/other')
        self.assertEqual(run.repo_variant_paths(prof, argparse.Namespace(work='/w'))[0], '/w')

    def test_controller_environments_are_never_uploaded(self):
        for e in ('.venv/', 'swebench_featbench/variants_llm/work/', 'swebench_featbench/variants_runs/'):
            self.assertIn(e, run.CODE_EXCLUDES)


class LlmGenTest(unittest.TestCase):
    """--llm-gen: the model's answers are uploaded into the run folder and the driver checks them (no machine needed)."""

    def test_answers_are_uploaded_and_passed_to_the_driver(self):
        calls = {'remote': [], 'rsync': []}

        class Done:
            returncode, stdout = 1, ''
        saved = run.remote, run.rsync, run.server_path
        with tempfile.TemporaryDirectory() as d:
            gen = Path(d) / 'gen'
            (gen / 'x/naming').mkdir(parents=True)
            prof = Path(d) / 'p.json'
            prof.write_text(json.dumps(dict(ssh=dict(target='lab-test'), remote_root='/r', model_dirs=['/m'],
                                             vllm_python='/e/vllm/bin/python', setup=dict(uv='/u'))))
            run.remote = lambda p, cmd, **k: calls['remote'].append(cmd) or Done()
            run.rsync = lambda p, src, dst, **k: calls['rsync'].append((src, dst, k.get('excludes')))
            run.server_path = lambda a: prof
            try:
                run.cmd_repo_variants(argparse.Namespace(
                    server='s', run_id='llm-1', work=None, jobs=2, only='x', envs_only=False, rules=None, rule=None,
                    tasks_root='swebench_featbench/swe_bench/tasks', llm_gen=str(gen), status=False, fetch=False,
                    stop=False, detach=True))
            finally:
                run.remote, run.rsync, run.server_path = saved
        up = [c for c in calls['rsync'] if c[1].endswith('/runs/llm-1/gen/')]
        self.assertEqual(len(up), 1)
        self.assertEqual(up[0][0], f'{gen.resolve()}/')
        self.assertIn('prompt.txt', up[0][2])                      # only answers and usage go up
        start = [c for c in calls['remote'] if c.startswith('tmux new-session')]
        self.assertEqual(len(start), 1)
        self.assertIn('--llm-gen runs/llm-1/gen', start[0])

    def test_driver_refuses_rules_with_llm_gen(self):
        with self.assertRaises(SystemExit):
            saved = sys.argv
            sys.argv = ['run_variants.py', '--run-dir', 'r', '--work', 'w', '--uv', 'u', '--libcst-env', 'e',
                        '--llm-gen', 'g', '--rules', 'swe_bench']
            try:
                RV.main()
            finally:
                sys.argv = saved


if __name__ == '__main__':
    unittest.main()

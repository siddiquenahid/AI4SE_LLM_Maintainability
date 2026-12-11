"""Private machine settings never reach committed run files; tools/check_private.py catches leaks.

run: python3.12 -m unittest discover -s tests -v
private-check: test-fixture (made-up user "alice"; see tools/check_private.py)
"""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'stages'))
sys.path.insert(0, str(REPO / 'tools'))
from stagelib import load_config, merge_server, split_server  # noqa: E402
import check_private  # noqa: E402

SECRETS = ['alice-gpu', 'gpu7.cs.example-univ.edu', '/home/alice', '/Users/alice', 'cm-alice.sock', '/scratch/alice']
PROFILE = {
    'description': 'alice-gpu: NVIDIA RTX A5000 (24564 MiB)',
    'ssh': {'target': 'alice-gpu', 'options': ['-F', '/Users/alice/.ssh/config', '-o', 'HostName=gpu7.cs.example-univ.edu',
                                               '-o', 'ControlPath=/Users/alice/.ssh/cm-alice.sock']},
    'remote_root': '/home/alice/maintainability-repro', 'controller_python': '/usr/bin/python3',
    'vllm_python': '/home/alice/data/envs/vllm-0.34.0/bin/python',
    'model_dirs': ['/scratch/alice/maintainability-models', '/home/alice/data/models'],
    'served_model_name': 'study-model', 'port': 18082, 'startup_timeout_seconds': 1800, 'env': {'CUDA_VISIBLE_DEVICES': '0'},
    'gpu': {'name': 'NVIDIA RTX A5000', 'total_mib': 24564, 'compute_cap': '8.6'},
    'grading': {'sandbox': 'bwrap', 'python': '/home/alice/py/bin/python3', 'jobs': 8, 'timeout_seconds': 600, 'env': {}},
    'setup': {'python312': None, 'uv': '/home/alice/.local/bin/uv',
              'generated_from': {'hostname': 'alice-gpu', 'gpu': 'NVIDIA RTX A5000', 'gpu_total_mib': 24564}},
    'some_future_field': '/home/alice/new',
}


class PrivacyTest(unittest.TestCase):
    def test_split_keeps_every_private_value_out_of_the_public_part(self):
        public, private = split_server(PROFILE)
        blob = json.dumps(public)
        for s in SECRETS:
            self.assertNotIn(s, blob)
        self.assertIn('some_future_field', private)                 # unknown keys default to private
        self.assertEqual(public['gpu']['name'], 'NVIDIA RTX A5000')
        self.assertEqual(public['grading'], {'sandbox': 'bwrap', 'jobs': 8, 'timeout_seconds': 600, 'env': {}})
        self.assertEqual(merge_server(public, private), PROFILE)

    def test_package_writes_private_settings_only_to_machine_json(self):
        tmp = Path(tempfile.mkdtemp())
        prof = tmp / 'alice-gpu.json'
        prof.write_text(json.dumps(PROFILE))
        run = tmp / 'runs' / 'r1'
        r = subprocess.run([sys.executable, '-B', REPO / 'stages/package.py', '--config', REPO / 'configs/smoke.json',
                            '--server', prof, '--run-dir', run], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        for f in run.rglob('*'):
            if f.is_file() and f.name != 'machine.json':
                text = f.read_text(errors='replace')
                for s in SECRETS:
                    self.assertNotIn(s, text, f)
        self.assertIn('/home/alice', (run / 'machine.json').read_text())
        self.assertEqual(load_config(run)['server']['vllm_python'], PROFILE['vllm_python'])   # stages still get the paths

    def test_checker_flags_leaks_and_allows_placeholders(self):
        bad = ['see /home/alice/x', 'path /Users/bob/Documents', 'token ghp_' + 'a' * 36, '-o ControlPath=/tmp/x.sock',
               'mail alice@gmail.com', '-----BEGIN OPENSSH ' + 'PRIVATE KEY-----']
        for line in bad:
            self.assertTrue(check_private.check('docs/x.md', line, {}), line)
        good = ['/home/USER/maintainability-repro', '/home/me/data', 'me@bastion.example.edu', 'hostname=probe["hostname"]',
                'ControlPath ~/.ssh/cm-%r@%h:%p', '/home/alice/x  # private-check: ok']
        for line in good:
            self.assertFalse(check_private.check('docs/x.md', line, {}), line)
        self.assertTrue(check_private.check('docs/x.md', 'ran on alice-gpu', {'alice-gpu': 'ssh target'}))
        self.assertFalse(check_private.check('pairs/p/v0.java', ' * @author Someone <someone@upstream.org>', {}))

    def test_repository_is_clean(self):
        r = subprocess.run([sys.executable, REPO / 'tools/check_private.py'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


if __name__ == '__main__':
    unittest.main()

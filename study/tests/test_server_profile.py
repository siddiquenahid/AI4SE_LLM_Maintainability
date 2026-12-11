"""Tests for `run.py init-server`'s profile builder (stages/setup/server_profile.py), with fake machine probes.

run: python3.12 -m unittest discover -s tests -v
"""
import copy, json, subprocess, sys, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'stages/setup'))
import server_profile as sp  # noqa: E402

# Shaped like a real probe of the reference GPU server (2026-11-18).
GOOD = dict(system='Linux', machine='x86_64', hostname='gpu-box', home='/home/me', user='me', os='Ubuntu 24.04 LTS',
            pythons=[dict(name='python3', path='/usr/bin/python3', version='3.12.3')],
            tools=dict(tmux=True, rsync=True, bwrap=True, javac=True, java=True, **{'nvidia-smi': True}, uv=False, conda=False),
            uv=None, javac='javac 17.0.12', bwrap_works=True, bwrap_error='',
            gpus=[dict(index=0, name='NVIDIA RTX PRO 5000 Blackwell', total_mib=48935, free_mib=47986, compute_cap='12.0', driver='595.91')],
            cuda_driver_supports=[13, 2], root='/home/me/maintainability-repro', free_disk_gb=500,
            vllm_python=f'/home/me/maintainability-data/envs/vllm-{sp.VLLM_VERSION}/bin/python', vllm_python_info=f'3.12.3 {sp.VLLM_VERSION}',
            model_dirs=['/home/me/maintainability-data/models'], scratch=None, scratch_free_gb=None, free_port=18082)


def probe(**changes):
    p = copy.deepcopy(GOOD)
    p.update(changes)
    return p


def levels(findings, level):
    return [m for l, m in findings if l == level]


class ProfileTest(unittest.TestCase):
    def test_reference_machine_profile_is_model_independent(self):
        prof, found = sp.build_profile('box', GOOD, ssh={'target': 'box', 'options': []})
        self.assertEqual(levels(found, 'fail') + levels(found, 'todo'), [])
        for key in ('model_path', 'model_id', 'vllm_args', 'max_model_len', 'gpu_memory_utilization', 'min_free_gpu_mib'):
            self.assertNotIn(key, prof)                                     # model settings live in models/<name>.json
        self.assertEqual(prof['vllm_python'], GOOD['vllm_python'])
        self.assertEqual(prof['model_dirs'], GOOD['model_dirs'])
        self.assertEqual(prof['env']['CUDA_VISIBLE_DEVICES'], '0')
        self.assertNotIn('VLLM_ATTENTION_BACKEND', prof['env'])              # removed in vLLM 0.34
        self.assertEqual(prof['grading']['sandbox'], 'bwrap')
        self.assertEqual(prof['remote_root'], '/home/me/maintainability-repro')
        self.assertEqual(prof['controller_python'], '/usr/bin/python3')

    def test_scratch_disk_is_used_for_models_unless_told(self):
        p = probe(scratch='/scratch/me', scratch_free_gb=900)
        prof, found = sp.build_profile('b', p)
        self.assertEqual(prof['model_dirs'], ['/scratch/me/maintainability-models', '/home/me/maintainability-data/models'])
        prof, found = sp.build_profile('b', dict(p, model_dirs=['/data/m']), model_dirs_given=True)
        self.assertEqual(prof['model_dirs'], ['/data/m'])

    def test_busy_gpu_is_reported(self):
        prof, found = sp.build_profile('b', probe(gpus=[dict(GOOD['gpus'][0], free_mib=10000)]))
        self.assertTrue(any('in use right now' in m for m in levels(found, 'warn')))

    def test_picks_the_freest_gpu_unless_told(self):
        gpus = [dict(GOOD['gpus'][0], index=0, free_mib=2000), dict(GOOD['gpus'][0], index=1, free_mib=40000)]
        self.assertEqual(sp.build_profile('b', probe(gpus=gpus))[0]['env']['CUDA_VISIBLE_DEVICES'], '1')
        prof, found = sp.build_profile('b', probe(gpus=gpus), gpu=0)
        self.assertEqual(prof['env']['CUDA_VISIBLE_DEVICES'], '0')
        self.assertTrue(any('in use right now' in m for m in levels(found, 'warn')))

    def test_problems_are_reported(self):
        cases = [
            (dict(system='Darwin'), 'needs Linux'),
            (dict(gpus=[]), 'no NVIDIA GPU'),
            (dict(cuda_driver_supports=[12, 8]), 'driver >= 580'),
            (dict(gpus=[dict(GOOD['gpus'][0], compute_cap='7.0')]), 'too old'),
            (dict(tools=dict(GOOD['tools'], bwrap=False)), 'bubblewrap'),
            (dict(bwrap_works=False, bwrap_error='setting up uid map: Permission denied'), 'user namespaces'),
            (dict(tools=dict(GOOD['tools'], javac=False)), 'javac'),
            (dict(pythons=[dict(name='python3', path='/usr/bin/python3', version='3.10.12')], vllm_python_info=''), 'python >= 3.12'),
        ]
        for change, text in cases:
            found = sp.build_profile('b', probe(**change), ssh={'target': 'b', 'options': []})[1]
            self.assertTrue(any(text in m for m in levels(found, 'fail')), (change, found))

    def test_turing_gpu_is_a_warning(self):
        prof, found = sp.build_profile('b', probe(gpus=[dict(GOOD['gpus'][0], compute_cap='7.5')]))
        self.assertTrue(any('need >= 8.0' in m for m in levels(found, 'warn')))
        self.assertEqual(levels(found, 'fail'), [])

    def test_missing_env_becomes_a_setup_step(self):
        p = probe(vllm_python_info='', pythons=[dict(name='python3', path='/usr/bin/python3', version='3.13.1')])
        prof, found = sp.build_profile('b', p)
        todo = levels(found, 'todo')
        self.assertEqual(len(todo), 1)
        self.assertIn('setup-server', todo[0])
        self.assertIn('install CPython 3.12 or uv', todo[0])
        self.assertIsNone(prof['setup']['python312'])
        self.assertIn('uv installs', levels(sp.build_profile('b', dict(p, uv='/home/me/.local/bin/uv'))[1], 'todo')[0])

    def test_no_system_312_falls_back_to_vllm_python(self):
        prof, found = sp.build_profile('b', probe(pythons=[dict(name='python3', path='/usr/bin/python3', version='3.10.12')]))
        self.assertEqual(prof['controller_python'], GOOD['vllm_python'])
        self.assertEqual(prof['grading']['python'], GOOD['vllm_python'])
        self.assertEqual(levels(found, 'fail'), [])

    def test_local_profile_has_no_ssh_fields(self):
        prof, _ = sp.build_profile('here', GOOD)
        self.assertNotIn('ssh', prof)
        self.assertNotIn('remote_root', prof)

    def test_probe_script_runs_here(self):
        """The real probe runs on any machine (it reports, it does not judge)."""
        want = json.dumps(dict(sp.default_paths(), port=18082))
        r = subprocess.run([sys.executable, '-c', sp.PROBE_SCRIPT, want], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        for key in GOOD:
            self.assertIn(key, out)
        self.assertTrue(out['root'].startswith(out['home']))                 # $HOME expanded on the target machine
        prof, found = sp.build_profile('here', out)                          # and the builder accepts it
        self.assertIn('model_dirs', prof)


if __name__ == '__main__':
    unittest.main()

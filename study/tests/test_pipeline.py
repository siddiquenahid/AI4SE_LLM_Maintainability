"""End-to-end pipeline tests with a fake OpenAI-compatible server (no GPU, no model).

run: python3.12 -m unittest discover -s tests -v

The fake server answers each prompt with that task's reference answer (so it should pass), except:
  - v1 answers in round 1 are deliberately empty (must fail)
  - v0 answers in round 0 are wrapped in a ```fence``` (fail strict, pass single_fence)
Every v1 answer also comes with a thinking section (message.reasoning_content, like a vLLM reasoning parser).
It also implements /tokenize (characters / 3, for chat messages or plain text) and counts requests so resume can
be checked.
"""
import json, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = sys.executable
LOCAL = REPO / 'configs/servers/local-dev.json'   # experiment configs name no machine; tests pass this one


REASONING = 'Let me trace the code step by step. ' * 9


class Fake:
    answers = {}
    requests = 0
    max_len = 32768
    last_body = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        prompt = body['messages'][-1]['content'] if 'messages' in body else body['prompt']
        if self.path == '/tokenize':
            return self._send(dict(count=len(prompt) // 3, max_model_len=Fake.max_len))
        Fake.requests += 1
        Fake.last_body = body
        variant, seed_answer = Fake.answers[prompt]
        text = seed_answer(body['seed'])
        reasoning = REASONING if variant == 'v1' else None
        self._send(dict(choices=[dict(message=dict(content=text, reasoning_content=reasoning), finish_reason='stop')],
                        usage=dict(prompt_tokens=len(prompt) // 3,
                                   completion_tokens=len(text) // 3 + (5 + len(REASONING) // 3 if variant == 'v1' else 0))))


def build_answers(bundle):
    jobs = [json.loads(l) for l in (bundle / 'jobs.jsonl').read_text().splitlines()]
    for j in jobs:
        prompt = (bundle / j['prompt_path']).read_text()
        td = bundle / j['task_dir']
        ref = next(f for f in sorted((td / 'grading').glob(f'reference.{j["variant"]}.*')) if f.suffix != '.patch').read_text()
        v = j['variant']

        def answer(seed, ref=ref, v=v):
            rep = seed - 17
            if v == 'v1' and rep == 1:
                return ''
            if v == 'v0' and rep == 0:
                return '```\n' + ref + '\n```'
            return ref
        Fake.answers[prompt] = (v, answer)


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.url = f'http://127.0.0.1:{cls.server.server_port}'
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        cfg = json.loads((REPO / 'configs/smoke.json').read_text())
        cfg.update(repetitions=2, concurrency=4,
                   decoding=dict(cfg['decoding'], temperature=0.2, top_p=0.95, seed_policy='per_repetition'))
        cls.cfg_path = cls.tmp / 'test-config.json'
        cls.cfg_path.write_text(json.dumps(cfg))
        cls.run_dir = cls.tmp / 'runs' / 'test-run'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.tmp)

    def stage(self, *args, ok=True):
        r = subprocess.run([PY, '-B', *map(str, args)], capture_output=True, text=True, cwd=REPO)
        if ok and r.returncode:
            self.fail(f'{args} failed:\n{r.stdout}\n{r.stderr}')
        return r

    def test_1_end_to_end_and_resume(self):
        self.stage(REPO / 'stages/package.py', '--config', self.cfg_path, '--server', LOCAL, '--run-dir', self.run_dir)
        build_answers(self.run_dir / 'bundle')
        jobs = (self.run_dir / 'bundle/jobs.jsonl').read_text().splitlines()
        self.stage(REPO / 'stages/generate.py', '--run-dir', self.run_dir, '--endpoint', self.url, '--model', 'fake-model')
        self.assertEqual(Fake.requests, len(jobs))
        self.assertEqual(len(list((self.run_dir / 'responses').glob('*.json'))), len(jobs))
        # resume: nothing new is requested
        self.stage(REPO / 'stages/generate.py', '--run-dir', self.run_dir, '--endpoint', self.url, '--model', 'fake-model')
        self.assertEqual(Fake.requests, len(jobs))
        self.stage(REPO / 'stages/grade.py', '--run-dir', self.run_dir)
        grades = [json.loads(p.read_text()) for p in (self.run_dir / 'grades').glob('*.json')]
        self.assertTrue(all(g['grading_error'] is None for g in grades), [g for g in grades if g['grading_error']][:1])
        for g in grades:
            if g['variant'] == 'v1' and g['repetition'] == 1:
                self.assertFalse(g['passed'], g['task_id'])            # empty answer
            elif g['variant'] == 'v0' and g['repetition'] == 0:
                self.assertFalse(g['views']['strict']['passed'])        # fenced: strict fails
                self.assertTrue(g['views']['single_fence']['passed'], g['task_id'])
                self.assertTrue(g['passed'], g['task_id'])              # primary view is single_fence
                self.assertTrue(g['views']['single_fence']['fence_removed'])
            else:
                self.assertTrue(g['passed'], (g['task_id'], g['variant'], g['repetition']))
        self.stage(REPO / 'stages/analyze.py', '--run-dir', self.run_dir)
        rep = json.loads((self.run_dir / 'report/report.json').read_text())
        self.assertEqual(rep['summary']['analyzed_answers'], len(jobs))
        self.assertEqual(rep['summary']['pass_rate'], {'v0': 1.0, 'v1': 0.5})   # fenced v0 answers pass under single_fence
        # recompute the token difference independently: per task mean over rounds, then per base group, then mean
        jobs_by = {j['attempt_id']: j for j in map(json.loads, jobs)}
        cells = {}
        for p in (self.run_dir / 'responses').glob('*.json'):
            r = json.loads(p.read_text())
            j = jobs_by[r['attempt_id']]
            cells[(j['direction_group'], j['base_id'], j['task_id'], j['variant'], j['repetition'])] = r['usage']['completion_tokens']
        for dg in {k[0] for k in cells}:
            groups = {}
            for (d, base, task, v, rep_), n in cells.items():
                if d == dg and v == 'v1':
                    groups.setdefault(base, {}).setdefault(task, []).append(n - cells[(d, base, task, 'v0', rep_)])
            means = [sum(sum(x) / len(x) for x in t.values()) / len(t) for t in groups.values()]
            tok = next(t for t in rep['primary_tests'] if t['outcome'] == 'output_tokens' and t['direction_group'] == dg)
            self.assertAlmostEqual(tok['mean_group_diff'], sum(means) / len(means))
            self.assertEqual(tok['groups'], len(groups))
        # reasoning vs answer tokens: v1 answers carry a thinking section, v0 answers none
        for p in (self.run_dir / 'responses').glob('*.json'):
            r = json.loads(p.read_text())
            ts = r['token_split']
            if r['variant'] == 'v1':
                self.assertEqual(r['reasoning'], REASONING)
                self.assertEqual(ts['reasoning_tokens'], len(REASONING) // 3)
            else:
                self.assertEqual((ts['reasoning_tokens'], ts['method']), (0, 'no reasoning section'))
            self.assertEqual(ts['reasoning_tokens'] + ts['answer_tokens'], r['usage']['completion_tokens'])
        rt = [t for t in rep['primary_tests'] if t['outcome'] == 'reasoning_tokens']
        self.assertTrue(rt and all(t['mean_group_diff'] == len(REASONING) // 3 and t['p_holm'] is None for t in rt))
        self.assertIn('## Tokens (main result)', (self.run_dir / 'report/REPORT.md').read_text())

    def test_2_bundle_is_frozen(self):
        cfg = json.loads(self.cfg_path.read_text())
        cfg['order_seed'] += 1
        other = self.tmp / 'changed.json'
        other.write_text(json.dumps(cfg))
        r = self.stage(REPO / 'stages/package.py', '--config', other, '--server', LOCAL, '--run-dir', self.run_dir, ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('different content', r.stdout + r.stderr)

    def test_3_too_long_prompts_stop_before_generation(self):
        run = self.tmp / 'runs' / 'too-long'
        self.stage(REPO / 'stages/package.py', '--config', self.cfg_path, '--server', LOCAL, '--run-dir', run)
        build_answers(run / 'bundle')
        before = Fake.requests
        Fake.max_len = 3000
        try:
            r = self.stage(REPO / 'stages/generate.py', '--run-dir', run, '--endpoint', self.url, '--model', 'fake-model',
                           '--max-model-len', '3000', ok=False)
        finally:
            Fake.max_len = 32768
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('do not fit', r.stdout + r.stderr)
        self.assertEqual(Fake.requests, before)
        self.assertFalse(list((run / 'responses').glob('*.json')))

    def test_4_schedule(self):
        jobs = [json.loads(l) for l in (self.run_dir / 'bundle/jobs.jsonl').read_text().splitlines()]
        for rep in (0, 1):
            seeds = {j['sampling']['seed'] for j in jobs if j['repetition'] == rep}
            self.assertEqual(seeds, {17 + rep})                         # same seed for v0 and v1 within a round
        for i in range(0, len(jobs), 2):                                # variants of a task are adjacent
            self.assertEqual(jobs[i]['task_id'], jobs[i + 1]['task_id'])
            self.assertNotEqual(jobs[i]['variant'], jobs[i + 1]['variant'])

    def test_5_single_fence_rule(self):
        sys.path.insert(0, str(REPO / 'stages'))
        from grade import single_fence
        self.assertEqual(single_fence('```python\nx = 1\n```'), ('x = 1', True))
        self.assertEqual(single_fence('```json\n{"a": 1}\n```\n'), ('{"a": 1}', True))
        self.assertEqual(single_fence('Here:\n```\nx\n```'), ('Here:\n```\nx\n```', False))
        self.assertEqual(single_fence('```\na\n```\n```\nb\n```')[1], False)
        self.assertEqual(single_fence('x = 1'), ('x = 1', False))

    def test_7_orchestrator_execute(self):
        run = self.tmp / 'runs' / 'orchestrated'
        self.stage(REPO / 'stages/package.py', '--config', self.cfg_path, '--server', LOCAL, '--run-dir', run)
        build_answers(run / 'bundle')
        self.stage(REPO / 'run.py', 'execute', '--run-dir', run, '--endpoint', self.url, '--endpoint-model', 'fake-model')
        status = json.loads((run / 'status.json').read_text())['stages']
        self.assertEqual({k: status[k]['state'] for k in ('generate', 'grade', 'analyze', 'pipeline')},
                         dict(generate='complete', grade='complete', analyze='complete', pipeline='complete'))
        self.assertTrue((run / 'report/attempts.csv').exists())

    def test_8_package_needs_a_machine(self):
        r = self.stage(REPO / 'stages/package.py', '--config', self.cfg_path, '--run-dir', self.tmp / 'runs' / 'no-server', ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--server', r.stdout + r.stderr)
        cfg = json.loads((self.run_dir / 'bundle/config.json').read_text())
        sys.path.insert(0, str(REPO / 'stages'))
        from stagelib import split_server
        public, private = split_server(json.loads(LOCAL.read_text()))
        self.assertNotIn('server_profile', cfg)                                       # machine identity stays private
        self.assertEqual(cfg['server'], public)                                       # the bundle records the public settings
        machine = json.loads((self.run_dir / 'machine.json').read_text())
        self.assertEqual(machine['server'], private)
        self.assertEqual(machine['profile'], str(LOCAL.resolve()))

    def test_9_model_file_sampling_and_request_fields(self):
        """A model-agnostic config takes the model file's recommended sampling and output budget; the model's request
        fields (reasoning_effort, chat_template_kwargs) are sent with every request; --model is required."""
        run = self.tmp / 'runs' / 'reasoning'
        cfg = REPO / 'configs/smoke-reasoning.json'
        r = self.stage(REPO / 'stages/package.py', '--config', cfg, '--server', LOCAL, '--run-dir', self.tmp / 'runs' / 'nomodel', ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--model', r.stdout + r.stderr)
        self.stage(REPO / 'stages/package.py', '--config', cfg, '--server', LOCAL, '--run-dir', run, '--model', 'qwen3.8-27b-fp8')
        spec = json.loads((REPO / 'models/qwen3.8-27b-fp8.json').read_text())
        b = json.loads((run / 'bundle/config.json').read_text())
        self.assertEqual(b['model']['id'], f'{spec["repository"]}@{spec["revision"]}')
        self.assertEqual(b['model']['serve'], spec['serve'])
        self.assertEqual(b['max_output_tokens'], spec['recommended']['max_output_tokens'])
        self.assertEqual(b['decoding'], dict(spec['recommended']['decoding'], seed=17, seed_policy='fixed'))
        build_answers(run / 'bundle')
        self.stage(REPO / 'stages/generate.py', '--run-dir', run, '--endpoint', self.url, '--model', 'fake-model',
                   '--max-model-len', str(spec['serve']['max_model_len']))
        self.assertEqual(Fake.last_body['reasoning_effort'], 'xhigh')
        self.assertEqual(Fake.last_body['chat_template_kwargs'], {'enable_thinking': True})
        self.assertEqual((Fake.last_body['top_k'], Fake.last_body['temperature']), (20, 1.0))

    def test_6_pairs_validate(self):
        r = self.stage(REPO / 'run.py', 'pairs', 'validate', ok=False)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:])


if __name__ == '__main__':
    unittest.main()

"""Agent mode end to end with a fake OpenAI-compatible server (no GPU, no model, no sandbox: trusted commands only).

run: python3 -m unittest tests.test_agent -v

The fake "model" plays a scripted agent on edit-c80-inline/bug_repair:
  round 0: first reply has no command (format error), then: cat source.py -> write the reference solution -> run
           python on it -> submit                                      (must pass)
  round 1: submits at once without editing                             (must fail: the bug is still there)
  round 2: keeps reading the file and never submits                     (stops at the step budget, fails)
It checks: one fresh workspace per attempt holding the variant's own program, identical task messages for v0 and v1,
matched per-step seeds, the step budget, format-error handling, trajectories, grading of the final file, and the
agent section of the report.
"""
import json, re, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PY = sys.executable
PAIR = 'edit-c80-inline'
REFERENCE = (REPO / 'pairs' / PAIR / 'tasks/bug_repair/grading/reference.v0.py').read_text()


class Fake:
    bodies = []


def bash(cmd, words='Next step.'):
    return f'{words}\n```bash\n{cmd}\n```'


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/tokenize':
            return self._send(dict(count=len(body.get('prompt', '')) // 3))
        Fake.bodies.append(body)
        step = sum(m['role'] == 'assistant' for m in body['messages'])
        rep = (body['seed'] - 17) % 1000
        if rep == 0:
            script = ['I will look first.',  # no command: format error
                      bash('cat source.py'),
                      bash(f"cat > source.py <<'MAINT_EOF'\n{REFERENCE.rstrip()}\nMAINT_EOF", 'Fix the condition.'),
                      bash('python3 -c "import source; print(\'ok\')"'),
                      bash('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT', 'Done.')]
            text = script[min(step, len(script) - 1)]
        elif rep == 1:
            text = bash('echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT')
        else:
            text = bash('head -3 source.py')
        n = sum(len(m['content']) for m in body['messages']) // 3
        self._send(dict(choices=[dict(message=dict(content=text), finish_reason='stop')],
                        usage=dict(prompt_tokens=n, completion_tokens=len(text) // 3)))


class AgentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.url = f'http://127.0.0.1:{cls.server.server_port}'
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        (cls.tmp / 'cohort.txt').write_text(PAIR + '\n')
        cfg = json.loads((REPO / 'configs/agent-generated-tight.json').read_text())
        cfg.update(cohort=str(cls.tmp / 'cohort.txt'), repetitions=3, concurrency=3, model='qwen2.5-coder-7b-instruct-awq',
                   decoding=dict(temperature=0.2, top_p=0.95, top_k=-1, min_p=0, seed=17, seed_policy='per_repetition',
                                 frequency_penalty=0, presence_penalty=0, repetition_penalty=1),
                   max_output_tokens=1024)
        cfg['agent'] = dict(cfg['agent'], max_steps=6)
        cls.cfg_path = cls.tmp / 'agent.json'
        cls.cfg_path.write_text(json.dumps(cfg))
        prof = json.loads((REPO / 'configs/servers/local-dev.json').read_text())
        prof['grading'] = dict(prof['grading'], python=PY, sandbox='none')
        cls.profile = cls.tmp / 'local.json'
        cls.profile.write_text(json.dumps(prof))
        cls.run_dir = cls.tmp / 'runs' / 'agent-test'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        shutil.rmtree(cls.tmp)

    def stage(self, *args):
        r = subprocess.run([PY, '-B', *map(str, args)], capture_output=True, text=True, cwd=REPO)
        if r.returncode:
            self.fail(f'{args} failed:\n{r.stdout}\n{r.stderr}')
        return r

    def test_agent_end_to_end(self):
        self.stage(REPO / 'stages/package.py', '--config', self.cfg_path, '--server', self.profile, '--run-dir', self.run_dir)
        bundle = self.run_dir / 'bundle'
        jobs = [json.loads(l) for l in (bundle / 'jobs.jsonl').read_text().splitlines()]
        self.assertEqual(len(jobs), 6)
        task_text = (bundle / jobs[0]['agent_prompt_path']).read_text()
        self.assertNotIn('def enqueue', task_text)                 # code is not in the message
        self.assertIn('source.py in your working directory', task_text)
        self.assertEqual({j['agent_prompt_path'] for j in jobs}, {jobs[0]['agent_prompt_path']})   # same for v0 and v1
        ws = {j['variant']: (bundle / j['workspace_path']).read_text() for j in jobs}
        self.assertNotEqual(ws['v0'], ws['v1'])

        self.stage(REPO / 'stages/agent.py', '--run-dir', self.run_dir, '--endpoint', self.url, '--model', 'fake-model')
        resp = {(r['variant'], r['repetition']): r for r in
                (json.loads(p.read_text()) for p in (self.run_dir / 'responses').glob('*.json'))}
        self.assertEqual(len(resp), 6)
        for v in ('v0', 'v1'):
            r0, r1, r2 = resp[(v, 0)], resp[(v, 1)], resp[(v, 2)]
            self.assertEqual(r0['finish_reason'], 'submitted')
            self.assertEqual(r0['agent']['format_errors'], 1)
            self.assertEqual(r0['agent']['steps'], 5)
            self.assertEqual(r0['agent']['source_changes'], 1)
            self.assertEqual(r0['text'].strip(), REFERENCE.strip())
            self.assertEqual(r1['finish_reason'], 'submitted')
            self.assertEqual(r1['text'], ws[v])                         # untouched variant program
            self.assertEqual(r2['finish_reason'], 'step_limit')
            self.assertEqual(r2['agent']['steps'], 6)
            self.assertGreater(r0['usage']['prompt_tokens'], r0['usage']['completion_tokens'])
        # seeds: step k of round r = 17 + r + 1000 k, identical for v0 and v1
        traj = {(t['variant'], t['repetition']): t for t in
                (json.loads(p.read_text()) for p in (self.run_dir / 'trajectories').glob('*.json'))}
        for rep in range(3):
            s0 = [s['seed'] for s in traj[('v0', rep)]['steps']]
            self.assertEqual(s0, [17 + rep + 1000 * k for k in range(len(s0))])
            self.assertEqual(s0, [s['seed'] for s in traj[('v1', rep)]['steps']])
        out = traj[('v0', 0)]['steps'][3]['output']
        self.assertIn('ok', out)
        # resume: nothing is re-run
        n = len(Fake.bodies)
        self.stage(REPO / 'stages/agent.py', '--run-dir', self.run_dir, '--endpoint', self.url, '--model', 'fake-model')
        self.assertEqual(len(Fake.bodies), n)

        self.stage(REPO / 'stages/grade.py', '--run-dir', self.run_dir)
        grades = {(g['variant'], g['repetition']): g for g in
                  (json.loads(p.read_text()) for p in (self.run_dir / 'grades').glob('*.json'))}
        for v in ('v0', 'v1'):
            self.assertTrue(grades[(v, 0)]['passed'], grades[(v, 0)])
            self.assertFalse(grades[(v, 1)]['passed'])
            self.assertFalse(grades[(v, 2)]['passed'])
        self.stage(REPO / 'stages/analyze.py', '--run-dir', self.run_dir)
        report = (self.run_dir / 'report/REPORT.md').read_text()
        self.assertIn('## Agent attempts', report)
        self.assertTrue(re.search(r'\| input_tokens \|', report))
        rj = json.loads((self.run_dir / 'report/report.json').read_text())
        self.assertNotIn('input_tokens', {p['outcome'] for p in rj['primary_tests'] if p['p_holm'] is not None})


if __name__ == '__main__':
    unittest.main()

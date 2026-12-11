"""Stage 3 (agent mode) - agent: bundle/jobs.jsonl + an OpenAI-compatible endpoint -> <run>/responses/ + trajectories/

usage: python3 stages/agent.py --run-dir runs/<id> [--endpoint URL --model NAME]

Used instead of the generate stage when the experiment config has an "agent" block (proposal section 4: the model
works on the task step by step instead of answering in one shot). The loop follows mini-SWE-agent's design and is
written with the standard library only:

  1. A fresh private workspace holds one file, source.py = the program of this variant (v0 or v1).
  2. The model gets the config's agent system message and the task (the task prompt with the code block replaced by a
     pointer to source.py, so the v0 and v1 messages are identical; only the file differs).
  3. Each reply must contain exactly one ```bash block. The command runs in the workspace, inside the same bubblewrap
     sandbox as grading (no network, read-only system, uid 65534, time limits; "none" only for tests), and the model
     sees its exit code and (truncated) output. A reply without exactly one command gets a format reminder.
  4. The attempt ends when the model submits (`echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`), or at the step budget,
     the output-token budget, or the context length. The final content of source.py is the answer, graded by the
     normal grade stage with the hidden grading material (never visible in the workspace).

Seeds: call k of round r uses seed (seed_r + 1000*k), so v0 and v1 of a task get the same seed sequence in a round.
Every model call, command, output and the final file are saved in trajectories/<attempt_id>.json. Re-running resumes:
finished attempts are kept; an interrupted attempt is restarted from the beginning with the same seeds ("resubmitted").
"""
import argparse, hashlib, json, os, re, resource, shutil, subprocess, sys, tempfile, threading, time, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import post, token_split  # noqa: E402
from stagelib import read_json, read_jsonl, require_keys, set_status, utc, write_json  # noqa: E402

SUBMIT = 'COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'
BASH_BLOCK = re.compile(r'```(?:bash|sh)[ \t]*\n(.*?)\n?```', re.S)
JOB_KEYS = ['attempt_id', 'order', 'agent_prompt_path', 'workspace_path', 'sampling', 'max_tokens', 'task_id', 'variant',
            'repetition']
AGENT_KEYS = ['system_message', 'max_steps', 'max_output_tokens_total', 'command_timeout_seconds', 'max_observation_chars',
              'step_budget_in_prompt']
FORMAT_ERROR = ('Your reply must contain exactly one shell command in one ```bash code block. '
                f'To finish, reply with a ```bash block containing only: echo {SUBMIT}')


def sandbox_argv(sandbox, workdir, command):
    if sandbox == 'none':  # tests with trusted, scripted commands only
        return ['bash', '-c', command]
    return ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--uid', '65534', '--gid', '65534',
            '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'HOME', '/work', '--setenv', 'LANG', 'C.UTF-8',
            '--setenv', 'PYTHONDONTWRITEBYTECODE', '1', '--setenv', 'PYTHONHASHSEED', '0',
            '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc',
            '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
            '--proc', '/proc', '--dev', '/dev', '--size', str(256 * 1024 ** 2), '--tmpfs', '/tmp',
            '--bind', str(workdir), '/work', '--chdir', '/work', '--cap-drop', 'ALL', 'bash', '-c', command]


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))


def run_command(sandbox, workdir, command, timeout, max_chars):
    t0 = time.monotonic()
    try:
        r = subprocess.run(sandbox_argv(sandbox, workdir, command), cwd=workdir, capture_output=True, timeout=timeout,
                           preexec_fn=limits, stdin=subprocess.DEVNULL)
        rc, out = r.returncode, (r.stdout + r.stderr).decode(errors='replace')
    except subprocess.TimeoutExpired as e:
        rc, out = 'timeout', ((e.stdout or b'') + (e.stderr or b'')).decode(errors='replace') + \
            f'\n[command stopped after {timeout} s]'
    truncated = len(out) > max_chars
    if truncated:
        half = max_chars // 2
        out = out[:half] + f'\n[... {len(out) - max_chars} characters omitted ...]\n' + out[-half:]
    return rc, out, truncated, round(time.monotonic() - t0, 3)


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def classify(command):
    c = command
    return dict(runs_python=bool(re.search(r'\bpython3?\b|\bpytest\b', c)),
                reads_source=bool(re.search(r'\b(cat|head|tail|sed\s+-n|nl|less|grep|awk)\b[^|;&]*source\.py', c)),
                writes_files=bool(re.search(r'sed\s+-i|>\s*\S|\btee\b|open\([^)]*[\'"]w', c)))


def run_attempt(run_dir, cfg, j, endpoint, model, lock, progress):
    a = cfg['agent']
    sandbox = cfg['server']['grading']['sandbox']
    resp_path = run_dir / 'responses' / f'{j["attempt_id"]}.json'
    call_path = run_dir / 'calls' / f'{j["attempt_id"]}.json'
    resubmitted = call_path.exists()
    write_json(call_path, dict(attempt_id=j['attempt_id'], submitted=utc(), resubmitted=resubmitted))
    task = (run_dir / 'bundle' / j['agent_prompt_path']).read_text()
    work = Path(tempfile.mkdtemp(prefix='maint-agent-'))
    os.chmod(work, 0o700)
    src = work / 'source.py'
    shutil.copyfile(run_dir / 'bundle' / j['workspace_path'], src)
    os.chmod(src, 0o666)
    start_hash = file_hash(src)
    budget = f'\n\nYou can run at most {a["max_steps"]} commands.' if a['step_budget_in_prompt'] else ''
    messages = [{'role': 'system', 'content': a['system_message']},
                {'role': 'user', 'content': f'Task:\n{task.rstrip()}{budget}'}]
    steps, log = [], []
    totals = dict(prompt_tokens=0, completion_tokens=0, reasoning_tokens=0, model_seconds=0.0)
    counts = dict(format_errors=0, commands=0, python_runs=0, source_reads=0, source_changes=0, timeouts=0)
    finish, error, max_prompt = None, None, 0
    t_start = time.monotonic()
    extra = cfg.get('model', {}).get('request', {})
    try:
        for k in range(a['max_steps']):
            sampling = dict(j['sampling'], seed=j['sampling']['seed'] + 1000 * k)
            body = dict(model=model, messages=messages, max_tokens=j['max_tokens'], n=1, stream=False, **extra, **sampling)
            t0 = time.perf_counter()
            try:
                r = post(endpoint + '/v1/chat/completions', body, cfg.get('request_timeout_seconds', 600))
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors='replace')[:2000]
                if e.code == 400 and re.search(r'context|maximum.*length|too long', detail, re.I):
                    finish = 'context_limit'
                    break
                raise RuntimeError(f'HTTP {e.code}: {detail}')
            secs = time.perf_counter() - t0
            choice = (r.get('choices') or [{}])[0]
            msg = choice.get('message') or {}
            content, reasoning = msg.get('content') or '', msg.get('reasoning_content') or msg.get('reasoning') or ''
            usage = r.get('usage') or {}
            split = token_split(endpoint, model, usage.get('completion_tokens'), reasoning)
            totals['prompt_tokens'] += usage.get('prompt_tokens') or 0
            totals['completion_tokens'] += usage.get('completion_tokens') or 0
            totals['reasoning_tokens'] += split.get('reasoning_tokens') or 0
            totals['model_seconds'] += secs
            max_prompt = max(max_prompt, usage.get('prompt_tokens') or 0)
            step = dict(step=k, seed=sampling['seed'], content=content, reasoning=reasoning,
                        finish_reason=choice.get('finish_reason'), usage=usage, token_split=split,
                        model_seconds=round(secs, 4))
            messages.append({'role': 'assistant', 'content': content})
            blocks = BASH_BLOCK.findall(content)
            if len(blocks) != 1:
                counts['format_errors'] += 1
                step['format_error'] = True
                messages.append({'role': 'user', 'content': FORMAT_ERROR})
            else:
                command = blocks[0].strip()
                step['command'] = command
                if command.splitlines() and command.splitlines()[0].strip() == f'echo {SUBMIT}':
                    finish = 'submitted'
                    steps.append(step)
                    break
                before = file_hash(src)
                rc, out, truncated, csecs = run_command(sandbox, work, command, a['command_timeout_seconds'],
                                                        a['max_observation_chars'])
                changed = file_hash(src) != before
                kinds = classify(command)
                counts['commands'] += 1
                counts['python_runs'] += kinds['runs_python']
                counts['source_reads'] += kinds['reads_source']
                counts['source_changes'] += changed
                counts['timeouts'] += rc == 'timeout'
                step.update(returncode=rc, output=out, output_truncated=truncated, command_seconds=csecs,
                            source_changed=changed, **kinds)
                messages.append({'role': 'user', 'content': f'<returncode>{rc}</returncode>\n<output>\n{out}\n</output>'})
            steps.append(step)
            if totals['completion_tokens'] >= a['max_output_tokens_total']:
                finish = 'token_limit'
                break
        else:
            finish = 'step_limit'
    except Exception as e:
        error = f'{type(e).__name__}: {e}'
    final = src.read_text(errors='replace') if src.exists() else ''
    wall = round(time.monotonic() - t_start, 3)
    shutil.rmtree(work, ignore_errors=True)
    write_json(run_dir / 'trajectories' / f'{j["attempt_id"]}.json',
               dict(attempt_id=j['attempt_id'], task_id=j['task_id'], variant=j['variant'], repetition=j['repetition'],
                    messages=messages, steps=steps, finish=finish, error=error, final_source=final))
    if error:
        write_json(run_dir / 'errors' / f'{j["attempt_id"]}.json', dict(attempt_id=j['attempt_id'], time=utc(),
                                                                         error=error))
        ok = False
    else:
        answer_tokens = totals['completion_tokens'] - totals['reasoning_tokens']
        write_json(resp_path, dict(
            attempt_id=j['attempt_id'], task_id=j['task_id'], variant=j['variant'], repetition=j['repetition'],
            text=final, reasoning='', finish_reason=finish,
            usage=dict(prompt_tokens=totals['prompt_tokens'], completion_tokens=totals['completion_tokens'],
                       total_tokens=totals['prompt_tokens'] + totals['completion_tokens']),
            token_split=dict(reasoning_tokens=totals['reasoning_tokens'], answer_tokens=answer_tokens,
                             method='sum over agent steps'),
            prompt_tokens_preflight=None, request_seconds=round(totals['model_seconds'], 4), completed=utc(),
            mode=cfg['mode'], concurrency=cfg['concurrency'], resubmitted=resubmitted, sampling=j['sampling'], model=model,
            agent=dict(steps=len(steps), finish=finish, max_prompt_tokens=max_prompt, wall_seconds=wall,
                       source_changed_from_start=file_hash_text(final) != start_hash, **counts)))
        (run_dir / 'errors' / f'{j["attempt_id"]}.json').unlink(missing_ok=True)
        ok = True
    with lock:
        progress[0 if ok else 1] += 1
        done = progress[0] + progress[1]
        if done % 10 == 0 or done == progress[2]:
            print(f'  {done}/{progress[2]} agent attempts finished ({progress[1]} errors)', flush=True)
    return ok


def file_hash_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--endpoint')
    ap.add_argument('--model')
    a = ap.parse_args()
    run_dir = a.run_dir
    cfg = read_json(run_dir / 'bundle/config.json')
    require_keys(cfg.get('agent') or {}, AGENT_KEYS, 'config "agent"')
    jobs = sorted(read_jsonl(run_dir / 'bundle/jobs.jsonl'), key=lambda j: j['order'])
    for j in jobs:
        require_keys(j, JOB_KEYS, 'bundle/jobs.jsonl')
    sandbox = cfg['server']['grading']['sandbox']
    if sandbox == 'bwrap' and not shutil.which('bwrap'):
        raise SystemExit('the agent sandbox is "bwrap" but bwrap is not installed')
    server = read_json(run_dir / 'server.json') if (run_dir / 'server.json').exists() else {}
    endpoint = (a.endpoint or server.get('endpoint') or '').rstrip('/')
    model = a.model or server.get('served_model_name')
    if not endpoint or not model:
        raise SystemExit('no endpoint: run the serve stage first, or pass --endpoint and --model')
    for d in ('responses', 'calls', 'errors', 'trajectories'):
        (run_dir / d).mkdir(exist_ok=True)
    todo = [j for j in jobs if not (run_dir / 'responses' / f'{j["attempt_id"]}.json').exists()]
    print(f'agent: {len(jobs) - len(todo)} of {len(jobs)} attempts already saved; {len(todo)} to run '
          f'(concurrency {cfg["concurrency"]}, at most {cfg["agent"]["max_steps"]} steps, sandbox {sandbox})')
    if not todo:
        set_status(run_dir, 'generate', 'complete', answers=len(jobs))
        return
    set_status(run_dir, 'generate', 'running', total=len(jobs), remaining=len(todo), agent=True)
    lock, progress = threading.Lock(), [0, 0, len(todo)]
    t0 = time.monotonic()
    with ThreadPoolExecutor(cfg['concurrency']) as ex:
        results = list(ex.map(lambda j: run_attempt(run_dir, cfg, j, endpoint, model, lock, progress), todo))
    failed = results.count(False)
    wall = round(time.monotonic() - t0, 1)
    if failed:
        set_status(run_dir, 'generate', 'needs_attention', failed=failed, wall_seconds=wall, agent=True,
                   reason='some agent attempts failed; see errors/ and re-run to retry them')
        raise SystemExit(f'{failed} agent attempts failed (see {run_dir / "errors"}); re-run to retry only those')
    set_status(run_dir, 'generate', 'complete', answers=len(jobs), wall_seconds=wall, agent=True)
    print(f'agent: complete ({len(todo)} attempts in {wall} s)')


if __name__ == '__main__':
    main()

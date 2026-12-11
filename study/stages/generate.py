"""Stage 3 - generate: bundle/jobs.jsonl + an OpenAI-compatible endpoint  ->  <run>/responses/<attempt_id>.json

usage: python3 stages/generate.py --run-dir runs/<id> [--endpoint URL --model NAME --max-model-len N]

Endpoint, model name and context length default to <run>/server.json (written by the serve stage), so
any OpenAI-compatible server can be used instead of the serve stage.

Each answer is its own request (n=1) with its own seed, so every sample is an independent, seeded draw.
Throughput mode sends up to `concurrency` requests at once; timing mode sends one at a time.

Before any model call, every prompt is counted with the server's tokenizer (POST /tokenize). If
prompt + max_tokens exceeds the context length, the stage stops before generating anything:
nothing is silently truncated or dropped.

Re-running resumes. Saved answers are never re-requested. A request that was sent but never answered
(interrupted run) is sent again with the same seed and marked "resubmitted". A request that fails with
an error is recorded in errors/ and the stage ends as "needs_attention"; re-running retries only those.

Reasoning vs answer tokens. A reasoning model served with a vLLM reasoning parser (e.g. --reasoning-parser
qwen3) returns its thinking separately from the answer (message.reasoning_content). It is saved as "reasoning",
and its length is counted with the server's own tokenizer (POST /tokenize, no special tokens):
  token_split.reasoning_tokens = tokens in the thinking section (0 when the model returns none)
  token_split.answer_tokens    = completion_tokens - reasoning_tokens (the answer plus the few tokens that
                                 delimit the thinking section)
"""
import argparse, json, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stagelib import read_json, read_jsonl, require_keys, set_status, utc, write_json  # noqa: E402

JOB_KEYS = ['attempt_id', 'order', 'prompt_path', 'sampling', 'max_tokens', 'task_id', 'variant', 'repetition']


def post(url, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def messages_for(cfg, prompt):
    return [{'role': 'system', 'content': cfg['system_message']}, {'role': 'user', 'content': prompt}]


def preflight(run_dir, cfg, jobs, endpoint, model, max_len):
    """Count prompt tokens with the server's own tokenizer and chat template."""
    counts, unsupported = {}, False
    for j in jobs:
        if j['prompt_path'] in counts or unsupported:
            continue
        prompt = (run_dir / 'bundle' / j['prompt_path']).read_text()
        try:
            extra = {k: v for k, v in cfg.get('model', {}).get('request', {}).items() if k in ('chat_template_kwargs', 'reasoning_effort')}
            r = post(endpoint + '/tokenize', dict(model=model, messages=messages_for(cfg, prompt), add_generation_prompt=True, **extra), 120)
            counts[j['prompt_path']] = r['count']
            max_len = max_len or r.get('max_model_len')
        except urllib.error.HTTPError as e:
            if e.code in (404, 405):
                unsupported = True
            else:
                raise
    if unsupported:
        write_json(run_dir / 'preflight.json', dict(checked=False, reason='endpoint has no /tokenize'))
        print('warning: endpoint has no /tokenize; prompt lengths were not checked')
        return {}
    too_long = sorted({(p, n) for p, n in counts.items() for j in jobs
                       if j['prompt_path'] == p and n + j['max_tokens'] > max_len})
    write_json(run_dir / 'preflight.json', dict(checked=True, max_model_len=max_len, prompt_tokens=counts,
                                                too_long=[dict(prompt=p, prompt_tokens=n) for p, n in too_long]))
    if too_long:
        for p, n in too_long[:20]:
            print(f'  too long: {p}: {n} prompt tokens + max_tokens > {max_len}')
        set_status(run_dir, 'generate', 'needs_attention', reason='prompts exceed context length', count=len(too_long))
        raise SystemExit(f'{len(too_long)} prompts do not fit max_model_len={max_len}. Nothing was generated. '
                         'Raise serve.max_model_len in the model file (models/<name>.json), lower max_output_tokens, or remove these tasks.')
    print(f'preflight: {len(counts)} prompts, longest {max(counts.values())} tokens, all fit in {max_len}')
    return counts


def token_split(endpoint, model, completion_tokens, reasoning):
    """Split completion tokens into thinking and answer (see the module docstring)."""
    if not reasoning:
        return dict(reasoning_tokens=0, answer_tokens=completion_tokens, method='no reasoning section')
    try:
        n = post(endpoint + '/tokenize', dict(model=model, prompt=reasoning, add_special_tokens=False), 120)['count']
    except (urllib.error.URLError, KeyError, ValueError):
        return dict(reasoning_tokens=None, answer_tokens=None, method='tokenize unavailable')
    return dict(reasoning_tokens=n, answer_tokens=None if completion_tokens is None else completion_tokens - n,
                method='server tokenizer on reasoning text')


def run_job(run_dir, cfg, j, endpoint, model, counts, lock, progress):
    resp_path = run_dir / 'responses' / f'{j["attempt_id"]}.json'
    call_path = run_dir / 'calls' / f'{j["attempt_id"]}.json'
    resubmitted = call_path.exists()
    prompt = (run_dir / 'bundle' / j['prompt_path']).read_text()
    body = dict(model=model, messages=messages_for(cfg, prompt), max_tokens=j['max_tokens'], n=1, stream=False,
                **cfg.get('model', {}).get('request', {}), **j['sampling'])
    write_json(call_path, dict(attempt_id=j['attempt_id'], submitted=utc(), resubmitted=resubmitted))
    t0 = time.perf_counter()
    try:
        r = post(endpoint + '/v1/chat/completions', body, cfg.get('request_timeout_seconds', 600))
    except Exception as e:
        detail = e.read().decode(errors='replace')[:2000] if isinstance(e, urllib.error.HTTPError) else ''
        write_json(run_dir / 'errors' / f'{j["attempt_id"]}.json', dict(attempt_id=j['attempt_id'], time=utc(),
                                                                         error=type(e).__name__, message=str(e), detail=detail))
        ok = False
    else:
        elapsed = time.perf_counter() - t0
        choice = (r.get('choices') or [{}])[0]
        msg = choice.get('message') or {}
        reasoning = msg.get('reasoning_content') or msg.get('reasoning') or ''
        usage = r.get('usage') or {}
        write_json(resp_path, dict(
            attempt_id=j['attempt_id'], task_id=j['task_id'], variant=j['variant'], repetition=j['repetition'],
            text=msg.get('content') or '', reasoning=reasoning, finish_reason=choice.get('finish_reason'),
            usage=usage, token_split=token_split(endpoint, model, usage.get('completion_tokens'), reasoning),
            prompt_tokens_preflight=counts.get(j['prompt_path']),
            request_seconds=round(elapsed, 4), completed=utc(), mode=cfg['mode'], concurrency=cfg['concurrency'],
            resubmitted=resubmitted, sampling=j['sampling'], model=model, provider_response=r))
        (run_dir / 'errors' / f'{j["attempt_id"]}.json').unlink(missing_ok=True)
        ok = True
    with lock:
        progress[0 if ok else 1] += 1
        done = progress[0] + progress[1]
        if done % 25 == 0 or done == progress[2]:
            print(f'  {done}/{progress[2]} requests finished ({progress[1]} errors)', flush=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--endpoint')
    ap.add_argument('--model')
    ap.add_argument('--max-model-len', type=int)
    a = ap.parse_args()
    run_dir = a.run_dir
    cfg = read_json(run_dir / 'bundle/config.json')
    jobs = sorted(read_jsonl(run_dir / 'bundle/jobs.jsonl'), key=lambda j: j['order'])
    for j in jobs:
        require_keys(j, JOB_KEYS, 'bundle/jobs.jsonl')
    server = read_json(run_dir / 'server.json') if (run_dir / 'server.json').exists() else {}
    endpoint = (a.endpoint or server.get('endpoint') or '').rstrip('/')
    model = a.model or server.get('served_model_name')
    if not endpoint or not model:
        raise SystemExit('no endpoint: run the serve stage first, or pass --endpoint and --model')
    for d in ('responses', 'calls', 'errors'):
        (run_dir / d).mkdir(exist_ok=True)
    todo = [j for j in jobs if not (run_dir / 'responses' / f'{j["attempt_id"]}.json').exists()]
    print(f'generate: {len(jobs) - len(todo)} of {len(jobs)} answers already saved; {len(todo)} to request '
          f'({cfg["mode"]} mode, concurrency {cfg["concurrency"]})')
    if not todo:
        set_status(run_dir, 'generate', 'complete', answers=len(jobs))
        return
    counts = preflight(run_dir, cfg, jobs, endpoint, model, a.max_model_len or server.get('max_model_len'))
    set_status(run_dir, 'generate', 'running', total=len(jobs), remaining=len(todo))
    lock, progress = threading.Lock(), [0, 0, len(todo)]
    t0 = time.monotonic()
    with ThreadPoolExecutor(cfg['concurrency']) as ex:
        results = list(ex.map(lambda j: run_job(run_dir, cfg, j, endpoint, model, counts, lock, progress), todo))
    failed = results.count(False)
    wall = round(time.monotonic() - t0, 1)
    if failed:
        set_status(run_dir, 'generate', 'needs_attention', failed=failed, wall_seconds=wall,
                   reason='some requests failed; see errors/ and re-run to retry them')
        raise SystemExit(f'{failed} requests failed (see {run_dir / "errors"}); re-run to retry only those')
    set_status(run_dir, 'generate', 'complete', answers=len(jobs), wall_seconds=wall)
    print(f'generate: complete ({len(todo)} requests in {wall} s)')


if __name__ == '__main__':
    main()

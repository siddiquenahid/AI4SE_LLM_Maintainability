"""Ask the model for one variant per task and property (runs on the controller; needs the `anthropic` package).

  VENV/bin/python generate.py --inputs INPUTS --tasks-root swebench_featbench/tasks --out GEN [--only ID,ID] [--jobs 4] [--dry-run]
  ... --batch submit --max-cost DOLLARS, later ... --batch collect   (Message Batches API: half price, within 24 h)

INPUTS comes from prepare.py. For each task and property, one request (one sample; the model takes no temperature or
seed, so a request is not exactly repeatable: everything sent and received is saved). The API key is read from the
environment (ANTHROPIC_API_KEY) or from --key-file; it is never written anywhere. --dry-run writes the prompts and an
estimate of the tokens and the cost without calling the API. Re-running skips requests whose answer is already saved.

Writes GEN/<instance_id>/<property>/:
  prompt.txt   the user message (the system prompt is prompts.SYSTEM, the same for every request)
  request.json model, settings, prompt version, hashes of both messages
  answer.txt   the model's text answer
  usage.json   tokens, stop reason, seconds
  edits.json   the parsed answer and what applying it to the original gives (before confirmation)
  variant.patch  original -> the model's variant (before confirmation; llm_checks.py confirms and checks it)
and GEN/generation.json (one line per request).
"""
import argparse, concurrent.futures, difflib, hashlib, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prompts as P  # noqa: E402
import splice  # noqa: E402

MODEL = 'claude-haiku-5-5'
EFFORT = 'high'
MAX_TOKENS = 64000
PROPERTIES = ['naming', 'control_flow', 'decomposition', 'duplication']
PRICE = (0.10, 0.50)        # $ per million input / output tokens, prompt <= 100K tokens (shared/models.md, 2026-11-24)
PRICE_LONG = (0.50, 2.50)   # the same above 100K prompt tokens (shared/models.md, checked 2026-11-25)
EST_INPUT = 1.06   # real / estimated tokens, from the 316 requests of batch 1 (2026-11-25); thinking counts as output
EST_OUTPUT = {'naming': 3.98, 'control_flow': 5.62, 'decomposition': 1.07, 'duplication': 1.53}


def allowed_functions(inp):
    """{file: [(qualname, line)]} for the called functions, in file order; files without one are left out."""
    out = {}
    for f, src in inp['files'].items():
        if src is None:
            continue
        us = splice.units(src)
        called = {c.split('::', 1)[1] for c in inp['called'] if c.split('::', 1)[0] == f}
        fns = sorted(((q, us[q][0]) for q in us if q in called), key=lambda x: x[1])
        if fns:
            out[f] = fns
    return out


def keep_names(inp, problem):
    names = set()
    for src in inp['files'].values():
        if src is not None:
            names |= splice.names_in(splice.ast.parse(src))
    return sorted(n for n in names if P.names_code(n, problem))


def unified(files, a, b):
    out = []
    for f in files:
        x, y = a.get(f), b.get(f)
        if x != y:
            out += difflib.unified_diff((x or '').splitlines(True), (y or '').splitlines(True), f'a/{f}', f'b/{f}')
    return ''.join(out)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def prepare(inp, problem, prop, out, write=True):
    """Write prompt.txt and request.json (not when collecting: write=False); returns (record, None) for a skipped request, else (None, job)."""
    iid = inp['instance_id']
    d = out / iid / prop
    d.mkdir(parents=True, exist_ok=True)
    allowed = allowed_functions(inp)
    if not allowed:
        reason = ('the original\'s recorded test runs had a problem: ' + '; '.join(inp['trace_problems'])) if inp['trace_problems'] \
            else 'the tests call no function of the touched files'
        rec = dict(instance_id=iid, property=prop, status='skipped', reason=reason)
        (d / 'usage.json').write_text(json.dumps(rec, indent=1) + '\n')
        return rec, None
    files = {f: inp['files'][f] for f in allowed}
    user = P.user_message(prop, files, allowed, keep_names(inp, problem), inp['python'])
    done = (d / 'usage.json').exists() and json.loads((d / 'usage.json').read_text()).get('status') == 'answered'
    if write and not done:    # an answered request keeps the record of the request that produced its answer
        (d / 'prompt.txt').write_text(user)
        request = dict(model=MODEL, effort=EFFORT, max_tokens=MAX_TOKENS, prompt_version=P.PROMPT_VERSION,
                       system_sha256=sha(P.SYSTEM), user_sha256=sha(user))
        (d / 'request.json').write_text(json.dumps(request, indent=1) + '\n')
    est = dict(est_input_tokens=round((len(P.SYSTEM) + len(user)) / 3.0),   # rough: about 3 characters per token
               est_output_tokens=round(sum(len(inp['files'][f]) for f in files) / 3.0 * 0.5))
    return None, dict(inp=inp, prop=prop, d=d, allowed=allowed, user=user, est=est)


def answered(job):
    """The saved usage record when this request already has a complete answer (re-runs never pay twice)."""
    d = job['d']
    if (d / 'answer.txt').exists() and (d / 'usage.json').exists():
        usage = json.loads((d / 'usage.json').read_text())
        if usage.get('status') == 'answered':
            return usage
    return None


def cost(input_tokens, output_tokens, batch):
    """$ for one request: PRICE up to 100K prompt tokens, PRICE_LONG above; the Batch API bills half."""
    pin, pout = PRICE if input_tokens <= 100_000 else PRICE_LONG
    return (input_tokens * pin + output_tokens * pout) / 1e6 * (0.5 if batch else 1)


def finish(job, msg, seconds, tier):
    """Save a model answer (a Message) and what applying it to the original gives; returns the usage record."""
    inp, prop, d, allowed = job['inp'], job['prop'], job['d'], job['allowed']
    text = ''.join(b.text for b in msg.content if b.type == 'text')
    (d / 'answer.txt').write_text(text)
    earlier = json.loads((d / 'usage.json').read_text()) if (d / 'usage.json').exists() else {}
    attempts = earlier.pop('previous_attempts', [])
    if earlier.get('output_tokens') is not None:      # an earlier, incomplete answer: billed, so kept in the record
        attempts.append({k: earlier.get(k) for k in ('stop_reason', 'input_tokens', 'output_tokens', 'tier', 'cost_usd',
                                                     'status', 'max_tokens')})
    usage = dict(instance_id=inp['instance_id'], property=prop, model=msg.model, stop_reason=msg.stop_reason,
                 input_tokens=msg.usage.input_tokens, output_tokens=msg.usage.output_tokens, seconds=seconds, tier=tier,
                 cost_usd=round(cost(msg.usage.input_tokens, msg.usage.output_tokens, tier == 'batch'), 6),
                 status='answered' if msg.stop_reason == 'end_turn' else f'incomplete ({msg.stop_reason})',
                 max_tokens=json.loads((d / 'request.json').read_text()).get('max_tokens'),
                 **({'previous_attempts': attempts} if attempts else {}))
    (d / 'usage.json').write_text(json.dumps(usage, indent=1) + '\n')
    ans = splice.parse_answer(text)
    allowed_ids = {f'{f}::{q}' for f, fns in allowed.items() for q, _ in fns}
    contents, applied, ignored, removed = splice.build(inp['files'], ans['edits'], ans['removed'], allowed_ids)
    (d / 'edits.json').write_text(json.dumps(dict(
        answer=ans, applied=[f'{e["file"]}::{e["name"]}' for e in applied], removed=removed,
        ignored=[dict(what=splice._label(x), reason=r) for x, r in ignored],
        changed=splice.D.changed_functions(list(inp['files']), inp['files'], contents)), indent=1) + '\n')
    (d / 'variant.patch').write_text(unified(list(inp['files']), inp['files'], contents))
    usage.update(edits=len(ans['edits']), applied=len(applied), ignored=len(ignored))
    (d / 'usage.json').write_text(json.dumps(usage, indent=1) + '\n')   # again, with the counts
    return usage


def one(client, inp, problem, prop, out, dry):
    rec, job = prepare(inp, problem, prop, out)
    if rec:
        return rec
    if dry:
        return dict(instance_id=inp['instance_id'], property=prop, status='dry-run', **job['est'])
    done = answered(job)
    if done:
        return done
    t0 = time.monotonic()
    with client.messages.stream(model=MODEL, max_tokens=MAX_TOKENS, system=P.SYSTEM,
                                output_config={'effort': EFFORT},
                                messages=[{'role': 'user', 'content': job['user']}]) as stream:
        msg = stream.get_final_message()
    return finish(job, msg, round(time.monotonic() - t0, 1), 'standard')


def custom_id(iid, prop):
    return f'{iid}__{prop}'      # ^[a-zA-Z0-9_-]{1,64}$: instance IDs and property names only use these


def batch_submit(client, jobs, out, max_cost):
    """One Message Batches request per job without an answer; refuses when the estimate is above max_cost."""
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    todo = [j for j in jobs if not answered(j)]
    est = sum(cost(j['est']['est_input_tokens'] * EST_INPUT, j['est']['est_output_tokens'] * EST_OUTPUT[j['prop']], True)
              for j in todo)
    print(f'{len(todo)} requests without an answer ({len(jobs) - len(todo)} already answered); estimated batch cost '
          f'${est:.4f} (limit ${max_cost:.4f})')
    if not todo:
        return
    if est > max_cost:
        sys.exit(f'estimated ${est:.4f} is above --max-cost ${max_cost:.4f}: nothing was sent')
    ids = [custom_id(j['inp']['instance_id'], j['prop']) for j in todo]
    if len(set(ids)) != len(ids) or any(len(i) > 64 for i in ids):
        sys.exit('custom IDs are not unique or too long: nothing was sent')
    batch = client.messages.batches.create(requests=[
        Request(custom_id=i, params=MessageCreateParamsNonStreaming(
            model=MODEL, max_tokens=MAX_TOKENS, system=P.SYSTEM, output_config={'effort': EFFORT},
            messages=[{'role': 'user', 'content': j['user']}]))
        for i, j in zip(ids, todo)])
    log = out / 'batches.json'
    rows = json.loads(log.read_text()) if log.exists() else []
    rows.append(dict(id=batch.id, created=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), requests=len(ids),
                     estimated_cost_usd=round(est, 4), prompt_version=P.PROMPT_VERSION, max_tokens=MAX_TOKENS,
                     custom_ids=ids))
    log.write_text(json.dumps(rows, indent=1) + '\n')
    print(f'submitted batch {batch.id} ({len(ids)} requests); collect with --batch collect')


def batch_collect(client, jobs, out):
    """Save the answers of every submitted batch that has ended; returns the usage records (None while running)."""
    log = out / 'batches.json'
    if not log.exists():
        sys.exit(f'no {log}: submit first (--batch submit)')
    by_id = {custom_id(j['inp']['instance_id'], j['prop']): j for j in jobs}
    done_by = {i: row['id'] for row in json.loads(log.read_text()) for i in row['custom_ids']}   # the latest batch wins
    running = False
    for row in json.loads(log.read_text()):
        b = client.messages.batches.retrieve(row['id'])
        c = b.request_counts
        print(f'batch {row["id"]}: {b.processing_status}; processing {c.processing}, succeeded {c.succeeded}, '
              f'errored {c.errored}, canceled {c.canceled}, expired {c.expired}')
        if b.processing_status != 'ended':
            running = True
            continue
        for r in client.messages.batches.results(row['id']):
            j = by_id.get(r.custom_id)
            if j is None or answered(j) or done_by.get(r.custom_id, row['id']) != row['id']:
                continue    # a request sent again in a later batch is taken from that batch only
            if r.result.type == 'succeeded':
                finish(j, r.result.message, None, 'batch')
            else:   # errored / canceled / expired: recorded; the request is sent again by the next --batch submit
                err = getattr(getattr(r.result, 'error', None), 'type', '') if r.result.type == 'errored' else ''
                (j['d'] / 'usage.json').write_text(json.dumps(dict(
                    instance_id=j['inp']['instance_id'], property=j['prop'], tier='batch',
                    status=f'batch {r.result.type}' + (f' ({err})' if err else '')), indent=1) + '\n')
    if running:
        print('a batch is still running: run --batch collect again later')
    return None if running else [json.loads((j['d'] / 'usage.json').read_text()) for j in jobs]


def main():
    global MAX_TOKENS
    ap = argparse.ArgumentParser()
    ap.add_argument('--inputs', required=True, type=Path)
    ap.add_argument('--tasks-root', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--only')
    ap.add_argument('--properties', default=','.join(PROPERTIES))
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--key-file', type=Path)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--batch', choices=['submit', 'collect'],
                    help='Message Batches API (half price; answers within 24 h): submit, then collect')
    ap.add_argument('--max-cost', type=float, help='with --batch submit: refuse when the estimate is above this ($)')
    ap.add_argument('--max-tokens', type=int, help=f'output limit per request (default {MAX_TOKENS}; the model allows '
                                                   '128000); recorded in request.json')
    a = ap.parse_args()
    if a.max_tokens:
        MAX_TOKENS = a.max_tokens
    if a.batch == 'submit' and a.max_cost is None:
        sys.exit('--batch submit needs --max-cost (dollars)')
    client = None
    if not a.dry_run:
        import anthropic
        key = a.key_file.read_text().strip() if a.key_file else None
        if not key and not os.environ.get('ANTHROPIC_API_KEY'):
            sys.exit('no API key: set ANTHROPIC_API_KEY or pass --key-file')
        client = anthropic.Anthropic(api_key=key, max_retries=4) if key else anthropic.Anthropic(max_retries=4)
    index = json.loads((a.tasks_root / 'index.json').read_text())
    if a.only:
        index = [t for t in index if t['instance_id'] in a.only.split(',')]
    jobs = []
    for entry in index:
        iid = entry['instance_id']
        inp = json.loads((a.inputs / f'{iid}.json').read_text())
        folder = a.tasks_root / entry['folder'].split('tasks/', 1)[1]
        problem = (folder / 'problem_statement.md').read_text() if (folder / 'problem_statement.md').exists() else ''
        jobs += [(inp, problem, p) for p in a.properties.split(',')]
    a.out.mkdir(parents=True, exist_ok=True)

    if a.batch:
        prepared, skipped = [], []
        for inp, problem, prop in jobs:
            rec, job = prepare(inp, problem, prop, a.out, write=a.batch == 'submit')
            (skipped.append(rec) if rec else prepared.append(job))
        if a.batch == 'submit':
            return batch_submit(client, prepared, a.out, a.max_cost)
        results = batch_collect(client, prepared, a.out)
        if results is None:
            return
        results += skipped
    else:
        def run(job):
            inp, problem, prop = job
            try:
                r = one(client, inp, problem, prop, a.out, a.dry_run)
            except Exception as e:   # recorded, not fatal: the request is retried on the next run
                r = dict(instance_id=inp['instance_id'], property=prop, status=f'error: {type(e).__name__}: {e}'[:300])
            print(f'{r["instance_id"]:40} {prop:14} {r["status"][:40]:40} '
                  f'{r.get("input_tokens", r.get("est_input_tokens", ""))} {r.get("output_tokens", r.get("est_output_tokens", ""))}', flush=True)
            return r
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
            results = list(pool.map(run, jobs))
    (a.out / ('generation-dry-run.json' if a.dry_run else 'generation.json')).write_text(
        '[\n' + ',\n'.join(json.dumps(r) for r in results) + '\n]\n')
    tin = sum(r.get('input_tokens', r.get('est_input_tokens', 0)) for r in results)
    tout = sum(r.get('output_tokens', r.get('est_output_tokens', 0)) for r in results)
    n = sum(1 for r in results if r['status'] in ('answered', 'dry-run'))
    spent = sum(r.get('cost_usd', 0) + sum(x.get('cost_usd') or 0 for x in r.get('previous_attempts', []))
                for r in results)   # cut-off earlier attempts were billed too
    print(f'requests {n} of {len(results)}; input tokens {tin:,}; output tokens {tout:,}; '
          + (f'estimated cost ${tin / 1e6 * PRICE[0] + tout / 1e6 * PRICE[1]:.2f}' if a.dry_run else f'cost ${spent:.4f}'))


if __name__ == '__main__':
    main()

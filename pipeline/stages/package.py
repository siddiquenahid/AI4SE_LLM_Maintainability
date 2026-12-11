"""Stage 1 - package: experiment config + cohort + pairs/  ->  <run>/bundle/

usage: python3 stages/package.py --config configs/main-tier-a.json --server local/servers/<name>.json --run-dir runs/<run_id>
                                 [--model NAME] [--pairs pairs]
(--server may be left out only if the config names a "server_profile"; --model overrides the config's "model".)

Writes (see contracts/README.md):
  bundle/config.json    the experiment config, frozen, with
                        "model": the whole model file (models/<name>.json: snapshot, file hashes, vLLM launch settings,
                                 memory budget, request fields); "decoding": {"use_model_recommended": true, ...} and
                                 "max_output_tokens": "model" are replaced by the model's recommended values here;
                        "server": the PUBLIC part of the server profile (GPU type, port, sandbox: stagelib.PUBLIC_SERVER_KEYS)
  machine.json          the PRIVATE part (ssh, hostnames, paths), outside the bundle; git-ignored, never committed
  bundle/jobs.jsonl     one line per model request: task, variant, repetition, seed, sampling, prompt path
  bundle/pairs/<id>/    copies of the selected pair folders (prompts + private grading material)
  bundle/manifest.json  sha256 of every bundle file
A bundle is immutable: packaging into an existing bundle with different content is refused, so
results always belong to exactly one frozen experiment.
"""
import argparse, json, math, random, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stagelib import read_json, sha256_bytes, sha256_file, split_server, utc, write_json, write_jsonl  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'stages/setup'))
import models  # noqa: E402
# What v1 means relative to v0. Analysis compares v1 - v0 only within one direction group.
DIRECTION = {'authored_to_degrade': 'study-degradation',          # v1 = deliberately degraded by the study
             'supplied_unchanged': 'upstream-refactoring',        # v1 = developers' "after" version (direction not established)
             'supplied_refactoring': 'upstream-refactoring',
             'authored_to_improve': 'study-restructuring',        # manual-connect: restructured, no preference established
             # generated variants (construction/variants/): v1 = the original with ONE property degraded; one group each
             'generated_naming': 'generated-naming',
             'generated_control_flow': 'generated-control-flow',
             'generated_decomposition': 'generated-decomposition',
             'generated_duplication': 'generated-duplication',
             'repo_generated_naming': 'repo-naming',                # SWE-bench/FeatBench file variants (construction/repo_pairs)
             'repo_generated_control_flow': 'repo-control-flow',
             'repo_generated_decomposition': 'repo-decomposition',
             'repo_generated_duplication': 'repo-duplication',
             # swebench_featbench/swe_bench/rules.py: the old control_flow + 5 rewrites; its own group, never pooled
             'repo_generated_control_flow_extended': 'repo-control-flow-extended',
             # swebench_featbench/variants_llm/ (Claude Haiku 5.5): the same four properties made by a model; one group
             # each, never pooled with the rule-made groups above
             'llm_generated_naming': 'llm-naming',
             'llm_generated_control_flow': 'llm-control-flow',
             'llm_generated_decomposition': 'llm-decomposition',
             'llm_generated_duplication': 'llm-duplication',
             # swebench_featbench/swe_bench/rules.py combined: all four rules on one file; its own group, never pooled
             'repo_generated_combined': 'repo-combined',
             'llm_generated_combined': 'llm-combined',
             # make_combined_all_pairs.py: 2-4 of the four changes on one file (most that passed); own groups, never pooled
             'repo_generated_combined_all': 'repo-combined-all',
             'llm_generated_combined_all': 'llm-combined-all'}
AGENT_KEYS = {'system_message': str, 'max_steps': int, 'max_output_tokens_total': int, 'command_timeout_seconds': int,
              'max_observation_chars': int, 'step_budget_in_prompt': bool}
AGENT_TASK_TYPES = {'bug_repair', 'feature_edit'}   # answers are a complete source file
AGENT_POINTER = ('[The program is not shown here: it is the file source.py in your working directory. Edit that file. '
                 'Your answer is the final content of source.py; ignore any instruction above about how to return '
                 'the source.]')
DECODING_KEYS = {'temperature', 'top_p', 'top_k', 'min_p', 'seed', 'seed_policy',
                 'frequency_penalty', 'presence_penalty', 'repetition_penalty'}


def apply_model(c, spec):
    """Record the model in the config and fill in its recommended sampling / output budget where the config asks."""
    c['model'] = {'name': spec['name'], 'id': models.model_id(spec), **{k: v for k, v in spec.items() if k != 'name'}}
    rec = spec.get('recommended', {})
    d = c.get('decoding')
    if isinstance(d, dict) and d.get('use_model_recommended'):
        if 'decoding' not in rec:
            raise ValueError(f'model {spec["name"]} has no "recommended.decoding"; write the decoding settings into the config')
        c['decoding'] = {**rec['decoding'], **{k: v for k, v in d.items() if k != 'use_model_recommended'}}
    if c.get('max_output_tokens') == 'model':
        if 'max_output_tokens' not in rec:
            raise ValueError(f'model {spec["name"]} has no "recommended.max_output_tokens"; write a number into the config')
        c['max_output_tokens'] = rec['max_output_tokens']
    if type(c['max_output_tokens']) is not int or c['max_output_tokens'] >= spec['serve']['max_model_len']:
        raise ValueError(f'max_output_tokens must be an integer below the model\'s max_model_len ({spec["serve"]["max_model_len"]})')


def validate_config(c):
    for k in ['cohort', 'tasks', 'repetitions', 'order_seed', 'max_output_tokens', 'system_message', 'decoding', 'mode',
              'concurrency', 'primary_view', 'limits']:
        if k not in c:
            raise ValueError(f'config: missing "{k}"')
    if c['tasks'] not in ('recommended', 'all'):
        raise ValueError('config.tasks must be "recommended" or "all"')
    if type(c['repetitions']) is not int or not 1 <= c['repetitions'] <= 20:
        raise ValueError('config.repetitions must be an integer 1..20')
    if c['mode'] not in ('throughput', 'timing'):
        raise ValueError('config.mode must be "throughput" or "timing"')
    if c['mode'] == 'timing' and c['concurrency'] != 1:
        raise ValueError('timing mode measures request time, so concurrency must be 1')
    if type(c['concurrency']) is not int or not 1 <= c['concurrency'] <= 64:
        raise ValueError('config.concurrency must be an integer 1..64')
    if c['primary_view'] not in ('strict', 'single_fence'):
        raise ValueError('config.primary_view must be "strict" or "single_fence"')
    d = c['decoding']
    if set(d) != DECODING_KEYS:
        raise ValueError(f'config.decoding must have exactly {sorted(DECODING_KEYS)}')
    for key, lo, hi, open_lower in [('temperature', 0, 2, False), ('top_p', 0, 1, True), ('min_p', 0, 1, False),
                                    ('frequency_penalty', -2, 2, False), ('presence_penalty', -2, 2, False),
                                    ('repetition_penalty', 0, 2, True)]:
        v = d[key]
        if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi or (open_lower and v == lo):
            raise ValueError(f'config.decoding.{key} out of range')
    if type(d['top_k']) is not int or not (d['top_k'] == -1 or d['top_k'] >= 1):
        raise ValueError('config.decoding.top_k must be -1 or >= 1')
    if d['seed_policy'] not in ('fixed', 'per_repetition'):
        raise ValueError('config.decoding.seed_policy must be "fixed" or "per_repetition"')
    if d['temperature'] == 0 and (d['top_p'] != 1 or d['top_k'] != -1 or d['min_p'] != 0):
        raise ValueError('greedy decoding (temperature 0) requires top_p=1, top_k=-1, min_p=0')
    if d['temperature'] > 0 and d['seed_policy'] == 'fixed' and c['repetitions'] > 1:
        raise ValueError('sampling with repetitions > 1 needs seed_policy "per_repetition" (a fixed seed would repeat the same answer)')
    if 'agent' in c:
        ag = c['agent']
        if set(ag) != set(AGENT_KEYS) or any(type(ag[k]) is not t for k, t in AGENT_KEYS.items()):
            raise ValueError(f'config.agent must have exactly {sorted(AGENT_KEYS)} with types {AGENT_KEYS}')
        if not 1 <= ag['max_steps'] <= 200 or ag['max_output_tokens_total'] < 1 or ag['command_timeout_seconds'] < 1:
            raise ValueError('config.agent: max_steps 1..200, positive budgets and timeouts')
        if not set(c.get('task_types') or []) or not set(c['task_types']) <= AGENT_TASK_TYPES:
            raise ValueError(f'agent mode needs "task_types" within {sorted(AGENT_TASK_TYPES)}')
        if c['mode'] != 'throughput':
            raise ValueError('agent mode runs in throughput mode (request times include batching; use wall time per attempt)')


def agent_task_text(prompt, code):
    """The task prompt with its code block replaced by a pointer to source.py (identical for v0 and v1)."""
    if prompt.count(code) != 1:
        raise ValueError('agent mode: the program text must appear exactly once in the prompt')
    i = prompt.index(code)
    start, end = prompt.rfind('```', 0, i), prompt.find('```', i + len(code))
    if start < 0 or end < 0:
        raise ValueError('agent mode: the program is not inside a ``` code block in the prompt')
    lines = prompt[:start].rstrip().splitlines()
    if lines and lines[-1].strip().endswith(':') and len(lines[-1].strip()) <= 40:
        lines = lines[:-1]   # a label such as "source.py:" or "Source:"
    after = prompt[end + 3:].strip()
    return '\n'.join(lines).rstrip() + '\n\n' + AGENT_POINTER + ('\n\n' + after if after else '') + '\n'


def sampling_for(c, repetition):
    """Seed is base + repetition for per_repetition: the same seed for v0 and v1 within a round."""
    d = {k: v for k, v in c['decoding'].items() if k != 'seed_policy'}
    if c['decoding']['seed_policy'] == 'per_repetition':
        d['seed'] = c['decoding']['seed'] + repetition
    return d


def select_tasks(c, pairs_dir):
    cohort = REPO / c['cohort'] if not Path(c['cohort']).is_absolute() else Path(c['cohort'])
    ids = [l.strip() for l in cohort.read_text().splitlines() if l.strip() and not l.startswith('#')]
    if len(set(ids)) != len(ids):
        raise ValueError('cohort lists a pair twice')
    types = set(c.get('task_types') or [])
    tasks = []
    for pid in ids:
        pdir = pairs_dir / pid
        if not (pdir / 'pair.json').exists():
            raise ValueError(f'cohort pair {pid} not found in {pairs_dir}')
        pair = read_json(pdir / 'pair.json')
        for tj in sorted(pdir.glob('tasks/*/task.json')):
            t = read_json(tj)
            if c['tasks'] == 'recommended' and not t['recommended']:
                continue
            if types and t['record']['task_type'] not in types:
                continue
            intent = pair['record'].get('construction_intent')
            tasks.append(dict(pair_id=pid, task_id=t['record']['task_id'], task_type=t['record']['task_type'],
                              task_dir=f'pairs/{pid}/tasks/{tj.parent.name}', grader=t['grader'],
                              dataset=pair['dataset'], tier=pair['tier'], base_id=pair['base_id'] or pid,
                              language=t['language'], construction_intent=intent,
                              direction_group=DIRECTION.get(intent, 'unknown')))
    if not tasks:
        raise ValueError('no tasks selected: check the cohort, "tasks" and "task_types"')
    return tasks


def schedule(tasks, c, run_id):
    """Shuffle each round with order_seed; both variants of a task stay adjacent; which variant goes
    first is balanced across tasks and alternates across rounds (from the earlier study launcher)."""
    rng = random.Random(c['order_seed'])
    first = ['v0' if i % 2 == 0 else 'v1' for i in range(len(tasks))]
    rng.shuffle(first)
    first_by_task = {t['task_id']: v for t, v in zip(tasks, first)}
    jobs = []
    for rep in range(c['repetitions']):
        round_tasks = list(tasks)
        rng.shuffle(round_tasks)
        for t in round_tasks:
            v = first_by_task[t['task_id']]
            if rep % 2:
                v = 'v1' if v == 'v0' else 'v0'
            for position, variant in enumerate([v, 'v1' if v == 'v0' else 'v0']):
                attempt = sha256_bytes(f'{run_id}|{t["task_id"]}|{variant}|{rep}'.encode())[:20]
                jobs.append(dict(attempt_id=attempt, order=len(jobs), repetition=rep, variant=variant,
                                 variant_position=position, **t,
                                 prompt_path=f'{t["task_dir"]}/prompt.{variant}.txt',
                                 sampling=sampling_for(c, rep), max_tokens=c['max_output_tokens']))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True, type=Path)
    ap.add_argument('--server', type=Path, help='server profile (machine); default: the config\'s "server_profile"')
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--pairs', default=REPO / 'pairs', type=Path)
    ap.add_argument('--model', help='models/<name>.json to use (default: the config\'s "model")')
    a = ap.parse_args()
    c = read_json(a.config)
    name = a.model or c.get('model')
    if not isinstance(name, str):
        raise SystemExit(f'which model? Pass --model NAME or set "model" in the config (known: {", ".join(models.names())})')
    apply_model(c, models.load(name))
    validate_config(c)
    profile = a.server or c.get('server_profile')
    if not profile:
        raise SystemExit('no server profile: pass --server local/servers/<name>.json')
    profile = Path(profile)
    if not profile.is_absolute() and not profile.exists():
        profile = REPO / profile
    public, private = split_server(read_json(profile))
    c.pop('server_profile', None)
    c['server'] = public
    machine = dict(profile=str(profile.resolve()), server=private)
    run_id = a.run_dir.name
    tasks = select_tasks(c, a.pairs)
    jobs = schedule(tasks, c, run_id)
    agent = c.get('agent')
    requests = len(jobs) * (agent['max_steps'] if agent else 1)
    worst_tokens = len(jobs) * (agent['max_output_tokens_total'] + c['max_output_tokens'] if agent else c['max_output_tokens'])
    if requests > c['limits']['model_requests']:
        raise ValueError(f'{requests} requests (worst case) exceed limits.model_requests={c["limits"]["model_requests"]}')
    if worst_tokens > c['limits']['total_output_tokens']:
        raise ValueError('worst-case output tokens exceed limits.total_output_tokens')

    bundle = a.run_dir / 'bundle'
    staging = a.run_dir / '.bundle-staging'
    shutil.rmtree(staging, ignore_errors=True)
    for pid in sorted({t['pair_id'] for t in tasks}):
        shutil.copytree(a.pairs / pid, staging / 'pairs' / pid)
    cf = a.config.resolve()
    write_json(staging / 'config.json', dict(c, run_id=run_id,
                                             config_file=str(cf.relative_to(REPO)) if cf.is_relative_to(REPO) else cf.name))
    if agent:   # one task message per task (the same for v0 and v1) + the program file each variant starts from
        for t in tasks:
            tdir = staging / t['task_dir']
            rec = read_json(tdir / 'task.json')['record']
            texts = {v: agent_task_text((tdir / rec['prompt_paths'][v]).read_text(),
                                        (tdir / rec['variant_specific_context_paths'][v]).read_text()) for v in ('v0', 'v1')}
            if texts['v0'] != texts['v1']:
                raise ValueError(f'agent mode: {t["task_id"]}: v0 and v1 task messages differ outside the code')
            rel = f'agent-prompts/{t["task_id"]}.txt'
            (staging / rel).parent.mkdir(parents=True, exist_ok=True)
            (staging / rel).write_text(texts['v0'])
            t['_agent'] = (rel, rec['variant_specific_context_paths'])
        for j in jobs:
            t = next(t for t in tasks if t['task_id'] == j['task_id'])
            j['agent_prompt_path'] = t['_agent'][0]
            j['workspace_path'] = f'{j["task_dir"]}/{t["_agent"][1][j["variant"]]}'
        for t in tasks:
            t.pop('_agent', None)
    write_jsonl(staging / 'jobs.jsonl', jobs)
    for j in jobs:
        if not (staging / j['prompt_path']).exists():
            raise ValueError(f'missing prompt {j["prompt_path"]}')
    files = {str(p.relative_to(staging)): sha256_file(p) for p in sorted(staging.rglob('*')) if p.is_file()}
    content_id = sha256_bytes(json.dumps(files, sort_keys=True).encode())
    if bundle.exists():
        old = read_json(bundle / 'manifest.json')
        shutil.rmtree(staging)
        if old['content_id'] != content_id:
            raise SystemExit(f'{bundle} already exists with different content. Use a new run directory '
                             '(results must belong to exactly one frozen experiment).')
        write_json(a.run_dir / 'machine.json', machine)   # machine paths may change between resumes; results may not
        print(f'bundle unchanged ({len(jobs)} jobs); nothing to do')
        return
    write_json(staging / 'manifest.json', dict(run_id=run_id, created=utc(), content_id=content_id, jobs=len(jobs),
                                               tasks=len(tasks), pairs=len({t['pair_id'] for t in tasks}), files=files))
    staging.rename(bundle)
    write_json(a.run_dir / 'machine.json', machine)
    by_type = {}
    for t in tasks:
        by_type[t['task_type']] = by_type.get(t['task_type'], 0) + 1
    print(f'packaged {len(tasks)} tasks from {len({t["pair_id"] for t in tasks})} pairs -> {len(jobs)} requests '
          f'({c["repetitions"]} per variant); task types {by_type}; bundle {bundle}')


if __name__ == '__main__':
    main()

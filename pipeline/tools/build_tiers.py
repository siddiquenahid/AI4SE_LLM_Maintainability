"""Build the recommended tier list from the final review files.

Inputs (all inside this repo):
  docs/provenance/reviews/second-opinion-final.jsonl  - reviewer A (Claude, second opinion; revised after comparison)
  docs/provenance/reviews/prior-review-final.jsonl    - reviewer B (earlier independent review)
  docs/provenance/reviews/pair-facts.jsonl            - dataset of each pair
Outputs:
  pairs/tiers.jsonl, docs/TIERS.md, cohorts/*.txt

The tier rule is a RECOMMENDATION by one reviewer (Claude). See docs/TIERS.md.
Run: python3 tools/build_tiers.py
"""
import collections, json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REV = REPO / 'docs/provenance/reviews'

def rows(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]

A_REV = {r['pair_id']: r for r in rows(REV / 'second-opinion-final.jsonl')}
B_REV = {r['pair_id']: r for r in rows(REV / 'prior-review-final.jsonl')}
DATASET = {r['pair_id']: r['datasets'][0] for r in rows(REV / 'pair-facts.jsonl')}

# Tier A was hand-selected (2026-11-15) from the pairs that pass the consensus rule.
TIER_A = set('''degrade-c56-naming degrade-c97-naming degrade-c114-naming degrade-c23-naming degrade-c54-naming
degrade-c22-naming degrade-c106-naming degrade-c58-conditions degrade-c53-naming degrade-c53-nesting edit-c20-inline
edit-c116-nesting edit-c103-naming edit-c80-inline expand1-c19 expand1-c51 expand1-c79 expand1-c104 expand1-c72
expand1-c87 expand2-c73 expand2-c76 expand9-canitedit-46 expand9-canitedit-49 expand9-mbpp-plus-239
expand9-mbpp-plus-306 swe-type-pattern swe7-final-class-supplied swe8-aes-decoding swe8-test-injection'''.split())
# Tier C: Q&A task usable, masked-completion task not.
TIER_C = set('''swe-analysis swe-path-filter swe7-line-ending-supplied swe7-close-all-supplied swe7-sequences-supplied
swe7-dialects-supplied swe8-regexp-lines swe8-resource-cache swe8-version-detection swe8-reed-solomon'''.split())

# Extra usage conditions for specific Tier A pairs (from the reviews).
CONDITIONS = {
    'degrade-c58-conditions': 'Use only the manifest variant v1-r2.py; the older v1.py is defective and is not exported.',
    'expand1-c87': 'Run both variants on Python >= 3.12 (the source uses PEP 701 f-string syntax).',
    'degrade-c22-naming': 'Grade the exception class, not the exact CPython message text.',
    'degrade-c106-naming': 'Grade the exception class, not the exact CPython message text.',
    'degrade-c53-naming': 'Shares its v0 baseline with degrade-c53-nesting and manual-connect: analyze as one group.',
    'degrade-c53-nesting': 'Shares its v0 baseline with degrade-c53-naming and manual-connect: analyze as one group.',
}

# Stage10 candidates: reviewed by Claude only (single review). A- was folded into B by the user (2026-11-16).
STAGE10 = {
    'tierA-mbpp-plus-103-nesting': ('mbpp-plus', 'A', 'Two guards rewritten as nested inverted dispatch; 6 distinct answers; every transformed branch exercised both ways.'),
    'tierA-mbpp-plus-61-naming': ('mbpp-plus', 'A', 'Three descriptive locals renamed t1-t3 in a prefix-sum algorithm; 6 distinct answers.'),
    'tierA-mbpp-plus-771-nesting': ('mbpp-plus', 'A', 'Two guards; whole body nested. Boolean answers (balanced 3/3), so guessing is easier.'),
    'tierA-mbpp-plus-74-naming': ('mbpp-plus', 'A', 'Three renames. Boolean answers (3/3), so guessing is easier.'),
    'tierA-mbpp-plus-733-nesting': ('mbpp-plus', 'B', 'Proposed A-: passes every gate, but the contract forces sorted input, so answers follow from the function name.'),
    'tierA-mbpp-plus-733-naming': ('mbpp-plus', 'B', 'Proposed A-: same base and caveat as 733-nesting (answers follow from the name). Analyze with 733-nesting as one group.'),
    'tierA-mbpp-plus-286-naming': ('mbpp-plus', 'B', 'Proposed A-: most answers can be derived from the problem statement without reading the code.'),
    'tierA-mbpp-plus-603-naming': ('mbpp-plus', 'B', 'Proposed A-: answers derivable by a model that knows ludic numbers.'),
    'tierA-mbpp-plus-463-naming': ('mbpp-plus', 'B', 'Proposed A-: answers derivable from the problem statement; short traces (9-24 steps).'),
    'tierA-swe-unreachable-blocks': ('swe-refactor', 'A', 'jadx BlockProcessor: two helpers extracted; 8 scenarios, 8 distinct. v1 also adds an unexercised public helper.'),
    'tierA-swe-jp-wildcard': ('swe-refactor', 'A', 'javaparser JavaParserFacade wildcard overload; 9 scenarios, 9 distinct. Same file lineage as tierA-swe-jp-class-type: one base group.'),
    'tierA-swe-jp-class-type': ('swe-refactor', 'A', 'javaparser ClassOrInterfaceType overload; 9 scenarios, 9 distinct. Same file lineage as tierA-swe-jp-wildcard: one base group.'),
    'tierA-swe-generic-master': ('swe-refactor', 'B', 'mockito GenericMaster helper extraction; v1 also adds a public getGenericType(Parameter) feature in a 35-line file (confound).'),
}
# New, tier-neutral IDs for the stage10 candidates (their working IDs began with "tierA-").
def stage10_id(old):
    return 'expand10-' + old.removeprefix('tierA-')

def ok(d):
    return d in ('keep', 'keep with restrictions')

def consensus(p):
    a, b = A_REV[p], B_REV[p]
    return (ok(a['overall_disposition']) and ok(b['overall_disposition'])
            and a['behavioral_preservation'] == 'supported'
            and all(t['suitability'] == 'suitable' for t in a['tasks']))

def clean(s):
    return ' '.join(str(s).replace('[revised after comparison]', '').split())

def first_sentence(s):
    s = clean(s)
    i = s.find('. ', 40)
    return s if i < 0 else s[:i + 1]

def reason_for(p, tier):
    a = A_REV[p]
    ds = DATASET[p]
    iq = a['intervention_quality']
    notes = clean(a['intervention_notes'])
    if tier == 'A':
        return 'Meets every Tier A criterion. Change: ' + notes
    if tier == 'B':
        parts = []
        if ds == 'humanevalfix-python':
            parts.append('HumanEvalFix: a well-known benchmark bug a model may fix from memory (contamination risk), so report separately')
        if iq == 'weak':
            parts.append('weak change, may be too small to move results: ' + notes)
        elif iq == 'confounded':
            parts.append('change is mixed with other edits, report as a joint change: ' + notes)
        elif ds != 'humanevalfix-python':
            flags = [f for f in a['flags'] if f != 'stage9_meta_sentence']
            parts.append('meaningful change but with caveats (' + (', '.join(flags) or 'see review') + '): ' + notes)
        else:
            parts.append('change: ' + notes)
        return 'Both reviews keep it and all tasks are suitable, but: ' + '; '.join(parts)
    if tier == 'C':
        bad = [t for t in a['tasks'] if t['suitability'] != 'suitable']
        why = ' '.join(first_sentence(t['notes']) for t in bad)
        return 'Q&A task is suitable; the masked-completion task is not (use Q&A only). ' + why
    issues = [ISSUE[f] for f in a['flags'] if f in ISSUE]
    rs = [clean(x) for x in a['reasons'] if not x.startswith('Prompt carries the construction sentence')]
    rs = [x for x in rs if x not in BOILERPLATE]
    bad = [t['task_id'].split('/')[-1] + ': ' + first_sentence(t['notes']) for t in a['tasks'] if t['suitability'] != 'suitable']
    text = ''
    if issues: text += 'Main problem: ' + '; '.join(dict.fromkeys(issues)) + '. '
    if rs: text += ' '.join(rs) + ' '
    if bad and not issues: text += 'Task notes: ' + ' | '.join(bad) + ' '
    fixes = [clean(x) for x in a['recommended_fixes'] if clean(x).rstrip('.') not in ('None', 'None required')]
    return text + ('Suggested fix: ' + ' '.join(fixes) if fixes else '')

BOILERPLATE = {'Preserved statically; key re-derived.'}
ISSUE = {
    'spec_shortcut': 'answers can be read off the correct docstring/spec shown in the prompt',
    'low_branch_coverage': 'the asked calls never drive the transformed branches both ways',
    'degenerate_answers': 'answers are degenerate (e.g. inputs already sorted, immediate guard returns)',
    'treatment_off_repair_site': 'the bug to fix sits outside the transformed code, so the repair does not need it',
    'task_intervention_mismatch': 'the task does not exercise the transformed code',
    'policy_violation_swe_authored': 'study-written rewrite of supplied SWE code (excluded by policy)',
    'functional_change': 'the supplied before/after code changes behavior',
    'degenerate_treatment': 'the change is degenerate or the task can bypass it',
    'api_addition': 'the supplied release also adds public API',
    'completion_dictation': 'the completion instruction dictates the code',
    'algorithm_replacement': 'the task can be solved by replacing the algorithm without reading it',
    'nonterminating_start': 'the starting program does not terminate on some inputs',
    'counterpart_hint': 'the prompt hints at the other version',
    'public_api_removed': 'the supplied release removes public API',
}

def main():
    out = []
    for p in A_REV:
        if p in TIER_A:
            tier = 'A'
        elif p in TIER_C:
            tier = 'C'
        elif consensus(p):
            tier = 'B'
        else:
            tier = 'exclude' if A_REV[p]['overall_disposition'] == 'exclude' else 'revise'
        if tier == 'A':
            assert consensus(p), p
        if tier == 'C':
            assert not consensus(p), p
        a, b = A_REV[p], B_REV[p]
        out.append(dict(
            pair_id=p, dataset=DATASET[p], family=a['family'], tier=tier,
            usable=tier in ('A', 'B', 'C'),
            usable_tasks=([t['task_id'] for t in a['tasks'] if t['task_id'].endswith('/qa')] if tier == 'C'
                          else [t['task_id'] for t in a['tasks']] if tier in ('A', 'B') else []),
            reason=reason_for(p, tier), condition=CONDITIONS.get(p, ''),
            reviews=dict(
                claude_second_opinion=dict(disposition=a['overall_disposition'], behavior=a['behavioral_preservation'],
                                           intervention=a['intervention_quality'], tasks=a['task_suitability'],
                                           flags=a['flags']),
                prior_reviewer=dict(disposition=b['overall_disposition'], behavior=b['behavioral_preservation'],
                                    intervention=b['intervention_quality'], tasks=b['task_suitability'])),
            review_count=2))
    for old, (ds, tier, why) in STAGE10.items():
        out.append(dict(pair_id=stage10_id(old), original_id=old, dataset=ds, family=f'{ds} (stage10)', tier=tier,
                        usable=True, usable_tasks=[stage10_id(old) + '/qa'],
                        reason='Single review (Claude only); passed every automated stage10 gate. ' + why,
                        condition='Needs an independent second review before it is treated like the double-reviewed pairs.',
                        reviews=dict(claude_stage10=dict(proposed_tier=('A-' if 'Proposed A-' in why else tier))),
                        review_count=1))
    (REPO / 'pairs').mkdir(exist_ok=True)
    (REPO / 'pairs/tiers.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in out))
    by = collections.defaultdict(list)
    for r in out:
        by[r['tier']].append(r['pair_id'])
    cohorts = {'tier-a': by['A'], 'tier-ab': by['A'] + by['B'], 'usable': by['A'] + by['B'] + by['C'],
               'all': [r['pair_id'] for r in out]}
    for name, ids in cohorts.items():
        (REPO / 'cohorts' / f'{name}.txt').write_text(
            f'# Cohort "{name}" ({len(ids)} pairs). Generated by tools/build_tiers.py from docs/TIERS.md rules.\n'
            '# One pair_id per line; lines starting with # are comments. Edit a copy to make your own cohort.\n'
            + ''.join(i + '\n' for i in sorted(ids)))
    write_md(out)
    print({k: len(v) for k, v in by.items()}, 'total', len(out))

DATASETS = ['canitedit', 'humanevalfix-python', 'humaneval-plus', 'mbpp-plus', 'swe-refactor']

def write_md(out):
    t = collections.defaultdict(collections.Counter)
    for r in out:
        t[r['dataset']][r['tier']] += 1
    L = []
    L += ['# Pair tiers (recommendation)', '',
          '> **Read this first.** These tiers are one reviewer\'s recommendation (Claude, acting as the second-opinion reviewer, '
          '2026-11-15/16). They come from two code reviews of the pairs, not from model results. Other researchers may weigh '
          'the same evidence differently, and further review may move pairs between tiers. Nothing here shows which way a '
          'change affects model difficulty; that is what the experiment measures. The tier is metadata on each pair, and '
          'it never removes a pair from the repo. Every pair is in `pairs/`, and you pick what runs with a cohort file.',
          '',
          '## What each tier means', '',
          '| Tier | Meaning | How to use it |', '|---|---|---|',
          '| **A** (primary) | Both reviews keep the pair; behavior is preserved; every task is suitable; the change is meaningful and sits in the code the task needs; there are no uncontrolled side changes; and it is not a HumanEval-family problem a model may have memorized. | Primary evidence. Start pilots here. |',
          '| **B** (secondary) | Both reviews keep it and every task is suitable, but there is one caveat: a well-known benchmark (HumanEvalFix), a weak change, or a change mixed with other edits. Stage10 pairs proposed as "A-" (answers can be worked out from the name or problem statement) are also here. | Secondary evidence. Analyze as separate groups (by caveat), not pooled with A. |',
          '| **C** (Q&A only) | SWE pairs whose Q&A task is suitable but whose masked-completion task is not (the hidden code is identical in both versions or the instruction dictates it). | Run the Q&A task only. The cohort runner does this automatically using `usable_tasks`. |',
          '| revise | At least one review found a defect that a new version of the task or pair could fix. | Not recommended as-is. The reason column says what to fix. |',
          '| exclude | Not usable: a policy exclusion (study-written SWE renames), a degenerate change, or supplied code whose behavior changes. | Do not use. |',
          '',
          '**How the tiers were assigned.**',
          '1. Consensus rule: both reviews say keep or keep-with-restrictions, behavior preservation is "supported", and every task is "suitable". 90 of the 154 reviewed pairs pass.',
          '2. Tier A: picked by hand from those 90. The A conditions above were applied pair by pair. The other 60 are Tier B.',
          '3. Tier C: 10 SWE pairs that fail the rule only because of their masked-completion task.',
          '4. Revise or exclude: everything else, following the second-opinion disposition.',
          '5. Stage10 candidates (13): only one review so far, Claude\'s. Their proposed "A-" tier was folded into B by the project lead. Their IDs were renamed from `tierA-...` to `expand10-...` so the ID does not imply a tier.',
          '',
          'Sources: `docs/provenance/reviews/` holds both final reviews and the comparison. This file and `pairs/tiers.jsonl` are generated by `tools/build_tiers.py`.',
          '',
          '## Tally by dataset', '',
          '| Dataset | A | B | C | Usable | Revise | Exclude | Total |', '|---|---|---|---|---|---|---|---|']
    tot = collections.Counter()
    for d in DATASETS:
        c = t[d]; u = c['A'] + c['B'] + c['C']; tot.update(c)
        L.append(f"| {d} | {c['A']} | {c['B']} | {c['C']} | **{u}** | {c['revise']} | {c['exclude']} | {sum(c.values())} |")
    u = tot['A'] + tot['B'] + tot['C']
    L.append(f"| **Total** | **{tot['A']}** | **{tot['B']}** | **{tot['C']}** | **{u}** | **{tot['revise']}** | **{tot['exclude']}** | **{sum(tot.values())}** |")
    L += ['', 'Shared baselines (canitedit/53 trio, canitedit/114, canitedit/116, the two javaparser stage10 pairs, the two mbpp-plus-733 pairs) must be analyzed as one group each.', '']
    names = {'A': 'Tier A (primary)', 'B': 'Tier B (secondary)', 'C': 'Tier C (Q&A only)', 'revise': 'Not recommended as-is: revise', 'exclude': 'Not recommended: exclude'}
    for tier in ['A', 'B', 'C', 'revise', 'exclude']:
        rs = sorted((r for r in out if r['tier'] == tier), key=lambda r: (DATASETS.index(r['dataset']), r['pair_id']))
        L += [f'## {names[tier]} ({len(rs)})', '', '| Pair | Dataset | Reviews | Why this tier | Condition |', '|---|---|---|---|---|']
        for r in rs:
            rv = r['reviews']
            if r['review_count'] == 2:
                who = f"A: {rv['claude_second_opinion']['disposition']} / B: {rv['prior_reviewer']['disposition']}"
            else:
                who = f"single review (proposed {rv['claude_stage10']['proposed_tier']})"
            esc = lambda s: s.replace('|', '\\|')
            L.append(f"| `{r['pair_id']}` | {r['dataset']} | {who} | {esc(r['reason'])} | {esc(r['condition'])} |")
        L.append('')
    L += ['Reviews column: A = Claude second-opinion review (revised after comparison); B = prior independent review. KWR = keep with restrictions.']
    (REPO / 'docs/TIERS.md').write_text('\n'.join(L).replace('keep with restrictions', 'KWR') + '\n')

if __name__ == '__main__':
    main()

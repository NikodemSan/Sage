"""Verify the charged reply-order replay and record the screening decision."""
from collections import Counter

from shallow_order import CASES, PLAN, PROBE, ROOT
from scout import chess, read, sha, write


def describe(record, plan, cases, probes):
    row = record['row']
    index = row['id']
    selection = plan['inputs'][str(index)]
    case = cases[index]
    assert case['fen'] == row['case']['fen']
    assert row['archive_exact']
    base = row['ordinary']
    arm = row['analyses']['shallow_order']
    probe = probes[index]
    grades = probe['grades']
    best = min(grades, key=lambda g: (-g['depths']['1'], g['move']))
    assert best['move'] == selection['probe_reply']
    assert selection['probe_nodes'] == sum(g['nodes'] for g in grades)
    budget = case['logged']['response']['nodes']
    work = arm['info']['stats']['nodes'] + selection['probe_nodes']
    assert work <= budget + 1
    root = chess.Board(case['fen'])
    before = root.san(chess.Move.from_uci(base['move']))
    after = root.san(chess.Move.from_uci(arm['move']))
    root.push_uci(base['move'])
    reply = root.san(chess.Move.from_uci(best['move']))
    margin, runner_up = sorted((g['depths']['1'] for g in grades), reverse=True)[:2]
    return dict(index=index, archive=case['archive'], round=case['round'],
                opening=case['opening'], control=case['control'], exact=row['archive_exact'],
                ordinary=before, selected=reply, candidate=after,
                agrees_with_reference=None if not row['reply'] else best['move']==row['reply'],
                d1_margin_cp=margin-runner_up, score_rank_before_promotion=arm['watch']['score_rank'],
                watched=arm['watch']['main'], candidate_depth=arm['depth'], ordinary_depth=base['depth'],
                probe_nodes=selection['probe_nodes'], candidate_nodes=arm['info']['stats']['nodes'],
                charged_nodes=work, archived_nodes=budget, **row['paired'])


def run():
    plan = read(PLAN)
    source = ROOT / 'shallow-orders.json'
    data = read(source)
    assert data['plan'] == sha(PLAN)
    assert [str(r['row']['id']) for r in data['results']] == list(plan['inputs'])
    probes = {r['case']:r['result'] for r in read(PROBE)['results']}
    cases = read(CASES)['cases']
    rows = []
    for record in data['results']:
        assert record['plan'] == data['plan']
        rows.append(describe(record, plan, cases, probes))
    groups = {}
    for held_out in (False, True):
        for control in (False, True):
            group = [r for r in rows if (r['archive']=='selfplay')==held_out and r['control']==control]
            if group:
                key = ('holdout' if held_out else 'discovery') + (' controls' if control else ' mistakes')
                groups[key] = dict(count=len(group), verdicts=dict(Counter(r['result'] for r in group)),
                                   lower_depth=sum(r['candidate_depth']<r['ordinary_depth'] for r in group))
    successes = [r for r in rows if not r['control'] and r['result']=='improved']
    controls = [r for r in rows if r['control']]
    checks = dict(two_mistakes=len(successes)>=2,
                  heldout_improved=any(r['archive']=='selfplay' for r in successes),
                  control_no_regression=all(r['result']!='regressed' for r in controls),
                  controls_at_most_one_lower_depth=sum(r['candidate_depth']<r['ordinary_depth'] for r in controls)<=1)
    write(ROOT / 'shallow-order-summary.json', dict(run=sha(source), groups=groups, checks=checks, passed=all(checks.values()), rows=rows))
    for r in rows:
        print(r['index'],r['opening'],r['control'],r['selected'],r['ordinary'],r['candidate'],r['delta_cp'],
              (r['ordinary_depth'],r['candidate_depth']),r['probe_nodes'],r['d1_margin_cp'],r['score_rank_before_promotion'])
    print(groups)
    print(checks)


if __name__ == '__main__':
    run()
"""Stress-test a fixed assignment policy using observed operation completions."""
from collections import defaultdict
from csv import DictReader, DictWriter
from graphlib import TopologicalSorter
from math import ceil, log1p, sqrt
from pathlib import Path
from random import Random
from statistics import mean, median
import json

from directional_kinematics import time_seconds
from reconcile import quantile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CERTIFIED = ROOT / '04_code/repaired_12'
TEAM = ROOT / '00_inputs/team/results'
N = 256
SEED = 20261128


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(DictReader(file))


def build():
    certificate = json.loads((CERTIFIED / 'repair_summary.json').read_text(encoding='utf-8'))
    assert certificate['certified'] and certificate['output_metrics']['heat_count'] == 12
    limits = certificate['assumptions']
    co = limits['station_coordinates_m']
    positions = limits['initial_positions_m']
    zones = tuple((x-3, x+3) for k,x in co.items() if k.startswith(('LF','RH','CC','SLAG','REPAIR')))
    cranes = csv_rows(CERTIFIED / 'schedule_crane.csv')
    facilities = csv_rows(CERTIFIED / 'schedule_facility.csv')
    nodes = {r['job_id']:r for r in cranes+facilities}
    anchors = defaultdict(list)
    heat_edges, cast_edges = [], []
    heats, fleets, machines, campaigns = (defaultdict(list) for _ in range(4))
    for node in nodes.values():
        heats[node['heat_id'], node['cmd_no']].append(node)
    assert len(heats) == 12
    for node in cranes:
        fleets[node['crane']].append(node)
    for node in facilities:
        machines[node['station']].append(node)
        if node['kind'] == 'CAST':
            assert node['cast_note']
            campaigns[node['station'],node['cast_note']].append(node)
    start_key = lambda r: (int(r['start_min']), r['job_id'])
    for group in heats.values():
        items = sorted(group, key=lambda row:int(row['seq']))
        for first,second in zip(items,items[1:]):
            heat_edges.append((first['job_id'],second['job_id']))
    for group in campaigns.values():
        items = sorted(group, key=lambda row:int(row['cast_seq']))
        for first,second in zip(items,items[1:]):
            if int(second['cast_seq']) == int(first['cast_seq'])+1:
                cast_edges.append((first['job_id'],second['job_id']))
    for first,second in heat_edges+cast_edges:
        anchors[second].append((first, 0))
    for group in machines.values():
        items = sorted(group, key=start_key)
        for first,second in zip(items,items[1:]):
            anchors[second['job_id']].append((first['job_id'], 0))
    for crane,group in fleets.items():
        items = sorted(group, key=start_key)
        previous_id, previous_position = None, positions[crane]
        for row in items:
            take_from = co[row['origin']]
            order_change = ceil(time_seconds(previous_position,take_from,60,zones)/60)
            anchors[row['job_id']].append((previous_id, order_change))
            previous_id, previous_position = row['job_id'], co[row['destination']]
    schedule = list(TopologicalSorter({k:{a for a,_ in anchors[k] if a is not None}
                                      for k in nodes}).static_order())
    return nodes, anchors, schedule, cast_edges, co, zones


def replay(nodes, anchors, schedule, cast_edges, co, zones, cv, draws, stochastic, start_buffer=0):
    starts, ends = {}, {}
    delivery_windows = []
    campaign_starts = {first for first,_ in cast_edges} - {second for _,second in cast_edges}
    for key in schedule:
        row = nodes[key]
        crane = 'crane' in row
        plan_start = int(row['start_min'])
        duration = int(row['duration_min'])
        segment = row.get('segment') or {'LF':'LF_PROC', 'RH':'RH_PROC', 'CAST':'CAST',
                                         'SLAG':'SLAG_PROC', 'REPAIR':'REP_PROC'}[row['kind']]
        if stochastic:
            c = cv.get(segment,.15)
            variance = log1p(c*c)
            multiplier = min(2.,max(.55,draws.lognormvariate(-variance/2,sqrt(variance))))
            duration = max(1, round(duration*multiplier))
        if crane:
            time_floor = ceil(time_seconds(co[row['origin']],co[row['destination']],60,zones)/60)
            duration = max(time_floor,duration)
        # All duration values influence starts only through completed predecessors.
        earliest = plan_start + (start_buffer if key in campaign_starts else 0)
        start = max([earliest, *(ends.get(a,0)+lag for a,lag in anchors[key])])
        starts[key], ends[key] = start,start+duration
        if crane and row['segment'].endswith('2CC'):
            delivery_windows.append(max(0,ends[key]-int(row['deadline_min'])))
    cast_gaps = [starts[b]-ends[a] for a,b in cast_edges]
    assert all(g >= 0 for g in cast_gaps)
    return dict(makespan_min=max(ends.values()), same_cast_gaps=sum(g>0 for g in cast_gaps),
                cast_gap_minutes=sum(cast_gaps), late_caster_deliveries=sum(d>0 for d in delivery_windows),
                caster_delivery_tard_min=sum(delivery_windows),
                start_slippage_min=sum(starts[k]-int(r['start_min']) for k,r in nodes.items() if 'crane' in r))


def main():
    arguments = build()
    cv = json.loads((TEAM / 'scenario2_mc_summary.json').read_text(encoding='utf-8'))['segment_cv']
    rng = Random(SEED)
    deterministic = replay(*arguments,cv,rng,False)
    samples = [dict(sample=i+1,**replay(*arguments,cv,rng,True)) for i in range(N)]
    with (HERE/'dispatch_replay.csv').open('w',encoding='utf-8',newline='') as file:
        writer = DictWriter(file, fieldnames=list(samples[0]))
        writer.writeheader()
        writer.writerows(samples)
    report = dict(seed=SEED,samples=N,heat_count=12,eligible_same_cast_handoffs=len(arguments[3]),
                  deterministic_with_motion=deterministic,
                  stochastic_aggregates={k:{'mean':mean(r[k] for r in samples),'p50':median(r[k] for r in samples),
                                            'p90':quantile([r[k] for r in samples],.90)} for k in deterministic},
                  all_cast_handoffs_preserved=sum(r['same_cast_gaps']==0 for r in samples),
                  no_caster_delivery_deadline_misses=sum(r['late_caster_deliveries']==0 for r in samples),
                  interpretation='Frozen assignment/resource order and nominal-start floors; no future action uses a realized duration before observed completion. After retiming there is no shared-rail clearance proof. Test is a stress diagnostic for synchronization, not an executable dispatch.')
    (HERE/'dispatch_replay.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    run_buffer_policy_test(arguments, cv)


def run_buffer_policy_test(arguments, cv):
    """Compare a predetermined hold at the opening of each multi-heat segment."""
    records = []
    grids = (0, 3, 6, 10, 15, 20)
    # Use the same duration draws for each policy and fresh draws for the test split.
    for group, seed in [('development', SEED), ('held_out', SEED+1)]:
        for buffer in grids:
            rng = Random(seed)
            outcomes = [replay(*arguments, cv, rng, True, start_buffer=buffer) for _ in range(N)]
            records.append(dict(group=group, buffer_min=buffer, samples=N,
                                gap_free=sum(r['same_cast_gaps']==0 for r in outcomes),
                                delivery_deadlines_met=sum(r['late_caster_deliveries']==0 for r in outcomes),
                                gap_median_min=median(r['cast_gap_minutes'] for r in outcomes),
                                p90_gap_min=quantile([r['cast_gap_minutes'] for r in outcomes], .90),
                                p90_finish_min=quantile([r['makespan_min'] for r in outcomes], .90)))
    with (HERE/'dispatch_buffer_policy.csv').open('w', encoding='utf-8', newline='') as file:
        writer = DictWriter(file, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print('Fixed-policy hold sensitivity, separate held-out draws:')
    print(json.dumps([r for r in records if r['group']=='held_out'], indent=2))


if __name__ == '__main__':
    main()

"""Audit a fixed steel-ladle timetable or repair it with shared-rail constraints.

The schedule comes from the team's task/facility CSVs. Geometry is schematic.
Crane service profiles are direct, linear over each inclusive task interval.
The assumed common speed is a limit. Idle/deadhead motion can vary up to it.
"""

from __future__ import annotations

import argparse
import ast
import csv
from collections import defaultdict
from dataclasses import dataclass, replace
import importlib.util
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEAM = ROOT / '00_inputs/team'
DEPENDENCIES = ROOT / '.deps'
ORDER = (2, 4, 3, 5, 1)
OLD_ORDER = (2, 3, 4, 5, 1)
RANK = {crane: k for k, crane in enumerate(ORDER)}
SPEED = 60
GAP = 5
MIN_POS, MAX_POS = -20, 275
INITIAL = dict(zip(ORDER, (0, 60, 120, 180, 240)))
EPS = 1e-6


@dataclass(frozen=True)
class Move:
    job: str
    heat: str
    origin: str
    destination: str
    start: int
    end: int
    crane: int
    x0: int
    x1: int

    def x(self, t):
        return self.x0 + (self.x1 - self.x0) * (t - self.start) / self.duration

    @property
    def duration(self):
        return self.end - self.start


def source_tables():
    results = TEAM / 'results'
    with (results / 'summary_optimal_75heats_det60.json').open(encoding='utf-8') as f:
        stations = {key: int(value) for key, value in json.load(f)['station_coordinates_m'].items()}
    return read_csv(results / 'schedule_crane.csv'), read_csv(results / 'schedule_facility.csv'), stations


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_moves(rows, stations):
    return [Move(row['job_id'], row['heat_id'], row['origin'], row['destination'],
                 int(row['start_min']), int(row['end_min']), int(row['crane']),
                 stations[row['origin']], stations[row['destination']]) for row in rows]


def pair_violation(a, b, rank_a, rank_b, gap, speed):
    """Return positive mismatch (m), an attaining time, and constraint type.

    For disjoint direct motion intervals, common-speed Lipschitz continuity
    means only the nearest endpoints matter. For overlapping intervals, the
    maximum separation deficit is attained at an overlap endpoint.
    """
    if a.end <= b.start:
        comparisons = [(a.x1, b.x0, a.end, b.start)]
    elif b.end <= a.start:
        comparisons = [(a.x0, b.x1, a.start, b.end)]
    elif rank_a == rank_b:
        return 1.0, max(a.start, b.start), 'same_crane_overlap'
    else:
        times = (max(a.start, b.start), min(a.end, b.end))
        comparisons = [(a.x(t), b.x(t), t, t) for t in times]
    max_shortfall, when = -float('inf'), 0
    for xa, xb, ta, tb in comparisons:
        if rank_a == rank_b:
            required = abs(xa-xb)
        else:
            required = (xa-xb) * (1 if rank_a < rank_b else -1) + abs(rank_a-rank_b)*gap
        shortfall = required - speed * abs(ta-tb)
        if shortfall > max_shortfall:
            max_shortfall, when = shortfall, min(ta, tb)
    kind = 'same_crane_deadhead' if rank_a == rank_b else ('cross_crane_clearance' if comparisons[0][2] == comparisons[0][3]
                                                         else 'cross_crane_reposition')
    return max_shortfall, when, kind


def relevant_pairs(moves, positions, speed):
    """Ignore pairs too far apart even at opposite rail ends."""
    ordered = sorted(moves, key=lambda move: move.start)
    max_pad = ceil((positions[1] - positions[0]) / speed)
    for i, first in enumerate(ordered):
        for j in range(i + 1, len(ordered)):
            second = ordered[j]
            if second.start > first.end + max_pad:
                break
            yield first, second


def fixed_conflicts(moves, order=ORDER, gap=GAP, speed=SPEED, positions=(MIN_POS, MAX_POS)):
    rank = {crane: k for k, crane in enumerate(order)}
    conflicts = []
    for first, second in relevant_pairs(moves, positions, speed):
        amount, when, kind = pair_violation(first, second, rank[first.crane], rank[second.crane], gap, speed)
        if amount > EPS:
            conflicts.append({'kind': kind, 'time_min': when, 'shortfall_m': round(amount, 6),
                              'job_a': first.job, 'crane_a': first.crane, 'heat_a': first.heat,
                              'job_b': second.job, 'crane_b': second.crane, 'heat_b': second.heat})
    return sorted(conflicts, key=lambda row: (row['time_min'], row['kind'], row['job_a'], row['job_b']))


def same_station_events(moves):
    endpoints = defaultdict(list)
    for move in moves:
        endpoints[move.start, move.origin].append((move.crane, move.job, 'pickup'))
        endpoints[move.end, move.destination].append((move.crane, move.job, 'drop'))
    return [{'time_min': minute, 'station': station, 'crane_a': a[0], 'job_a': a[1], 'event_a': a[2],
             'crane_b': b[0], 'job_b': b[1], 'event_b': b[2]}
            for (minute, station), events in sorted(endpoints.items()) for a, b in combinations(sorted(events), 2)
            if a[0] != b[0]]


def initial_earliest(move, crane, initial, gap, speed, order=ORDER):
    rank = {k: i for i, k in enumerate(order)}
    assigned = rank[crane]
    target = move.x0 - assigned * gap
    required = 0
    for k, x in initial.items():
        j = rank[k]
        initial_transformed = x - j * gap
        difference = initial_transformed - target
        if j == assigned:
            required = max(required, abs(difference))
        else:
            required = max(required, difference if j < assigned else -difference)
    return ceil(required / speed)


def trajectory(moves, end, gap=GAP, speed=SPEED, positions=(MIN_POS, MAX_POS), initial=INITIAL, snapshots=None):
    """Construct a piecewise-linear trajectory from feasible anchor cones.

    Add the implied loaded position for every global knot in each job. After
    subtracting rank*gap, the maximum over earlier-rank speed cones enforces
    isotonicity and reaches all prescribed positions exactly.
    """
    snapshots = snapshots or {}
    times = sorted({0, end,*snapshots} | {t for m in moves for t in (m.start, m.end)})
    anchors = [(RANK[k], 0, x-RANK[k]*gap, f'initial-{k}') for k, x in initial.items()]
    for time_minute, state in snapshots.items():
        anchors.extend((RANK[k], time_minute, x-RANK[k]*gap, f'snapshot-{k}') for k,x in state.items())
    for move in moves:
        assert abs(move.x1-move.x0) <= speed*move.duration + EPS, f'loaded speed {move.job}'
        rank = RANK[move.crane]
        anchors.extend((rank, t, move.x(t)-rank*gap, move.job) for t in times if move.start <= t <= move.end)
    lower, upper = positions[0], positions[1]-(len(ORDER)-1)*gap
    assert all(lower-EPS <= value <= upper+EPS for _, _, value, _ in anchors), 'rail boundary requires overhang'
    by_rank = [[(t,x) for i,t,x,_ in anchors if i == j] for j in range(len(ORDER))]
    x_grid = {}
    last = [initial[k]-i*gap for i,k in enumerate(ORDER)]
    for t in times:
        lower_cones = [max((x-speed*abs(t-s) for s,x in pairs), default=lower) for pairs in by_rank]
        upper_cones = [min((x+speed*abs(t-s) for s,x in pairs), default=upper) for pairs in by_rank]
        for i,k in enumerate(ORDER):
            low = max(lower, max(lower_cones[:i+1]))
            high = min(upper, min(upper_cones[i:]))
            assert low <= high+EPS, f'empty viable domain for crane {k} at {t}'
            last[i] = min(high,max(low,last[i]))
            x_grid[k,t] = last[i]+i*gap
    for i,t,x,jid in anchors:
        assert abs(x_grid[ORDER[i], t]-(x+i*gap)) <= EPS, f'unreachable anchor {jid} at {t}'
    min_gap = min(x_grid[b,t]-x_grid[a,t] for a,b in zip(ORDER,ORDER[1:]) for t in times)
    max_speed = max(abs(x_grid[k,b]-x_grid[k,a])/(b-a) for a,b in zip(times,times[1:]) for k in ORDER)
    assert min_gap >= gap-EPS and max_speed <= speed+EPS
    travel = {k: 0. for k in ORDER}
    for a,b in zip(times,times[1:]):
        for k in ORDER:
            travel[k] += abs(x_grid[k,b]-x_grid[k,a])
    positions_csv = [{'time_min': t, **{f'crane_{k}_m': round(x_grid[k,t], 6) for k in ORDER}} for t in times]
    return positions_csv, {'trajectory_knots': len(times), 'min_clearance_m': round(min_gap, 6),
                           'max_speed_m_per_min': round(max_speed, 6),
                           'movement_m': {k: round(value,6) for k,value in travel.items()},
                           'movement_at_limit_equivalent_min': round(sum(travel.values())/speed,6)}


def operating_metrics(crane_rows, facility_rows):
    by_heat = defaultdict(list)
    by_cast = defaultdict(list)
    by_facility = defaultdict(list)
    jobs_by_crane = defaultdict(list)
    for row in crane_rows:
        by_heat[row['cmd_no']].append(row)
        jobs_by_crane[int(row['crane'])].append(row)
    for row in facility_rows:
        by_heat[row['cmd_no']].append(row)
        by_facility[row['station']].append(row)
        if row['kind'] == 'CAST' and row['cast_note']:
            by_cast[row['station'], row['cast_note']].append(row)
    process_violations = 0
    for rows in by_heat.values():
        ordered = sorted(rows, key=lambda r: int(r['seq']))
        process_violations += sum(int(b['start_min']) < int(a['end_min']) for a,b in zip(ordered,ordered[1:]))
    overlaps = {}
    for name, grouping in [('facility', by_facility), ('crane', jobs_by_crane)]:
        overlaps[name] = 0
        for rows in grouping.values():
            ordered = sorted(rows, key=lambda r: int(r['start_min']))
            overlaps[name] += sum(int(b['start_min']) < int(a['end_min']) for a,b in zip(ordered,ordered[1:]))
    cast_gaps = []
    for rows in by_cast.values():
        ordered = sorted(rows, key=lambda r: int(r['cast_seq']))
        cast_gaps.extend(int(b['start_min']) - int(a['end_min']) for a,b in zip(ordered,ordered[1:])
                         if int(b['cast_seq']) == int(a['cast_seq']) + 1)
    # The source provides flattened job readiness. This is not measured queue wait.
    return {'heat_count': len(by_heat), 'crane_jobs': len(crane_rows), 'facility_jobs': len(facility_rows),
            'precedence_violations': process_violations, 'facility_overlaps': overlaps['facility'],
            'same_crane_overlaps': overlaps['crane'], 'cast_adjacent_pairs': len(cast_gaps),
            'cast_nonzero_handoffs': sum(gap != 0 for gap in cast_gaps), 'cast_gap_minutes': sum(max(0,g) for g in cast_gaps),
            'cast_overlapping_minutes': sum(max(0,-g) for g in cast_gaps),
            'wait_from_flattened_ready_min': sum(int(r['start_min'])-int(r['ready_min']) for r in crane_rows),
            'late_window_tasks': sum(int(r['end_min']) > int(r['deadline_min']) for r in crane_rows),
            'late_window_minutes': sum(max(0,int(r['end_min'])-int(r['deadline_min'])) for r in crane_rows),
            'makespan_min': max(int(r['end_min']) for r in [*crane_rows,*facility_rows]),
            'eligibility_violations': sum(int(r['crane']) not in ast.literal_eval(r['crane_pool']) for r in crane_rows),
            'early_release_violations': sum(int(r['start_min']) < int(r['ready_min']) for r in crane_rows),
            'duration_violations': sum(int(r['end_min'])-int(r['start_min']) != int(r['duration_min']) for r in [*crane_rows,*facility_rows])}


def audit(out, gap, speed):
    rows, facilities, stations = source_tables()
    moves = make_moves(rows, stations)
    report = {'assumptions': {'station_coordinates_m': stations, 'rail_limits_m': [MIN_POS, MAX_POS],
                              'order': ORDER, 'gap_m': gap, 'speed_m_per_min': speed},
              'operating_metrics': operating_metrics(rows, facilities)}
    same_station = same_station_events(moves)
    write_csv(out/'incumbent_same_station_events.csv', same_station)
    report['same_station_event_pairs'] = len(same_station)
    report['same_station_time_bins'] = len({(r['time_min'], r['station']) for r in same_station})
    for label, order in [('reconciled', ORDER), ('archived', OLD_ORDER)]:
        issues = fixed_conflicts(moves, order=order, gap=gap, speed=speed)
        write_csv(out/f'incumbent_rail_conflicts_{label}.csv', issues)
        report[label+'_rail_pair_conflicts'] = {kind: sum(row['kind'] == kind for row in issues)
                                                for kind in sorted({row['kind'] for row in issues})}
    report['loaded_speed_violations'] = sum(abs(m.x1-m.x0) > speed*m.duration for m in moves)
    report['initial_reachability_violations'] = sum(m.start < initial_earliest(m,m.crane,INITIAL,gap,speed) for m in moves)
    bounds = lambda m: (MIN_POS+RANK[m.crane]*gap, MAX_POS-(len(ORDER)-1-RANK[m.crane])*gap)
    report['rail_bound_violations'] = sum(min(m.x0,m.x1) < bounds(m)[0] or max(m.x0,m.x1) > bounds(m)[1] for m in moves)
    (out/'incumbent_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def bad_runs(a, b, rank_a, rank_b, gap, speed):
    """Disallowed integer start offsets (start of b less start of a)."""
    a = replace(a, start=0, end=a.duration)
    b = replace(b, start=0, end=b.duration)
    margin = ceil((MAX_POS-MIN_POS)/speed)
    runs = []
    for delta in range(-b.duration-margin, a.duration+margin+1):
        shifted = replace(b, start=delta, end=delta+b.duration)
        if pair_violation(a, shifted, rank_a, rank_b, gap, speed)[0] <= EPS:
            continue
        if runs and delta == runs[-1][1]+1:
            runs[-1][1] = delta
        else:
            runs.append([delta,delta])
    return runs


def allowed_ranges(bad, horizon):
    start = -horizon
    ranges = []
    for left,right in bad:
        if start < left:
            ranges.append([start,left-1])
        start = right+1
    return [*ranges,[start,horizon]]


def state_at(rows, moment):
    for a,b in zip(rows,rows[1:]):
        t0,t1 = int(a['time_min']),int(b['time_min'])
        if t0 <= moment <= t1:
            weight = (moment-t0)/(t1-t0)
            return {k:(1-weight)*float(a[f'crane_{k}_m'])+weight*float(b[f'crane_{k}_m']) for k in ORDER}
    raise ValueError(f'Decision minute {moment} outside nominal schedule')


def state_bad_runs(move, crane, moment, snapshot, gap, speed):
    rank = RANK[crane]
    margin = ceil((MAX_POS-MIN_POS)/speed)
    runs = []
    for start in range(max(0,moment-move.duration-margin),moment+margin+1):
        shifted = replace(move,start=start,end=start+move.duration)
        closest = min(shifted.end,max(shifted.start,moment))
        point = shifted.x(closest)-rank*gap
        allowances = []
        for k,x in snapshot.items():
            j = RANK[k]
            shift = x-j*gap
            allowances.append(abs(shift-point) if j == rank else ((shift-point) if j < rank else (point-shift)))
        if max(allowances) <= speed*abs(closest-moment)+EPS:
            continue
        if runs and start == runs[-1][1]+1:
            runs[-1][1] = start
        else:
            runs.append([start,start])
    return runs


def shift_tail(rows, moment, delay):
    output = []
    for row in rows:
        offset = delay if int(row['start_min']) >= moment else 0
        start,end = int(row['start_min'])+offset,int(row['end_min'])+offset
        output.append({**row,'start_min':start,'end_min':end,
                       'start_clock':f'{start//60:02d}:{start%60:02d}','end_clock':f'{end//60:02d}:{end%60:02d}'})
    return output


def import_team_solver():
    if DEPENDENCIES.is_dir():
        sys.path.insert(0, str(DEPENDENCIES))
    path = TEAM/'code/code_01_ladle_scheduling_solver_v3.py'
    spec = importlib.util.spec_from_file_location('team_solver', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def count_heats(rows, number):
    return set(dict.fromkeys(row['cmd_no'] for row in rows)) if number == 0 else set(list(dict.fromkeys(row['cmd_no'] for row in rows))[:number])


def repair(args, out):
    old, old_fac, stations = source_tables()
    shock = None
    snapshots = {}
    outage = None
    if args.reference_repair:
        folder = args.reference_repair
        old = read_csv(folder/'schedule_crane.csv')
        old_fac = read_csv(folder/'schedule_facility.csv')
        nominal_path = read_csv(folder/'trajectory_knots.csv')
        if args.outage_crane is not None:
            if args.decision_time is None or args.outage_duration <= 0 or args.delay:
                raise ValueError('Outage requires a decision minute and positive duration, without release delay')
            decision = args.decision_time
            k = args.outage_crane
            if any(int(r['crane'])==k and int(r['start_min']) < decision < int(r['end_min']) for r in old):
                raise ValueError('The outage experiment uses a crane that is carrying no ladle at the decision instant')
            state = state_at(nominal_path,decision)
            shock = {'type':'stationary_crane_outage','crane':k,'decision_min':decision,
                     'duration_min':args.outage_duration,'restore_min':decision+args.outage_duration,'state_m':state}
            outage = Move('outage','-','OUTAGE','OUTAGE',decision,shock['restore_min'],k,state[k],state[k])
            shift_minutes = args.outage_duration
        else:
            target = next(r for r in old if r['job_id'] == args.shock_job)
            decision = args.decision_time if args.decision_time is not None else int(target['ready_min'])
            if int(target['start_min']) < decision or args.delay <= 0:
                raise ValueError('The delayed job must not have started at the decision point; delay must be positive')
            shock = {'type':'release_delay','job':target['job_id'],'heat':target['heat_id'],'decision_min':decision,
                     'original_release_min':int(target['ready_min']),'release_delay_min':args.delay,
                     'state_m':state_at(nominal_path,decision)}
            target['ready_min'] = str(int(target['ready_min'])+args.delay)
            shift_minutes = args.delay
        snapshots[decision] = shock['state_m']
    chosen = count_heats(old,args.heats)
    old = [r for r in old if r['cmd_no'] in chosen]
    old_fac = [r for r in old_fac if r['cmd_no'] in chosen]
    source_metrics = operating_metrics(old,old_fac)
    module = import_team_solver()
    module.CRANE_ORDER = ORDER
    jobs = [module.CraneJob(r['job_id'],r['heat_id'],r['cmd_no'],int(r['seq']),r['segment'],r['origin'],r['destination'],
                            int(r['ready_min']),int(r['deadline_min']),int(r['duration_min']),r['laden']=='True',
                            int(r['source_row']),ast.literal_eval(r['crane_pool'])) for r in old]
    fac_jobs = [module.FacilityJob(r['job_id'],r['heat_id'],r['cmd_no'],int(r['seq']),r['kind'],r['station'],
                                   int(r['duration_min']),r['cast_note'],int(r['cast_seq'])) for r in old_fac]
    seed = {r['job_id']:(int(r['crane']),int(r['start_min']),int(r['end_min'])) for r in old}
    hinted_facilities = {}
    if args.hint_repair:
        seed.update({r['job_id']:(int(r['crane']),int(r['start_min']),int(r['end_min']))
                     for r in read_csv(args.hint_repair/'schedule_crane.csv') if r['job_id'] in seed})
        hinted_facilities = {r['job_id']:int(r['start_min']) for r in read_csv(args.hint_repair/'schedule_facility.csv')}
    if shock:
        module.PINNED_CRANE = {r['job_id']:(int(r['start_min']),int(r['crane'])) for r in old if int(r['start_min']) < decision}
        module.PINNED_FAC = {r['job_id']:int(r['start_min']) for r in old_fac if int(r['start_min']) < decision}
        shock['frozen_crane_jobs'] = len(module.PINNED_CRANE)
        shock['frozen_facility_jobs'] = len(module.PINNED_FAC)
    model,W,R,starts,ends,assigned,fac_starts,fac_ends,horizon = module._build_model(jobs,fac_jobs,seed,True,0)
    for jid,value in hinted_facilities.items():
        if jid in fac_starts:
            model.AddHint(fac_starts[jid],value)
    if shock:
        for j in jobs:
            if j.job_id not in module.PINNED_CRANE:
                model.Add(starts[j.job_id] >= decision)
        for j in fac_jobs:
            if j.job_id not in module.PINNED_FAC:
                model.Add(fac_starts[j.job_id] >= decision)
    moves = make_moves(old, stations)
    index = {m.job:m for m in moves}
    jobs_by_id = {j.job_id:j for j in jobs}
    cast = defaultdict(list)
    for f in fac_jobs:
        if f.cast_note and f.kind == 'CAST':
            cast[f.station,f.cast_note].append(f)
    gaps = []
    for rows in cast.values():
        ordered = sorted(rows,key=lambda f:f.cast_seq)
        for a,b in zip(ordered,ordered[1:]):
            if b.cast_seq == a.cast_seq+1:
                if args.allow_cast_gaps:
                    gaps.append(fac_starts[b.job_id]-fac_ends[a.job_id])
                else:
                    model.Add(fac_starts[b.job_id] == fac_ends[a.job_id])
    if args.hard_deadlines:
        for j in jobs:
            model.Add(ends[j.job_id] <= j.deadline_min)
    if args.max_late:
        for j in jobs:
            model.Add(ends[j.job_id] <= j.deadline_min+args.max_late)
    if not args.relaxed:
        for job in jobs:
            move = index[job.job_id]
            if abs(move.x1-move.x0) > args.speed*move.duration:
                model.AddBoolOr([])
            for crane in job.crane_pool:
                rank = RANK[crane]
                choice = assigned[job.job_id,crane]
                lower,upper = MIN_POS+rank*args.gap,MAX_POS-(len(ORDER)-1-rank)*args.gap
                if min(move.x0,move.x1) < lower or max(move.x0,move.x1) > upper:
                    model.Add(choice == 0)
                earliest = initial_earliest(move,crane,INITIAL,args.gap,args.speed)
                if earliest:
                    model.Add(starts[job.job_id] >= earliest).OnlyEnforceIf(choice)
                for moment, state in snapshots.items():
                    bad = state_bad_runs(move,crane,moment,state,args.gap,args.speed)
                    if bad:
                        domain = module.cp_model.Domain.FromIntervals(allowed_ranges(bad,horizon))
                        model.AddLinearExpressionInDomain(starts[job.job_id],domain).OnlyEnforceIf(choice)
                if outage:
                    offsets = bad_runs(outage,move,RANK[outage.crane],rank,args.gap,args.speed)
                    bad = [[outage.start+left,outage.start+right] for left,right in offsets]
                    if bad:
                        domain = module.cp_model.Domain.FromIntervals(allowed_ranges(bad,horizon))
                        model.AddLinearExpressionInDomain(starts[job.job_id],domain).OnlyEnforceIf(choice)
    base_objective = W*(horizon+1)+R
    base_upper = (module.TARD_WEIGHT+2)*len(jobs)*horizon*(horizon+1)+horizon
    model.Minimize((base_upper+1)*sum(gaps)+base_objective)
    used = set()

    def cut(a,b,k,l):
        if a.job > b.job:
            a,b,k,l = b,a,l,k
        key = (a.job,b.job,k,l)
        if key in used:
            return
        bad = bad_runs(a,b,RANK[k],RANK[l],args.gap,args.speed)
        used.add(key)
        if not bad:
            return
        domain = module.cp_model.Domain.FromIntervals(allowed_ranges(bad,horizon))
        model.AddLinearExpressionInDomain(starts[b.job]-starts[a.job],domain).OnlyEnforceIf(
            assigned[a.job,k],assigned[b.job,l])

    if args.exhaustive and not args.relaxed:
        for a,b in combinations(moves,2):
            for k in jobs_by_id[a.job].crane_pool:
                for l in jobs_by_id[b.job].crane_pool:
                    cut(a,b,k,l)

    started = time.monotonic()
    attempts = []
    solved = False
    final_crane,final_fac,solution_moves = [],[],[]
    while time.monotonic()-started < args.time_limit:
        solver = module.cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = min(args.iteration_limit,args.time_limit-(time.monotonic()-started))
        solver.parameters.num_search_workers = args.workers
        solver.parameters.random_seed = 42
        if args.stop_first:
            solver.parameters.stop_after_first_solution = True
        status = solver.Solve(model)
        step = {'iteration':len(attempts)+1,'status':solver.StatusName(status),'secs':round(solver.WallTime(),3),
                'rail_pair_assignments_seen':len(used)}
        attempts.append(step)
        if status not in (module.cp_model.FEASIBLE,module.cp_model.OPTIMAL):
            print(step,flush=True)
            break
        step.update(solver_objective=solver.ObjectiveValue(), solver_lower_bound=solver.BestObjectiveBound())
        solution_moves = [replace(m,start=solver.Value(starts[m.job]),end=solver.Value(ends[m.job]),
                                  crane=next(k for k in jobs_by_id[m.job].crane_pool if solver.BooleanValue(assigned[m.job,k])))
                          for m in moves]
        violations = [(a,b) for a,b in relevant_pairs(solution_moves,(MIN_POS,MAX_POS),args.speed)
                      if pair_violation(a,b,RANK[a.crane],RANK[b.crane],args.gap,args.speed)[0] > EPS]
        step['pair_conflicts'] = len(violations)
        print(step,flush=True)
        if not violations or args.relaxed:
            solved = True
            break
        for a,b in violations:
            for k in jobs_by_id[a.job].crane_pool:
                for l in jobs_by_id[b.job].crane_pool:
                    cut(a,b,k,l)
        model.ClearHints()
        for m in solution_moves:
            model.AddHint(starts[m.job],m.start)
            for k in jobs_by_id[m.job].crane_pool:
                model.AddHint(assigned[m.job,k],int(m.crane==k))
    report = {'input_metrics':source_metrics,'attempts':attempts,'certified':False,
              'assumptions': {'gap_m':args.gap,'speed_m_per_min':args.speed,'rail_bounds_m':[MIN_POS,MAX_POS],
                              'initial_positions_m':INITIAL,'order':ORDER,'station_coordinates_m':stations,
                              'legacy_deadline_is_soft':not args.hard_deadlines,'max_late_limit_min':args.max_late,
                              'continuity_rule':('minimize total positive handoff gaps before W and makespan' if args.allow_cast_gaps else
                                                 'equality for consecutive cast_seq on each included campaign'),
                              'repair_scope':'fixed included heat routes, machine assignments and processing times',
                              'nonmodeled':'accepting-arm/buffer capacity, transfer-car positions, thermal dynamics, recovery beyond subset'}}
    if shock:
        baseline_crane = shift_tail(old,decision,shift_minutes)
        baseline_facility = shift_tail(old_fac,decision,shift_minutes)
        metrics = operating_metrics(baseline_crane,baseline_facility)
        shifted_moves = make_moves(baseline_crane,stations)
        if outage:
            shifted_moves.append(outage)
        issues = fixed_conflicts(shifted_moves,gap=args.gap,speed=args.speed)
        metrics['pair_conflicts'] = len(issues)
        if not issues:
            try:
                trajectory(shifted_moves,metrics['makespan_min'],args.gap,args.speed,snapshots=snapshots)
                metrics['rail_certified'] = True
            except AssertionError:
                metrics['rail_certified'] = False
        else:
            metrics['rail_certified'] = False
        write_csv(out/'tail_shift_crane.csv',baseline_crane)
        write_csv(out/'tail_shift_facility.csv',baseline_facility)
        report.update(shock=shock,tail_shift=metrics)
    if solved:
        source_rows = {r['job_id']:r for r in old}
        clock = lambda t: f'{t//60:02d}:{t%60:02d}'
        final_crane = [{**source_rows[m.job], 'crane':m.crane,'start_min':m.start,'end_min':m.end,
                        'start_clock':clock(m.start),'end_clock':clock(m.end)} for m in solution_moves]
        for r in old_fac:
            start,end = solver.Value(fac_starts[r['job_id']]),solver.Value(fac_ends[r['job_id']])
            final_fac.append({**r,'start_min':start,'end_min':end,'start_clock':clock(start),'end_clock':clock(end)})
        report['output_metrics'] = operating_metrics(final_crane,final_fac)
        report['team_objective_parts'] = {'W': solver.Value(W), 'makespan': solver.Value(R),
                                           'lexicographic_bound':solver.BestObjectiveBound()}
        write_csv(out/'schedule_crane.csv',final_crane)
        write_csv(out/'schedule_facility.csv',final_fac)
        issues = fixed_conflicts(solution_moves,gap=args.gap,speed=args.speed)
        report['pair_conflicts'] = len(issues)
        if issues:
            write_csv(out/'rail_conflicts.csv',issues)
        if not args.relaxed:
            assert not issues
            assert all(report['output_metrics'][field] == 0 for field in ('precedence_violations','facility_overlaps',
                       'same_crane_overlaps','cast_overlapping_minutes','eligibility_violations','early_release_violations','duration_violations'))
            assert args.allow_cast_gaps or report['output_metrics']['cast_nonzero_handoffs'] == 0
            occupied = [*solution_moves,outage] if outage else solution_moves
            assert not fixed_conflicts(occupied,gap=args.gap,speed=args.speed)
            knots,trajectory_metrics = trajectory(occupied,report['output_metrics']['makespan_min'],
                                                  args.gap,args.speed,snapshots=snapshots)
            if shock:
                # Positions at the decision instant are equal. Preserve the actually
                # dispatched prefix rather than using the anticipatory recomputation.
                assert all(abs(float(next(r for r in knots if r['time_min']==decision)[f'crane_{k}_m'])-shock['state_m'][k]) <= EPS for k in ORDER)
                knots = [r for r in nominal_path if int(r['time_min']) < decision] + [r for r in knots if r['time_min'] >= decision]
                trajectory_metrics['trajectory_knots'] = len(knots)
                movement = {k:0. for k in ORDER}
                min_clearance,max_speed = float('inf'),0.
                for row in knots:
                    min_clearance = min(min_clearance,*(float(row[f'crane_{b}_m'])-float(row[f'crane_{a}_m']) for a,b in zip(ORDER,ORDER[1:])))
                for a,b in zip(knots,knots[1:]):
                    duration = int(b['time_min'])-int(a['time_min'])
                    for k in ORDER:
                        distance = abs(float(b[f'crane_{k}_m'])-float(a[f'crane_{k}_m']))
                        movement[k] += distance
                        max_speed = max(max_speed,distance/duration)
                trajectory_metrics.update(min_clearance_m=round(min_clearance,6),max_speed_m_per_min=round(max_speed,6),
                                          movement_m={k:round(value,6) for k,value in movement.items()},
                                          movement_at_limit_equivalent_min=round(sum(movement.values())/args.speed,6))
                assert min_clearance >= args.gap-EPS and max_speed <= args.speed+EPS
            report['certified'] = True
            report.update(trajectory_metrics)
            write_csv(out/'trajectory_knots.csv',knots)
    (out/'repair_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=['audit','repair'])
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--heats',type=int,default=12,help='First N command IDs; zero for all available heats')
    ap.add_argument('--gap',type=int,default=GAP)
    ap.add_argument('--speed',type=int,default=SPEED)
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--time-limit',type=float,default=180)
    ap.add_argument('--iteration-limit',type=float,default=60)
    ap.add_argument('--exhaustive',action='store_true',help='Build all forbidden offsets before solving')
    ap.add_argument('--relaxed',action='store_true')
    ap.add_argument('--hard-deadlines',action='store_true')
    ap.add_argument('--max-late',type=int,default=0)
    ap.add_argument('--stop-first',action='store_true')
    ap.add_argument('--reference-repair',type=Path,help='Directory of an existing certified schedule for rolling repair')
    ap.add_argument('--hint-repair',type=Path,help='Use a previous output as hints without fixing times or assignments')
    ap.add_argument('--shock-job',default='4623256_01_BOF2LF')
    ap.add_argument('--delay',type=int,default=0)
    ap.add_argument('--decision-time',type=int)
    ap.add_argument('--allow-cast-gaps',action='store_true')
    ap.add_argument('--outage-crane',type=int,choices=ORDER)
    ap.add_argument('--outage-duration',type=int,default=0)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    result = audit(args.out,args.gap,args.speed) if args.mode=='audit' else repair(args,args.out)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__ == '__main__':
    main()

"""Independently reconstruct the B-sprint checks from the CSV and JSON exports."""
from __future__ import annotations

import ast
from collections import defaultdict
import csv
from fractions import Fraction
from itertools import combinations, pairwise
import json
from pathlib import Path
from statistics import mean, median


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEAM = ROOT / '00_inputs/team/results'
ORDER = (2, 4, 3, 5, 1)
EPS = Fraction(1, 500_000)


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def timeline(row):
    return int(row['start_min']), int(row['end_min'])


def check_schedule(moves, facilities):
    by_command = defaultdict(list)
    by_crane = defaultdict(list)
    by_station = defaultdict(list)
    by_cast = defaultdict(list)
    for row in moves:
        crane = int(row['crane'])
        assert crane in ast.literal_eval(row['crane_pool'])
        assert int(row['start_min']) >= int(row['ready_min'])
        by_crane[crane].append(row)
    for row in facilities:
        by_station[row['station']].append(row)
        if row['kind'] == 'CAST' and row['cast_note']:
            by_cast[row['station'], row['cast_note']].append(row)
    for row in moves + facilities:
        by_command[row['heat_id'], row['cmd_no']].append(row)
        start, end = timeline(row)
        assert end - start == int(row['duration_min']) > 0
    for key, rows in by_command.items():
        for earlier, later in pairwise(sorted(rows, key=lambda row: int(row['seq']))):
            assert int(earlier['end_min']) <= int(later['start_min']), key
    for category in (by_crane, by_station):
        for key, rows in category.items():
            for earlier, later in pairwise(sorted(rows, key=timeline)):
                assert int(earlier['end_min']) <= int(later['start_min']), key
    gaps = [int(b['start_min']) - int(a['end_min'])
            for group in by_cast.values()
            for a, b in pairwise(sorted(group, key=lambda row: int(row['cast_seq'])))
            if int(b['cast_seq']) == int(a['cast_seq']) + 1]
    return {
        'heats': len(by_command), 'crane_tasks': len(moves), 'facility_intervals': len(facilities),
        'consecutive_handoffs': len(gaps), 'nonzero_handoffs': sum(gap != 0 for gap in gaps),
        'total_positive_handoff_minutes': sum(gap for gap in gaps if gap > 0),
        'release_offset_minutes': sum(int(row['start_min']) - int(row['ready_min']) for row in moves),
        'late_task_count': sum(int(row['end_min']) > int(row['deadline_min']) for row in moves),
        'makespan_minute': max(int(row['end_min']) for row in moves + facilities),
    }


def verify_trajectory(directory):
    summary = load(directory / 'repair_summary.json')
    assumptions = summary['assumptions']
    assert tuple(assumptions['order']) == ORDER
    gap = Fraction(assumptions['gap_m'])
    speed = Fraction(assumptions['speed_m_per_min'])
    west, east = map(Fraction, assumptions['rail_bounds_m'])
    stations = {station: Fraction(x) for station, x in assumptions['station_coordinates_m'].items()}
    moves = csv_rows(directory / 'schedule_crane.csv')
    facilities = csv_rows(directory / 'schedule_facility.csv')
    schedule = check_schedule(moves, facilities)
    points = csv_rows(directory / 'trajectory_knots.csv')
    timeline = {int(row['time_min']): {crane: Fraction(row[f'crane_{crane}_m']) for crane in ORDER}
                for row in points}
    minutes = sorted(timeline)
    assert len(points) == len(timeline) and minutes[0] == 0 and minutes[-1] >= schedule['makespan_minute']
    assert timeline[0] == {int(crane): Fraction(x) for crane, x in assumptions['initial_positions_m'].items()}
    assert all(west <= x <= east for positions in timeline.values() for x in positions.values())
    clearance = min(positions[b] - positions[a] for positions in timeline.values() for a,b in pairwise(ORDER))
    peak_speed = max(abs(timeline[b][crane] - timeline[a][crane]) / (b-a)
                     for a, b in pairwise(minutes) for crane in ORDER)
    assert clearance + EPS >= gap
    assert peak_speed <= speed + EPS
    anchor_count = 0
    for job in moves:
        start, end = int(job['start_min']), int(job['end_min'])
        origin, destination = stations[job['origin']], stations[job['destination']]
        assert start in timeline and end in timeline
        for minute in minutes:
            if start <= minute <= end:
                expected = origin + (destination-origin)*Fraction(minute-start, end-start)
                assert abs(timeline[minute][int(job['crane'])] - expected) <= EPS, job['job_id']
                anchor_count += 1
    return {**schedule, 'knots': len(minutes), 'profile_anchor_checks': anchor_count,
            'min_clearance_m': round(float(clearance), 6), 'max_speed_m_per_min': round(float(peak_speed), 6)}


def verify_disruption(directory):
    summary = load(directory / 'repair_summary.json')
    shock = summary['shock']
    moment = int(shock['decision_min'])
    reference = ROOT / '04_code/repaired_5_exact'
    revised = {}
    for filename, frozen_field in [('schedule_crane.csv', 'frozen_crane_jobs'),
                                   ('schedule_facility.csv', 'frozen_facility_jobs')]:
        before = {row['job_id']: row for row in csv_rows(reference / filename)}
        after = {row['job_id']: row for row in csv_rows(directory / filename)}
        assert set(before) == set(after)
        revised[filename] = after
        frozen = 0
        for key, row in before.items():
            new_row = after[key]
            if int(row['start_min']) < moment:
                assert timeline(row) == timeline(new_row)
                assert row.get('crane') == new_row.get('crane')
                frozen += 1
            else:
                assert int(new_row['start_min']) >= moment
        assert frozen == shock[frozen_field]
    before_path = {int(row['time_min']): row for row in csv_rows(reference / 'trajectory_knots.csv')}
    after_path = {int(row['time_min']): row for row in csv_rows(directory / 'trajectory_knots.csv')}
    assert {t: row for t,row in before_path.items() if t < moment} == {t: row for t,row in after_path.items() if t < moment}
    assert all(Fraction(after_path[moment][f'crane_{crane}_m']) == Fraction(shock['state_m'][str(crane)])
               for crane in ORDER)
    revised_cranes = revised['schedule_crane.csv']
    if shock.get('type', 'release_delay') == 'stationary_crane_outage':
        restored = int(shock['restore_min'])
        crane = int(shock['crane'])
        assert moment in after_path and restored in after_path
        assert all(Fraction(row[f'crane_{crane}_m']) == Fraction(shock['state_m'][str(crane)])
                   for t,row in after_path.items() if moment <= t <= restored)
        assert all(end <= moment or start >= restored for start,end in
                   (timeline(row) for row in revised_cranes.values() if int(row['crane']) == crane))
    else:
        assert int(revised_cranes[shock['job']]['start_min']) >= shock['original_release_min']+shock['release_delay_min']
    shifted = csv_rows(directory / 'tail_shift_crane.csv')
    shift_metrics = check_schedule(shifted, csv_rows(directory / 'tail_shift_facility.csv'))
    settings = summary['assumptions']
    gap, speed = (Fraction(settings[key]) for key in ('gap_m', 'speed_m_per_min'))
    west,east = map(Fraction,settings['rail_bounds_m'])
    stations = {key: Fraction(value) for key,value in settings['station_coordinates_m'].items()}
    profiles = [(int(row['crane']), *timeline(row), stations[row['origin']], stations[row['destination']])
                for row in shifted]
    if shock.get('type') == 'stationary_crane_outage':
        position = Fraction(shock['state_m'][str(crane)])
        profiles.append((crane,moment,restored,position,position))
    historical = {t:{k:Fraction(row[f'crane_{k}_m']) for k in ORDER} for t,row in before_path.items() if t < moment}
    historical[moment] = {k:Fraction(shock['state_m'][str(k)]) for k in ORDER}
    event_times = set(historical) | {t for _,a,b,_,_ in profiles for t in (a,b)}
    anchors = [(ORDER.index(k),t,x) for t,positions in historical.items() for k,x in positions.items()]
    for k,start,end,x0,x1 in profiles:
        anchors.extend((ORDER.index(k),t,x0+(x1-x0)*Fraction(t-start,end-start))
                       for t in event_times if start <= t <= end)
    anchors = [(k,t,x-k*gap) for k,t,x in anchors]
    assert all(west-EPS <= x <= east-4*gap+EPS for _,_,x in anchors)
    assert all(x-y <= speed*abs(t-s)+EPS for k,t,x in anchors for l,s,y in anchors if k <= l)
    return {'shock': shock, 'repair': verify_trajectory(directory), 'raw_shift_temporal_metrics': shift_metrics,
            'shift_export_pair_issues': summary['tail_shift']['pair_conflicts'],
            'shift_rechecked_anchor_count': len(anchors)}


def archival_checks():
    moves = csv_rows(TEAM / 'schedule_crane.csv')
    facilities = csv_rows(TEAM / 'schedule_facility.csv')
    schedule = check_schedule(moves, facilities)
    bins = defaultdict(list)
    for row in moves:
        bins[int(row['start_min']),row['origin']].append((row['crane'],row['job_id'],'pickup'))
        bins[int(row['end_min']),row['destination']].append((row['crane'],row['job_id'],'drop'))
    collisions = [{'minute': minute, 'station': station, 'first': a, 'second': b}
                  for (minute,station), events in sorted(bins.items())
                  for a,b in combinations(events,2) if a[0] != b[0]]
    pickups = {row['heat_id']:row for row in csv_rows(TEAM / 'cast_delay.csv')}
    modeled_starts = {row['heat_id']: int(row['start_min']) for row in facilities if row['kind'] == 'CAST'}
    common = set(pickups).intersection(modeled_starts)
    plan = {key: int(pickups[key]['plan_min']) for key in common}
    delays = {
        'observed': [int(pickups[key]['actual_min']) - plan[key] for key in common],
        'relaxed': [modeled_starts[key] - plan[key] for key in common],
    }
    paired = {key: {'heats': len(values), 'positive_delays': sum(value > 0 for value in values),
                    'positive_minutes': sum(max(0, value) for value in values), 'median_signed_minutes': median(values)}
              for key, values in delays.items()}
    early = {key: {'early_by_30_or_more': sum(value <= -30 for value in values),
                   'max_advance_minutes': max(-value for value in values)}
             for key, values in delays.items()}
    draws = csv_rows(TEAM / 'scenario2_mc_samples.csv')
    cases = csv_rows(TEAM / 'scenario3_repair_matrix.csv')
    failures = [r for r in cases if r['kind'] == 'crane_fail']
    failure_means = {strategy: mean(float(r['d_wait']) for r in failures if r['strategy'] == strategy)
                     for strategy in {r['strategy'] for r in failures}}
    late_heats = len({row['heat_id'] for row in moves if int(row['end_min']) > int(row['deadline_min'])})
    return {**schedule, 'same_named_station_pairs': collisions,
            'same_named_station_distinct_job_ids': len({r[k][1] for r in collisions for k in ('first','second')}),
            'matched_starts': paired, 'matched_advances': early, 'heats_with_late_transport': late_heats,
            'mc_samples': len(draws), 'mc_samples_without_late_transport': sum(float(r['tard']) == 0 for r in draws),
            'disruption_rows': len(cases), 'unresolved_rows': sum(r['solved'] != 'True' for r in cases),
            'failure_relaxed_wait_changes': failure_means}


def verify_fixed_rail_margin(case, gap, speed):
    report = load(case / 'repair_summary.json')
    settings = report['assumptions']
    stations = {station: Fraction(x) for station,x in settings['station_coordinates_m'].items()}
    west,east = map(Fraction,settings['rail_bounds_m'])
    event_times = {0}
    profiles = []
    for row in csv_rows(case / 'schedule_crane.csv'):
        rank = ORDER.index(int(row['crane']))
        start,end = timeline(row)
        x0,x1 = stations[row['origin']], stations[row['destination']]
        if abs(x0-x1) > speed*(end-start):
            return False
        event_times.update((start,end))
        profiles.append((rank,start,end,x0,x1))
    anchors = [(rank,0,Fraction(settings['initial_positions_m'][str(k)])-rank*gap)
               for rank,k in enumerate(ORDER)]
    for rank,start,end,x0,x1 in profiles:
        anchors.extend((rank,t,x0+(x1-x0)*Fraction(t-start,end-start)-rank*gap)
                       for t in event_times if start <= t <= end)
    return (all(west <= x <= east-4*gap for _,_,x in anchors) and
            all(x-y <= speed*abs(t-s) for k,t,x in anchors for l,s,y in anchors if k <= l))


def main():
    code = ROOT / '04_code'
    directly_verified = {p.name: verify_trajectory(p) for p in sorted(code.iterdir())
                         if p.is_dir() and p.name.startswith('repaired_') and (p / 'trajectory_knots.csv').is_file()}
    relaxed = {p.name: check_schedule(csv_rows(p / 'schedule_crane.csv'), csv_rows(p / 'schedule_facility.csv'))
               for p in sorted(code.iterdir()) if p.is_dir() and p.name.startswith('relaxed_')
               and (p / 'schedule_crane.csv').is_file()}
    disruptions = {p.name: verify_disruption(p) for p in sorted(code.iterdir())
                   if p.is_dir() and p.name.startswith(('outage_', 'shock_'))
                   and (p / 'trajectory_knots.csv').is_file()}
    margin = {f'{gap}m_{speed}m_min': verify_fixed_rail_margin(code/'repaired_20',gap,speed)
              for gap,speed in ((5,50),(5,55),(5,60),(6,60))}
    assert margin == {'5m_50m_min':False,'5m_55m_min':True,'5m_60m_min':True,'6m_60m_min':False}
    report = {'archived': archival_checks(), 'directly_verified': directly_verified, 'fixed_schedule_20_heat_margin':margin,
              'local_relaxations': relaxed, 'disruption_checks': disruptions}
    (HERE / 'independent_checks.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

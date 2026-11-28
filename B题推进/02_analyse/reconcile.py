"""Reconcile the supplied B runs and compare casting starts on common heat IDs."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
import csv
import json

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE.parent / '00_inputs/team/results'
PRIMARY = ('BOF2LF', 'BOF2RH', 'LF2RH', 'LF2CC', 'RH2CC', 'CC2SLAG')


def read_csv(name):
    with (SNAPSHOT / name).open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def read_json(name):
    return json.loads((SNAPSHOT / name).read_text(encoding='utf-8-sig'))


def cast_metrics(values):
    return dict(n=len(values), late=sum(v > 0 for v in values),
                positive_delay_minutes=sum(max(0, v) for v in values), signed_median_minutes=median(values))


def quantile(values, q):
    values = sorted(values)
    position = (len(values)-1)*q
    low = int(position)
    high = min(low+1, len(values)-1)
    return values[low] + (position-low)*(values[high]-values[low])


def main():
    crane = read_csv('schedule_crane.csv')
    facility = read_csv('schedule_facility.csv')
    cast = {r['heat_id']: r for r in facility if r['kind'] == 'CAST'}
    observed = {r['heat_id']: r for r in read_csv('cast_delay.csv')}
    actual_segments = read_json('baseline_summary.json')['per_segment_B']
    formal = read_json('summary_optimal_75heats_det60.json')
    earlier = read_json('summary_earlier_75heats_120s.json')
    common = sorted(cast.keys() & observed.keys())
    assert len(crane) == 392 and len(facility) == 317 and len(cast) == 75 and len(observed) == 67
    assert len(common) == 66

    late_comparison = []
    for heat_id in common:
        measured, planned = observed[heat_id], cast[heat_id]
        anchor = int(measured['plan_min'])
        late_comparison.append(dict(heat_id=heat_id, caster=planned['station'], plan_start_min=anchor,
                                    observed_start_min=int(measured['actual_min']),
                                    relaxed_start_min=int(planned['start_min']),
                                    observed_deviation_min=int(measured['actual_min'])-anchor,
                                    relaxed_deviation_min=int(planned['start_min'])-anchor))
    out_csv = HERE / 'matched_cast_start.csv'
    with out_csv.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(late_comparison[0]))
        writer.writeheader()
        writer.writerows(late_comparison)

    model_wait = defaultdict(list)
    late_transport = []
    crane_load = defaultdict(lambda: {'jobs': 0, 'occupied_min': 0})
    for row in crane:
        start, end, ready, deadline = (int(row[k]) for k in ('start_min', 'end_min', 'ready_min', 'deadline_min'))
        model_wait[row['segment']].append(start-ready)
        crane_load[row['crane']]['jobs'] += 1
        crane_load[row['crane']]['occupied_min'] += end-start
        if end > deadline:
            late_transport.append((row['heat_id'], end-deadline))
    assert sum(sum(x) for x in model_wait.values()) == formal['objective_parts']['W_wait_min']
    assert len(late_transport) == formal['objective_parts']['late_jobs']
    segment_comparison = {segment: {'observed_n': actual_segments[segment]['n'],
                                    'observed_wait_min': actual_segments[segment]['total'],
                                    'relaxed_n': len(model_wait[segment]),
                                    'relaxed_wait_min': sum(model_wait[segment])}
                          for segment in PRIMARY}
    total = {key: sum(value[key] for value in segment_comparison.values())
             for key in next(iter(segment_comparison.values()))}
    mc = read_csv('scenario2_mc_samples.csv')
    repair = read_csv('scenario3_repair_matrix.csv')
    groups = defaultdict(dict)
    for row in repair:
        key = (row['kind'], row['t0'], row['params'])
        groups[key][row['strategy']] = row
    assert len(groups) == 24 and all(len(rows) == 3 for rows in groups.values())
    case_summary = {}
    for kind in sorted({key[0] for key in groups}):
        within = [rows for key, rows in groups.items() if key[0] == kind]
        common_solved = [rows for rows in within if all(row['solved'] == 'True' for row in rows.values())]
        case_summary[kind] = {'num_cases': len(within), 'matched_solved_cases': len(common_solved),
                              'strategies': {strategy: {
                                  'mean_delta_wait_min': mean(float(rows[strategy]['d_wait']) for rows in common_solved),
                                  'median_delta_wait_min': median(float(rows[strategy]['d_wait']) for rows in common_solved),
                                  'mean_delta_late_transport_min': mean(float(rows[strategy]['d_tard']) for rows in common_solved),
                                  'median_solver_seconds': median(float(rows[strategy]['seconds']) for rows in common_solved),
                              } for strategy in within[0]}}
    cast_gaps = []
    cast_groups = defaultdict(list)
    for event in cast.values():
        cast_groups[event['station'], event['cast_note']].append(event)
    for (station, cast_id), events in cast_groups.items():
        events.sort(key=lambda row: int(row['cast_seq']))
        for a, b in zip(events, events[1:]):
            cast_gaps.append(dict(station=station, cast_id=cast_id, first_heat=a['heat_id'], second_heat=b['heat_id'],
                                  end_min=int(a['end_min']), next_start_min=int(b['start_min']),
                                  gap_min=int(b['start_min'])-int(a['end_min'])))
    report = {
        'cast_matched': {key: cast_metrics([r[f'{key}_deviation_min'] for r in late_comparison])
                         for key in ['observed', 'relaxed']},
        'cast_distinct_heat_counts': {'actual': len(observed), 'relaxed': len(cast)},
        'transport_deadlines': {'late_jobs': len(late_transport), 'distinct_heats_with_late_jobs': len({h for h, _ in late_transport}),
                                'total_tardiness_minutes': sum(d for _, d in late_transport)},
        'same_cast_relaxed_gaps': {'pairs': len(cast_gaps), 'max_min': max(r['gap_min'] for r in cast_gaps),
                                   'positive_count': sum(r['gap_min'] > 0 for r in cast_gaps),
                                   'negative_count': sum(r['gap_min'] < 0 for r in cast_gaps),
                                   'positive_gaps': [r for r in cast_gaps if r['gap_min'] > 0]},
        'snapshot_objectives': {'det60': formal['objective_parts'], 'earlier': earlier['objective_parts'],
                                'equal_W': formal['W_star'] == earlier['W_star'], 'det60_W': formal['W_star'],
                                'det60_corridor_diagnostics': formal['corridor_conflicts']},
        'main_line_wait': {'by_segment': segment_comparison, 'total': total},
        'relaxed_crane_load': crane_load,
        'stochastic_archived': {'records': len(mc), 'status_counts': Counter(r['status'] for r in mc),
                                'transport_tardiness_zero_n': sum(float(r['tard']) == 0 for r in mc),
                                'mean_wait_min': mean(float(r['wait']) for r in mc),
                                'p90_wait_min': quantile([float(r['wait']) for r in mc], .9),
                                'median_weighted_W': median(float(r['W']) for r in mc),
                                'p90_weighted_W': quantile([float(r['W']) for r in mc], .9)},
        'disruption_archived': {'rows': len(repair), 'cases': len(groups), 'paired_solved': case_summary,
                                'failed': [r for r in repair if r['solved'] != 'True']},
    }
    (HERE / 'evidence.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('main_line_wait', 'same_cast_relaxed_gaps')}, indent=2))


if __name__ == '__main__':
    main()

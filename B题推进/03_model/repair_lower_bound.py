"""Derive a lower bound on changed jobs from disjoint incompatible event anchors."""

from argparse import ArgumentParser
import ast
from collections import defaultdict
import csv
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path
from zipfile import ZipFile


@dataclass(frozen=True)
class Anchor:
    job: str
    crane: int
    time: int
    station: str
    event: str


def load_inputs(archive):
    with ZipFile(archive) as source:
        csv_path = '总/results/schedule_crane.csv'
        source_path = '总/code/code_01_ladle_scheduling_solver_v3.py'
        schedule = list(csv.DictReader(source.read(csv_path).decode('utf-8-sig').splitlines()))
        tree = ast.parse(source.read(source_path).decode('utf-8-sig'))
    station_x = next(ast.literal_eval(n.value) for n in tree.body
                     if isinstance(n, ast.AnnAssign) and n.target.id == 'STATION_M')
    anchors = []
    for row in schedule:
        for event, station_field, time_field in (
                ('pickup', 'origin', 'start_min'), ('dropoff', 'destination', 'end_min')):
            anchors.append(Anchor(row['job_id'], int(row['crane']), int(row[time_field]),
                                  row[station_field], event))
    return station_x, anchors


def mutually_disjoint(witnesses):
    chosen, used = [], set()
    for severity, a, b in witnesses:
        if a.job in used or b.job in used:
            continue
        chosen.append({'jobs': [vars(a), vars(b)], 'deficit_m_or_null': severity})
        used.update((a.job, b.job))
    return chosen


def run(archive, order, speed, gap):
    positions, anchors = load_inputs(archive)
    rank = {crane: i for i, crane in enumerate(order)}
    exact_station = []
    schematic = {}
    for a, b in combinations(anchors, 2):
        # Within-job travel and individual task health are audited separately.
        if a.job == b.job:
            continue
        if a.crane != b.crane and a.station == b.station and a.time == b.time:
            exact_station.append((None, a, b))
        if rank[a.crane] > rank[b.crane]:
            a, b = b, a
        observed_difference = positions[a.station] - positions[b.station]
        if a.crane == b.crane:
            observed_difference = abs(observed_difference)
        deficit = observed_difference + (rank[b.crane] - rank[a.crane]) * gap
        deficit -= speed * abs(a.time - b.time)
        if deficit > 1e-9:
            key = tuple(sorted((a.job, b.job)))
            if key not in schematic or schematic[key][0] < deficit:
                schematic[key] = (deficit, a, b)
    geometry_agnostic_matching = mutually_disjoint(exact_station)
    ranked = sorted(schematic.values(), key=lambda item: (-item[0], item[1].job, item[2].job))
    # Several deterministic greedy orderings strengthen the bound. Every list
    # remains a matching, irrespective of whether any of them is maximum.
    neighbors = defaultdict(set)
    for a, b in schematic:
        neighbors[a].add(b)
        neighbors[b].add(a)
    low_degree_first = sorted(ranked, key=lambda item: (
        len(neighbors[item[1].job]) + len(neighbors[item[2].job]), -item[0], item[1].job, item[2].job))
    schematic_matching = max(map(mutually_disjoint, (ranked, low_degree_first)), key=len)
    return {
        'schedule_jobs': len({a.job for a in anchors}), 'event_anchors': len(anchors),
        'scope': 'Fixed incumbent. A changed job changes its crane or at least one event time/location.',
        'common_speed_m_min': speed, 'gap_m': gap, 'physical_order_according_to_team_v3': order,
        'station_coordinates_schematic': positions,
        'same_time_named_station_pairs': len(exact_station),
        'same_named_station_requires_one_common_coordinate': True,
        'job_changes_lower_bound_under_point_station_mapping': len(geometry_agnostic_matching),
        'point_station_witness_matching': geometry_agnostic_matching,
        'conflicting_job_pairs_under_schematic_geometry': len(schematic),
        'job_changes_lower_bound_under_schematic_geometry': len(schematic_matching),
        'schematic_witness_matching': schematic_matching,
    }


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--speed', type=float, default=60.0)
    parser.add_argument('--gap', type=float, default=5.0)
    args = parser.parse_args()
    if args.speed <= 0 or args.gap <= 0:
        parser.error('speed and safety gap must be positive')
    print(json.dumps(run(args.archive, (2, 4, 3, 5, 1), args.speed, args.gap), ensure_ascii=False, indent=2))

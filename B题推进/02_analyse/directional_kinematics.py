"""Evaluate direction-aware speed profiles on the supplied 392-task benchmark."""
from collections import Counter
from csv import DictReader, DictWriter
from functools import lru_cache
from math import isclose, sqrt
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE.parent / '00_inputs/team/results'
GEARS = (30, 60, 90, 120)
ACCEL = 0.10
BRAKE = 0.15
ZONE_SPEED = 30 / 60


@lru_cache(maxsize=None)
def time_seconds(origin, destination, gear, zones=()):
    """Piecewise-constant speed caps with exact zone breakpoints and rest at both ends."""
    if origin == destination:
        return 0.
    left, right = sorted((origin, destination))
    internal = {x for zone in zones for x in zone if left < x < right}
    points = sorted({left, right, *internal}, reverse=origin > destination)
    lengths = [abs(y-x) for x, y in zip(points, points[1:])]
    limit = gear/60
    caps = [min(limit, ZONE_SPEED) if any(a < (x+y)/2 < b for a,b in zones) else limit
            for x, y in zip(points, points[1:])]
    node_caps = [0., *(min(a, b) for a,b in zip(caps, caps[1:])), 0.]
    forward = [0.]
    for length, cap in zip(lengths, node_caps[1:]):
        forward.append(min(cap, sqrt(forward[-1]**2 + 2*ACCEL*length)))
    backward = [0.]
    for length, cap in zip(reversed(lengths), reversed(node_caps[:-1])):
        backward.append(min(cap, sqrt(backward[-1]**2 + 2*BRAKE*length)))
    speeds = [min(a,b) for a,b in zip(forward, reversed(backward))]
    total = 0.
    for length, cap, v0, v1 in zip(lengths, caps, speeds, speeds[1:]):
        peak = min(cap, sqrt((2*ACCEL*BRAKE*length + BRAKE*v0**2 + ACCEL*v1**2)/(ACCEL+BRAKE)))
        accel_distance = (peak**2-v0**2)/(2*ACCEL)
        brake_distance = (peak**2-v1**2)/(2*BRAKE)
        cruise_distance = max(0., length-accel_distance-brake_distance)
        total += (peak-v0)/ACCEL + cruise_distance/peak + (peak-v1)/BRAKE
    return total


def main():
    team = json.loads((SNAPSHOT / 'summary_optimal_75heats_det60.json').read_text(encoding='utf-8'))
    coordinates = team['station_coordinates_m']
    zones = tuple(sorted((x-3, x+3) for name,x in coordinates.items()
                  if name.startswith(('LF', 'RH', 'CC', 'SLAG', 'REPAIR'))))
    with (SNAPSHOT / 'schedule_crane.csv').open(encoding='utf-8-sig', newline='') as file:
        moves = list(DictReader(file))
    assert len(moves) == 392
    assert time_seconds(0, 0, 60, zones) == 0
    assert isclose(time_seconds(10, 10.5, 60), time_seconds(10.5, 10, 60))
    assert 0 < time_seconds(10, 10.5, 60) < 10
    gear_results = []
    detailed = []
    for gear in GEARS:
        edge_cases = Counter()
        for move in moves:
            x0, x1 = (coordinates[move[key]] for key in ('origin', 'destination'))
            no_zone = time_seconds(x0, x1, gear)
            capped = time_seconds(x0, x1, gear, zones)
            again = time_seconds(x1, x0, gear, zones)
            assert capped >= no_zone - 1e-8
            edge_cases['travel_longer_than_job'] += capped > 60*int(move['duration_min']) + 1e-8
            edge_cases['directional_asymmetry'] += abs(capped-again) > .1
            detailed.append(dict(job_id=move['job_id'], gear_m_min=gear, origin=move['origin'],
                                 destination=move['destination'], distance_m=abs(x1-x0),
                                 direction='east' if x1>x0 else 'west' if x1<x0 else 'none',
                                 time_capped_sec=capped, time_uncapped_sec=no_zone,
                                 team_job_length_sec=60*int(move['duration_min'])))
        data = detailed[-len(moves):]
        gear_results.append(dict(gear_m_min=gear, travel_minutes=sum(r['time_capped_sec'] for r in data)/60,
                                 uncapped_minutes=sum(r['time_uncapped_sec'] for r in data)/60,
                                 longest_travel_min=max(r['time_capped_sec'] for r in data)/60,
                                 travel_longer_than_job=edge_cases['travel_longer_than_job'],
                                 direction_asymmetric_jobs=edge_cases['directional_asymmetry']))
    assert all(a['travel_minutes'] >= b['travel_minutes'] - 1e-8
               for a,b in zip(gear_results, gear_results[1:]))
    with (HERE / 'directional_travel.csv').open('w', encoding='utf-8', newline='') as file:
        writer = DictWriter(file, fieldnames=list(detailed[0]))
        writer.writeheader()
        writer.writerows(detailed)
    report = dict(jobs=len(moves), zones=len(zones), accel_m_per_s2=ACCEL, decel_m_per_s2=BRAKE,
                  cap_m_per_min=60*ZONE_SPEED, zone_halfwidth_m=3, gear_results=gear_results,
                  constant_60_reference_minutes=sum(abs(coordinates[r['origin']]-coordinates[r['destination']])
                                                    for r in moves)/60)
    (HERE / 'directional_travel.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()

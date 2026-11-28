"""Construct an independent 1 m/s-or-parked certificate for the repaired 12-heat case."""
from csv import DictWriter
from fractions import Fraction
from itertools import pairwise
from math import floor

from check_evidence import HERE, ORDER, ROOT, csv_rows, load, verify_trajectory


def main():
    case = ROOT / '04_code/repaired_12'
    verify_trajectory(case)
    brief = load(case / 'repair_summary.json')
    settings = brief['assumptions']
    assert settings['gap_m'] == 5 and settings['speed_m_per_min'] == 60
    moves = csv_rows(case / 'schedule_crane.csv')
    stations = settings['station_coordinates_m']
    max_denominator = max(int(row['duration_min']) for row in moves)

    # Crane positions at original knots arise from integral endpoints, integral
    # speed cones and one direct loaded interpolation with integer duration.
    # Recover those rational ordinates from the six-place CSV export and check
    # all relevant conditions exactly before taking the integer floor.
    original = csv_rows(case / 'trajectory_knots.csv')
    knots = []
    by_second = {}
    for row in original:
        second = int(row['time_min']) * 60
        positions = []
        for crane in ORDER:
            exported = Fraction(row[f'crane_{crane}_m'])
            exact = exported.limit_denominator(max_denominator)
            assert abs(exported - exact) <= Fraction(1, 2_000_000)
            positions.append(exact)
        assert all(b-a >= 5 for a,b in pairwise(positions))
        knots.append((second, positions))
        by_second[second] = positions

    for row in moves:
        start, end = (int(row[field])*60 for field in ('start_min','end_min'))
        rank = ORDER.index(int(row['crane']))
        origin, destination = (stations[row[field]] for field in ('origin','destination'))
        for time, positions in knots:
            if start <= time <= end:
                assert positions[rank] == origin+(destination-origin)*Fraction(time-start,end-start)

    samples = []
    for (first, x), (last, y) in pairwise(knots):
        interval = last-first
        rates = [(b-a)/interval for a,b in zip(x,y)]
        assert all(abs(rate) <= 1 for rate in rates)
        for t in range(interval):
            samples.append(tuple(floor(a+rate*t) for a,rate in zip(x,rates)))
    samples.append(tuple(map(floor, knots[-1][1])))

    west,east = settings['rail_bounds_m']
    assert len(samples) == knots[-1][0]+1
    assert all(west <= x <= east for row in samples for x in row)
    min_gap = min(b-a for row in samples for a,b in pairwise(row))
    speed_values = {abs(b-a) for first,last in pairwise(samples) for a,b in zip(first,last)}
    assert min_gap >= 5 and speed_values == {0,1}
    assert samples[0] == tuple(settings['initial_positions_m'][str(k)] for k in ORDER)

    loaded_pauses = 0
    crane_task_seconds_stopped = 0
    for row in moves:
        rank = ORDER.index(int(row['crane']))
        start,end = (int(row[field])*60 for field in ('start_min','end_min'))
        origin,destination = (stations[row[field]] for field in ('origin','destination'))
        trace = [samples[t][rank] for t in range(start,end+1)]
        assert trace[0] == origin and trace[-1] == destination
        direction = 1 if destination >= origin else -1
        assert all(direction*(b-a) >= 0 for a,b in pairwise(trace))
        stopped = sum(a == b for a,b in pairwise(trace))
        crane_task_seconds_stopped += stopped
        loaded_pauses += stopped > 0 and origin != destination

    fields = ['time_second', *(f'crane_{k}_m' for k in ORDER)]
    with (HERE / 'rated_speed_trajectory_12.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(dict(zip(fields,(second,*row))) for second,row in enumerate(samples))
    print(f'{len(samples)} one-second position rows, minimum adjacent gap {min_gap} m, speeds {sorted(speed_values)} m/s.')
    print(f'{len(moves)} transfer endpoint pairs preserved, {loaded_pauses} moving task intervals include stationary seconds.')
    print(f'{crane_task_seconds_stopped} stationary crane-seconds within the prescribed task intervals.')
    print('Linear interpolation preserves each gap and keeps the speed at 1 m/s or zero. Between-step speed switching is instantaneous.')
    print('The witness allows stopping inside an occupied transfer interval. It does not certify an uninterrupted lift-and-run without stops.')


if __name__ == '__main__':
    main()

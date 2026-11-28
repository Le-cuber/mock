"""Minimize total longitudinal path length for each fixed feasible timetable."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

from rail import DEPENDENCIES, HERE, read_csv, write_csv

if DEPENDENCIES.is_dir():
    sys.path.insert(0, str(DEPENDENCIES))
from ortools.linear_solver import pywraplp


def solve(schedule, out):
    report = json.loads((schedule/'repair_summary.json').read_text(encoding='utf-8'))
    assert report['certified'] and 'shock' not in report, 'This runner expects a nominal rail-feasible schedule'
    params = report['assumptions']
    order = params['order']
    low,high = params['rail_bounds_m']
    gap,speed = params['gap_m'],params['speed_m_per_min']
    named_positions = params['station_coordinates_m']
    original = read_csv(schedule/'trajectory_knots.csv')
    times = [int(row['time_min']) for row in original]
    source = read_csv(schedule/'schedule_crane.csv')

    model = pywraplp.Solver.CreateSolver('GLOP')
    x = {(k,t):model.NumVar(low,high,f'x{k}_{t}') for k in order for t in times}
    index = {t:i for i,t in enumerate(times)}
    lengths = {(k,i):model.NumVar(0,speed*(t1-t0),f'd{k}_{i}')
               for k in order for i,(t0,t1) in enumerate(zip(times,times[1:]))}

    for k in order:
        model.Add(x[k,0] == params['initial_positions_m'][str(k)])
        for i,(t0,t1) in enumerate(zip(times,times[1:])):
            model.Add(lengths[k,i] >= x[k,t1]-x[k,t0])
            model.Add(lengths[k,i] >= x[k,t0]-x[k,t1])
    for t in times:
        for k,l in zip(order,order[1:]):
            model.Add(x[l,t]-x[k,t] >= gap)
    for task in source:
        k = int(task['crane'])
        t0,t1 = int(task['start_min']),int(task['end_min'])
        p0,p1 = named_positions[task['origin']],named_positions[task['destination']]
        for t in times[index[t0]:index[t1]+1]:
            model.Add(x[k,t] == p0+(p1-p0)*(t-t0)/(t1-t0))
    model.Minimize(model.Sum(lengths.values()))
    status = model.Solve()
    if status != pywraplp.Solver.OPTIMAL or not model.VerifySolution(1e-7,True):
        raise RuntimeError('Unable to verify an optimal longitudinal motion path')
    optimized = {k:[x[k,t].solution_value() for t in times] for k in order}
    original_movement, optimized_movement = {}, {}
    for k in order:
        old = [float(row[f'crane_{k}_m']) for row in original]
        new = optimized[k]
        original_movement[k] = sum(abs(b-a) for a,b in zip(old,old[1:]))
        optimized_movement[k] = sum(abs(b-a) for a,b in zip(new,new[1:]))
    new_total = sum(optimized_movement.values())
    assert abs(new_total-model.Objective().Value()) <= 1e-7
    out.mkdir(parents=True,exist_ok=True)
    write_csv(out/'trajectory_knots.csv',
              [{'time_min':t,**{f'crane_{k}_m':round(optimized[k][i],6) for k in order}} for i,t in enumerate(times)])
    result = {'schedule':schedule.name,'optimization_status':'OPTIMAL',
              'criterion':'longitudinal distance with all loaded schedules unchanged; common piecewise-linear knot interpolation',
              'original_distance_by_crane_m':original_movement,'min_distance_by_crane_m':optimized_movement,
              'original_total_m':round(sum(original_movement.values()),6),'minimum_total_m':round(new_total,6),
              'movement_equivalent_at_speed_limit_min':round(new_total/speed,6)}
    (out/'minimum_motion.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--schedule',type=Path,default=HERE/'repaired_20')
    ap.add_argument('--out',type=Path,default=HERE/'motion_20')
    args = ap.parse_args()
    solve(args.schedule,args.out)

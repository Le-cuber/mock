"""Stress-test the exact same certified schedules against tighter rail assumptions."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import csv
import json
import sys

HERE = Path(__file__).resolve().parent
CODE = HERE.parent / '04_code'
GAPS = (2,3,4,5,6,7,8,10)
SPEEDS = (45,50,55,60,65,70,75)


def main():
    spec = spec_from_file_location('b_rail_margin', CODE/'rail.py')
    rail = module_from_spec(spec)
    sys.modules[spec.name] = rail
    spec.loader.exec_module(rail)
    results = []
    for name in ('repaired_5_exact','repaired_12','repaired_20','repaired_30'):
        folder = CODE/name
        if not (folder/'trajectory_knots.csv').exists():
            continue
        record = json.loads((folder/'repair_summary.json').read_text(encoding='utf-8'))
        if not record.get('certified'):
            continue
        config = record['assumptions']
        cranes = rail.read_csv(folder/'schedule_crane.csv')
        moves = rail.make_moves(cranes, config['station_coordinates_m'])
        end = record['output_metrics']['makespan_min']
        init = {int(k):x for k,x in config['initial_positions_m'].items()}
        bounds = tuple(config['rail_bounds_m'])
        for gap in GAPS:
            for speed in SPEEDS:
                reasons = rail.fixed_conflicts(moves, gap=gap,speed=speed,positions=bounds)
                witness = ''
                if reasons:
                    witness = reasons[0]['kind']
                else:
                    try:
                        rail.trajectory(moves,end,gap=gap,speed=speed,positions=bounds,initial=init)
                    except AssertionError as error:
                        witness = str(error)
                results.append(dict(heats=record['output_metrics']['heat_count'],gap_m=gap,speed_m_per_min=speed,
                                    fixed_schedule_feasible=not witness,first_failure=witness))
    with (HERE/'rail_margin.csv').open('w', encoding='utf-8',newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    report = {}
    for n in sorted({r['heats'] for r in results}):
        within = [r for r in results if r['heats']==n and r['fixed_schedule_feasible']]
        assert any(r['gap_m']==5 and r['speed_m_per_min']==60 for r in within)
        report[n] = dict(min_tested_speed_at_5m=min(r['speed_m_per_min'] for r in within if r['gap_m']==5),
                         max_tested_gap_at_60=max(r['gap_m'] for r in within if r['speed_m_per_min']==60),
                         num_passing=len(within),num_tested=len(GAPS)*len(SPEEDS))
    (HERE/'rail_margin.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()

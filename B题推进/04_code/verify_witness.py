"""Verify published trajectory CSVs directly, without using cone construction."""
from bisect import bisect_left
import csv
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
EPS = 2e-6


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as file:
        return list(csv.DictReader(file))


def verify(folder, nominal=None):
    with (folder/'repair_summary.json').open(encoding='utf-8') as stream:
        report = json.load(stream)
    assert report['certified'], f'No solved witness at {folder}'
    a = report['assumptions']
    order, gap, speed = a['order'],a['gap_m'],a['speed_m_per_min']
    low,high = a['rail_bounds_m']
    config = a['station_coordinates_m']
    trajectory = rows(folder/'trajectory_knots.csv')
    times = [int(row['time_min']) for row in trajectory]
    coordinates = {k:[float(row[f'crane_{k}_m']) for row in trajectory] for k in order}
    assert times[0] == 0 and times[-1] == report['output_metrics']['makespan_min']
    assert all(b > a for a,b in zip(times,times[1:]))
    assert all(low-EPS <= x <= high+EPS for seq in coordinates.values() for x in seq)
    assert all(abs(coordinates[k][0]-a['initial_positions_m'][str(k)]) <= EPS for k in order)

    def interpolate(t, k):
        index = bisect_left(times,t)
        if times[index]==t:
            return coordinates[k][index]
        left,right = times[index-1],times[index]
        first,last = coordinates[k][index-1],coordinates[k][index]
        return first+(last-first)*(t-left)/(right-left)

    gaps = [b-a for left,right in zip(order,order[1:]) for a,b in zip(coordinates[left],coordinates[right])]
    speeds = [abs(b-a)/(t1-t0) for seq in coordinates.values() for a,b,t0,t1 in zip(seq,seq[1:],times,times[1:])]
    assert min(gaps) >= gap-EPS and max(speeds) <= speed+EPS
    crane = rows(folder/'schedule_crane.csv')
    for job in crane:
        k = int(job['crane'])
        start,end = int(job['start_min']),int(job['end_min'])
        assert start in times and end in times
        x0,x1 = config[job['origin']],config[job['destination']]
        for t in times[bisect_left(times,start):bisect_left(times,end)+1]:
            expected = x0+(x1-x0)*(t-start)/(end-start)
            assert abs(interpolate(t,k)-expected) <= EPS, (job['job_id'],t)

    if nominal:
        nominal_rows = rows(nominal/'trajectory_knots.csv')
        decision = report['shock']['decision_min']
        prior = [r for r in nominal_rows if int(r['time_min']) < decision]
        assert prior == [r for r in trajectory if int(r['time_min']) < decision]
        for k,x in report['shock']['state_m'].items():
            assert abs(interpolate(decision,int(k))-x) <= EPS
        if report['shock'].get('type')=='stationary_crane_outage':
            k = report['shock']['crane']
            restore = report['shock']['restore_min']
            assert restore in times
            expected = report['shock']['state_m'][str(k)]
            assert all(abs(interpolate(t,k)-expected) <= EPS for t in times if decision <= t <= restore)
            assert not any(int(r['crane'])==k and int(r['start_min']) < restore and int(r['end_min']) > decision
                           for r in crane)
        for file,keys in [('schedule_crane.csv',('crane','start_min','end_min')),
                          ('schedule_facility.csv',('start_min','end_min'))]:
            before = rows(nominal/file)
            after = {r['job_id']:r for r in rows(folder/file)}
            for row in before:
                if int(row['start_min']) < decision:
                    assert tuple(row[key] for key in keys) == tuple(after[row['job_id']][key] for key in keys)
    return {'status':'PASS','transfer_profiles':len(crane),'knots':len(times),'minimum_gap_m':round(min(gaps),6),
            'maximum_speed_m_per_min':round(max(speeds),6),'frozen_prefix_checked':bool(nominal)}


if __name__ == '__main__':
    verdict = {}
    folders = sorted(p for p in HERE.iterdir() if (p/'trajectory_knots.csv').is_file() and (p/'repair_summary.json').is_file())
    for folder in folders:
        reference = HERE/'repaired_5_exact' if folder.name.startswith(('shock_','outage_')) else None
        verdict[folder.name] = verify(folder, reference)
    path = HERE/'verification.json'
    path.write_text(json.dumps(verdict,indent=2),encoding='utf-8')
    print(path)

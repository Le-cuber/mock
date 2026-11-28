"""Render the empirical and archived-comparison figures for the B draft."""
from csv import DictReader
from collections import Counter
from pathlib import Path
import json
import os
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / '.deps'))
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.mplconfig'))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, ScalarFormatter


INK = '#182931'
MUTED = '#536571'
TEAL = '#076c68'
ORANGE = '#aa542e'
BLUE = '#456689'
GRID = '#d9e2e6'
FILL = '#eef5f4'
TEAM = ROOT / '00_inputs/team/results'
OUT = HERE / 'figures'

plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10.5, 'axes.titleweight':'bold',
                     'axes.labelcolor':INK, 'text.color':INK, 'xtick.color':MUTED, 'ytick.color':MUTED,
                     'axes.spines.top':False, 'axes.spines.right':False, 'axes.edgecolor':GRID,
                     'grid.color':GRID, 'grid.linewidth':.65, 'legend.frameon':False,
                     'pdf.fonttype':42, 'text.usetex':False, 'figure.facecolor':'white'})


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(DictReader(file))


def output(fig, name):
    for ext in ('png', 'pdf'):
        fig.savefig(OUT / f'{name}.{ext}', dpi=240, bbox_inches='tight', pad_inches=.09)
    plt.close(fig)


def matched_cast():
    rows = csv_rows(HERE / 'matched_cast_start.csv')
    fig, ax = plt.subplots(figsize=(7.5, 3.5), layout='constrained')
    pairs = [(int(r['observed_deviation_min']), int(r['relaxed_deviation_min'])) for r in rows]
    for axis in (0, 1):
        print('signed deviation axis', axis, min(p[axis] for p in pairs), max(p[axis] for p in pairs))
    left = min(-45, min(x for x, _ in pairs)-5)
    right = max(50, max(x for x, _ in pairs)+5)
    top = max(20, max(y for _, y in pairs)+5)
    bottom = min(-60, min(y for _, y in pairs)-5)
    ax.axhspan(bottom, 0, color=FILL, zorder=0)
    ax.axvline(0, color=MUTED, linewidth=.7, zorder=1)
    ax.axhline(0, color=MUTED, linewidth=.7, zorder=1)
    diagonal_left, diagonal_right = max(left, bottom), min(right, top)
    ax.plot((diagonal_left,diagonal_right), (diagonal_left,diagonal_right), '--', color=BLUE, lw=1,
            label='Equal deviations', zorder=1)
    for k in ('CC1', 'CC2', 'CC3'):
        points = [(x, y) for (x, y), row in zip(pairs, rows) if row['caster'] == k]
        color, marker = {'CC1':(TEAL, 'o'), 'CC2':(ORANGE, '^'), 'CC3':(BLUE, 'D')}[k]
        if points:
            x, y = zip(*points)
            ax.scatter(x, y, c=color, s=27, marker=marker, alpha=.86, label=k, edgecolor='white', linewidth=.5)
    ax.set(xlim=(left,right), ylim=(bottom,top), xlabel='Observed casting start minus plan (min)',
           ylabel='Relaxed schedule minus plan (min)')
    ax.set_title('Casting starts for the same 66 heats', loc='left', pad=12)
    ax.legend(loc='lower left', fontsize=8.4, ncols=2, columnspacing=1.15)
    ax.grid(axis='y', alpha=.65)
    output(fig,'matched_cast_starts')


def stochastic_motion():
    k = json.loads((HERE / 'directional_travel.json').read_text(encoding='utf-8'))
    mc = csv_rows(TEAM / 'scenario2_mc_samples.csv')
    fig, (ax, bx) = plt.subplots(1,2,figsize=(8.2, 3.2), layout='constrained')
    r = k['gear_results']
    gears = [row['gear_m_min'] for row in r]
    ax.plot(gears, [row['travel_minutes'] for row in r], '.-', color=TEAL, label='13 local speed zones', lw=2, ms=9)
    ax.plot(gears, [row['uncapped_minutes'] for row in r], 's--', color=ORANGE, label='Without local caps', lw=1.5, ms=5)
    ax.set(xticks=gears, xlabel='Selected gear (m/min)', ylabel='Travel across scheduled lifts (min)')
    ax.set_title('(a) Motion on 392 archived legs', fontsize=10.5, loc='left')
    ax.legend(fontsize=8)
    ax.grid(axis='y')
    wait = sorted(float(row['wait']) for row in mc)
    min_wait = min(wait)
    bx.step([min_wait-5, *wait], [0, *(100*(i+1)/len(wait) for i in range(len(wait)))], where='post', color=TEAL, lw=2)
    bx.axhline(90, linestyle='--', color=ORANGE, lw=1)
    bx.set(xlabel='Transport waiting per sample (min)', ylabel='Share at or below (%)', ylim=(-2,102))
    bx.set_title('(b) Wait across 30 offline samples', fontsize=10.5, loc='left')
    bx.grid(axis='y')
    output(fig,'motion_and_variability')


def disruption():
    evidence = json.loads((HERE / 'evidence.json').read_text(encoding='utf-8'))
    report = evidence['disruption_archived']['paired_solved']
    labels = [('crane_fail','Crane outage'),('tap_delay','Tap delay'),('process_overrun','Refining overrun')]
    methods = [('S1 right-shift','Fixed-order delay',ORANGE),('S2 match-up','3 h repair',TEAL),
               ('S3 re-optimise','Full reschedule',BLUE)]
    fig, (ax,bx) = plt.subplots(1,2,figsize=(8.2,3.15),layout='constrained',width_ratios=[1.07,1.])
    for axis, split in ((ax,labels[:1]),(bx,labels[1:])):
        for i,(method, method_label,color) in enumerate(methods):
            positions = [j + (i-1)*.24 for j in range(len(split))]
            values = [report[k]['strategies'][method]['mean_delta_wait_min'] for k,_ in split]
            bars = axis.bar(positions, values, width=.22, color=color, label=method_label)
            axis.bar_label(bars, labels=[f'{v:,.0f}' for v in values], padding=3, fontsize=8, color=INK)
        axis.set_xticks(range(len(split)), [name+'\n'+f"n={report[key]['matched_solved_cases']}" for key,name in split])
        axis.set_axisbelow(True)
        axis.yaxis.set_major_locator(MaxNLocator(4))
        axis.grid(axis='y')
    ax.set_ylabel('Mean additional transport wait (min)')
    ax.set_title('(a) Crane outages', fontsize=10.5, loc='left')
    ax.set_ylim(0,2050)
    bx.set_title('(b) Process disturbances', fontsize=10.5, loc='left')
    bx.set_ylim(0,198)
    bx.legend(loc='upper right', fontsize=7.4)
    output(fig,'disruption_strategies')


def synchronization():
    rows = csv_rows(HERE / 'dispatch_replay.csv')
    x = list(range(9))
    ontime = Counter(int(r['same_cast_gaps']) for r in rows if int(r['late_caster_deliveries']) == 0)
    late = Counter(int(r['same_cast_gaps']) for r in rows if int(r['late_caster_deliveries']) > 0)
    fig, ax = plt.subplots(figsize=(7.5,3.08), layout='constrained')
    ax.bar(x, [ontime[v] for v in x], color=TEAL, width=.72, label='All delivery deadlines met')
    ax.bar(x, [late[v] for v in x], bottom=[ontime[v] for v in x], color=ORANGE, width=.72,
           label='At least one delivery deadline missed')
    ax.set(xticks=x, xlim=(-.6,8.6), xlabel='Number of interrupted handoffs (8 possible)',
           ylabel='Paths out of 256')
    ax.set_title('Broad delivery windows can hide casting interruptions', loc='left', pad=12)
    ax.set_axisbelow(True)
    ax.grid(axis='y')
    ax.legend(loc='upper left', fontsize=8.3)
    ax.annotate(f'{ontime[0]+late[0]} paths without a gap', xy=(0,ontime[0]+late[0]), xytext=(.38,13),
                fontsize=8.5, color=MUTED, arrowprops=dict(arrowstyle='-', color=MUTED, lw=.8))
    output(fig,'fixed_policy_synchronization')


def casting_hold():
    rows = [r for r in csv_rows(HERE / 'dispatch_buffer_policy.csv') if r['group']=='held_out']
    x = [int(r['buffer_min']) for r in rows]
    fig, (ax,bx) = plt.subplots(1,2,figsize=(8.2,3.15),layout='constrained')
    for key,color,label in [('gap_free',TEAL,'All handoffs gap-free'),
                            ('delivery_deadlines_met',ORANGE,'All delivery deadlines met')]:
        ax.plot(x,[int(r[key]) for r in rows],'.-',color=color,lw=2,ms=8,label=label)
    ax.set(xticks=x, ylim=(0,256), xlabel='Preset opening hold (min)', ylabel='Paths out of 256')
    ax.set_title('(a) Reliability measures',loc='left')
    ax.legend(fontsize=8.2,loc='center right')
    for key,color,label in [('gap_median_min',TEAL,'Median'),('p90_gap_min',ORANGE,'90th percentile')]:
        bx.plot(x,[float(r[key]) for r in rows],'.-',color=color,lw=2,ms=8,label=label)
    bx.set(xticks=x, ylim=(0,55),xlabel='Preset opening hold (min)',ylabel='Total casting gap (min)')
    bx.set_title('(b) Size of gaps',loc='left')
    bx.legend(fontsize=8.2)
    for axis in (ax,bx):
        axis.grid(axis='y')
    output(fig,'opening_hold_tradeoff')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    matched_cast()
    stochastic_motion()
    disruption()
    if (HERE / 'dispatch_replay.csv').is_file():
        synchronization()
    if (HERE / 'dispatch_buffer_policy.csv').is_file():
        casting_hold()

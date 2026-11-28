"""Draw the archive counterexample and the five-crane repaired witness."""
from pathlib import Path
import argparse
import json
import os
import sys

from rail import HERE, DEPENDENCIES, ORDER, source_tables, read_csv, make_moves

if DEPENDENCIES.is_dir():
    sys.path.insert(0, str(DEPENDENCIES))
os.environ.setdefault('MPLCONFIGDIR', str(HERE/'.mplcache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter


COLORS = {2:'#7B8795', 4:'#C44E1A', 3:'#007C80', 5:'#365DA8', 1:'#A280A3'}
INK = '#142334'
BASE = '#5A6875'


def clock(minutes):
    integer = int(minutes)
    return f'{integer//60:02d}:{integer%60:02d}'


def plot(out, repair):
    with (repair/'repair_summary.json').open(encoding='utf-8') as file:
        data = json.load(file)
    assert data['certified'], 'Only a certified repair may be plotted as a witness'
    archive,_,stations = source_tables()
    moves = make_moves(archive, stations)
    plot_pair = [m for m in moves if m.job in ('4623237_05_CC2SLAG','4623260_07_SLAG2REP')]
    source = read_csv(repair/'trajectory_knots.csv')
    repaired = make_moves(read_csv(repair/'schedule_crane.csv'), stations)
    n = data['output_metrics']['heat_count']
    with plt.rc_context({'font.family':'DejaVu Sans','text.color':INK,'axes.labelcolor':INK,
                         'axes.edgecolor':'#ABB7C3','xtick.color':BASE,'ytick.color':BASE,
                         'savefig.facecolor':'white','svg.fonttype':'none','pdf.fonttype':42}):
        fig = plt.figure(figsize=(10.8,7.15),layout='constrained')
        spec = fig.add_gridspec(3,1,height_ratios=(1.1,2,0.6))
        conflict = fig.add_subplot(spec[0])
        tracks = fig.add_subplot(spec[1])
        clearance = fig.add_subplot(spec[2],sharex=tracks)
        fig.suptitle('A timetable needs a shared-rail witness',ha='left',x=.08,y=1.045,fontsize=18,fontweight='bold')
        for ax in (conflict,tracks,clearance):
            ax.spines[['top','right']].set_visible(False)
            ax.grid(axis='y',color='#DCE4EA',linewidth=.6,zorder=0)
            ax.tick_params(labelsize=9,length=3)
        conflict.set_title('A   Archived timetable forces two cranes onto the same station',loc='left',fontweight='bold',fontsize=11,pad=8)
        conflict.axvline(386,color='#9B3028',linestyle=(0,(3,3)),lw=1,zorder=2)
        for m in plot_pair:
            color = COLORS[m.crane]
            conflict.plot([m.start,m.end],[m.x0,m.x1],lw=2.6,color=color,zorder=3)
        conflict.scatter([386],[stations['SLAG']],s=35,zorder=5,facecolor='white',edgecolor='#9B3028',lw=1.5)
        conflict.annotate('06:26   Both services at SLAG',xy=(386,stations['SLAG']),xytext=(387.15,57),
                          arrowprops={'arrowstyle':'-','color':'#9B3028'},color='#9B3028',fontsize=9.2)
        conflict.text(384.04,96,'3# drops',color=COLORS[3],fontsize=9.2,va='bottom')
        conflict.text(389.93,24,'4# picks',color=COLORS[4],fontsize=9.2,va='bottom',ha='right')
        conflict.set_xlim(383.7,390.4)
        conflict.set_ylim(-4,114)
        conflict.set_ylabel('Position (m)',fontsize=10)
        conflict.set_xticks([384,386,388,390])
        conflict.xaxis.set_major_formatter(FuncFormatter(lambda v,_:clock(v)))

        coverage = 'hard time windows' if not data['assumptions']['legacy_deadline_is_soft'] else 'repairable time windows'
        tracks.set_title(f'B   Repaired {n}-heat case · {coverage}',loc='left',fontweight='bold',fontsize=11,pad=8)
        times = [int(row['time_min']) for row in source]
        for k in ORDER:
            tracks.plot(times,[float(row[f'crane_{k}_m']) for row in source],lw=1.2,color=COLORS[k],alpha=.72,zorder=3)
        for m in repaired:
            tracks.plot([m.start,m.end],[m.x0,m.x1],lw=2.2,solid_capstyle='butt',color=COLORS[m.crane],zorder=4)
        tracks.set_ylabel('Position (m)',fontsize=10)
        tracks.set_ylim(-22,275)
        tracks.legend(handles=[Line2D([0],[0],color=COLORS[k],lw=2,label=f'{k}# '+('150 t' if k in (1,2) else '450 t')) for k in ORDER],
                      ncol=5,loc='upper center',bbox_to_anchor=(.5,1.005),fontsize=8.5,columnspacing=1.6,
                      frameon=False,handlelength=1.3)
        tracks.tick_params(labelbottom=False)

        minima = [min(float(row[f'crane_{b}_m'])-float(row[f'crane_{a}_m']) for a,b in zip(ORDER,ORDER[1:])) for row in source]
        threshold = data['assumptions']['gap_m']
        # The minimum of several linear gap functions need not be linear, so
        # show exact knot values as points; consecutive interpolation is safe.
        clearance.scatter(times,minima,color=COLORS[3],s=9,zorder=4)
        clearance.axhline(threshold,color='#9B3028',linestyle=(0,(3,3)),lw=1)
        clearance.set_ylabel('Min. gap (m)',fontsize=9)
        clearance.set_xlabel('Clock time from the modeled shift start',fontsize=10)
        clearance.set_ylim(-2,max(minima)*1.11)
        clearance.set_yticks([threshold,max(minima)] if max(minima) > threshold+5 else [threshold])
        clearance.set_xlim(times[0],times[-1]+2)
        clearance.set_xticks(range(0,times[-1]+1,60))
        clearance.xaxis.set_major_formatter(FuncFormatter(lambda v,_:clock(v)))
        clearance.text(times[-1]*.985,threshold+max(minima)*.10,f'{threshold:g} m required',
                       ha='right',fontsize=8.5,color='#9B3028')
        out.mkdir(exist_ok=True,parents=True)
        for extension in ('pdf','svg','png'):
            fig.savefig(out/f'rail_witness_{n}heats.{extension}',bbox_inches='tight',pad_inches=.12,dpi=240)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repair',type=Path,default=HERE/'repaired_5_exact')
    parser.add_argument('--out',type=Path,default=HERE/'figures')
    args = parser.parse_args()
    plot(args.out,args.repair)

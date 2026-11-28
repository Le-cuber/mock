"""Compare a blanket slide and causal recovery on the shared-rail witness."""
from pathlib import Path
import json

from figure_rail import HERE, BASE, INK, clock, plt
from rail import read_csv
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter


def main():
    base = HERE/'repaired_5_exact'
    result = HERE/'shock_8'
    paths = [base/'schedule_facility.csv',result/'tail_shift_facility.csv',result/'schedule_facility.csv']
    runs = [sorted((r for r in read_csv(p) if r['cast_note']=='6A0526'),key=lambda r:int(r['cast_seq'])) for p in paths]
    with (result/'repair_summary.json').open(encoding='utf-8') as file:
        report = json.load(file)
    assert report['certified']
    colors = ['#66788B','#365DA8','#007C80']
    nominal, shift, recovery = [report[k] for k in ('input_metrics','tail_shift','output_metrics')]
    with plt.rc_context({'font.family':'DejaVu Sans','text.color':INK,'axes.labelcolor':INK,
                         'axes.edgecolor':'#ABB7C3','xtick.color':BASE,'ytick.color':BASE,
                         'savefig.facecolor':'white','svg.fonttype':'none','pdf.fonttype':42}):
        fig = plt.figure(figsize=(10.8,4.95),layout='constrained')
        grid = fig.add_gridspec(2,3,height_ratios=[2.0,1.0])
        casts = fig.add_subplot(grid[0,:])
        fig.suptitle('Replanning shortens the casting interruption',ha='left',x=.08,y=1.055,fontsize=17,fontweight='bold')
        casts.set_title('Affected casting campaign 6A0526 · CC1 occupied intervals',loc='left',fontsize=11,fontweight='bold')
        labels = ['Nominal','Blanket shift','Rail-aware replanning']
        for i,run in enumerate(runs):
            ypos = 2-i
            for j,row in enumerate(run):
                start,end = int(row['start_min']),int(row['end_min'])
                casts.broken_barh([(start,end-start)],(ypos-.22,.44),facecolors=colors[j],edgecolors='white',linewidth=.7)
                casts.text((start+end)/2,ypos,row['heat_id'],ha='center',va='center',color='white',fontsize=9)
                if j and start > int(run[j-1]['end_min']):
                    prior = int(run[j-1]['end_min'])
                    casts.add_patch(Rectangle((prior,ypos-.214),start-prior,.428,facecolor='#FBECE5',edgecolor='#A54021',lw=.8,hatch='///'))
                    casts.text((prior+start)/2,ypos+.27,f'{start-prior} min gap',ha='center',va='bottom',color='#A54021',fontsize=8.8)
        decision = report['shock']['decision_min']
        release = report['shock']['original_release_min']+report['shock']['release_delay_min']
        casts.axvline(decision,linestyle='--',color=BASE,lw=1)
        casts.axvline(release,linestyle=':',color='#A54021',lw=1)
        casts.text(decision-1,2.43,f'{clock(decision)}  Decision',ha='right',fontsize=8.5,color=BASE)
        casts.text(release+1,2.43,f'{clock(release)}  Revised release',ha='left',fontsize=8.5,color='#A54021')
        casts.set_yticks([2,1,0],labels)
        casts.set_xticks([100,120,140,160,180,200,220,230])
        casts.xaxis.set_major_formatter(FuncFormatter(lambda v,_:clock(v)))
        casts.set_xlim(96,234)
        casts.set_ylim(-.43,2.65)
        casts.tick_params(length=0,labelsize=9)
        casts.spines[['top','right','left']].set_visible(False)
        casts.grid(axis='x',lw=.6,color='#DCE4EA')
        casts.set_axisbelow(True)

        cards = [('Interruption in included campaign', 'min', 'cast_gap_minutes'),
                 ('Release-to-pickup sum', 'min', 'wait_from_flattened_ready_min'),
                 ('Finish time', 'clock', 'makespan_min')]
        for index,(title,unit,key) in enumerate(cards):
            ax = fig.add_subplot(grid[1,index]); ax.axis('off')
            v1,v2 = shift[key],recovery[key]
            ax.text(.02,.78,title,fontsize=9.3,fontweight='bold',transform=ax.transAxes)
            ax.text(.02,.25,f'{clock(v1) if unit=="clock" else v1} → {clock(v2) if unit=="clock" else v2}'+(' min' if unit=='min' else ''),
                    fontsize=17,color=colors[2],fontweight='bold',transform=ax.transAxes)
        out = HERE/'figures'
        out.mkdir(exist_ok=True)
        for extension in ('pdf','svg','png'):
            fig.savefig(out/f'rolling_recovery_shock8_v2.{extension}',bbox_inches='tight',pad_inches=.12,dpi=240)


if __name__ == '__main__':
    main()

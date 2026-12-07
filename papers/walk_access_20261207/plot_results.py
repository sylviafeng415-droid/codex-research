from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
O=Path(__file__).resolve().parent
R=Path('/Users/sylvia/Documents/research/walk_radius_20261207/two_stage_sbrp/results/walk_radius_cost5_178_20261207')
s=json.loads((R/'summary.json').read_text());x=[r['distance_cap_m'] for r in s]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
fig,ax=plt.subplots(1,2,figsize=(7.4,2.9),layout='constrained')
ax[0].plot(x,[r['operator_cost'] for r in s],'-o',color='#0072B2',markersize=3)
ax[0].set(xlabel='Individual walking cap (m)',ylabel='Operator cost (scenario yuan)',title='(a) Operator cost')
ax[1].plot(x,[r['mean_commute_min'] for r in s],'-o',label='Walk + ride',color='#D55E00',markersize=3)
ax[1].plot(x,[r['mean_ride_min'] for r in s],'--s',label='Ride including service',color='#0072B2',markersize=3)
ax[1].set(xlabel='Individual walking cap (m)',ylabel='Mean student time (min)',title='(b) Student time');ax[1].legend(frameon=False,fontsize=7)
for a in ax:a.grid(axis='y',alpha=.2);a.set_xticks([0,100,200,300,400,500,600])
(O/'figures').mkdir(exist_ok=True)
fig.savefig(O/'figures/walking_tradeoff.png',dpi=300);fig.savefig(O/'figures/walking_tradeoff.svg');plt.close(fig)

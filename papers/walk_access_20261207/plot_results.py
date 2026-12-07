from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
O=Path(__file__).resolve().parent
font_manager.fontManager.addfont('/System/Library/Fonts/Supplemental/Songti.ttc')
chinese_font=font_manager.FontProperties(fname='/System/Library/Fonts/Supplemental/Songti.ttc').get_name()
R=Path('/Users/sylvia/Documents/research/walk_radius_20261207/two_stage_sbrp/results/walk_radius_cost5_178_20261207')
s=json.loads((R/'summary.json').read_text());x=[r['distance_cap_m'] for r in s]
plt.rcParams.update({'font.family':[chinese_font,'DejaVu Sans'],'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','axes.unicode_minus':False})
fig,ax=plt.subplots(1,2,figsize=(7.4,2.9),layout='constrained')
ax[0].plot(x,[r['operator_cost'] for r in s],'-o',color='#0072B2',markersize=3)
ax[0].set(xlabel='个人走行上限（m）',ylabel='运营成本（元）',title='（a）运营成本')
ax[1].plot(x,[r['mean_commute_min'] for r in s],'-o',label='走行＋乘车（含服务）',color='#D55E00',markersize=3)
ax[1].plot(x,[r['mean_ride_min'] for r in s],'--s',label='乘车（含服务）',color='#0072B2',markersize=3)
ax[1].set(xlabel='个人走行上限（m）',ylabel='学生平均时间（min）',title='（b）学生出行时间');ax[1].legend(frameon=False,fontsize=7)
for a in ax:a.grid(axis='y',alpha=.2);a.set_xticks([0,100,200,300,400,500,600])
(O/'figures').mkdir(exist_ok=True)
fig.savefig(O/'figures/walking_tradeoff.png',dpi=300);fig.savefig(O/'figures/walking_tradeoff.svg');plt.close(fig)

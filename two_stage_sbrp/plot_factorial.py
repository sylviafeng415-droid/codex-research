import os,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent;os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

def main():
 folder=ROOT/'results/factorial';rows=json.loads((folder/'summary.json').read_text());font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
 fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
 for ax,label,desc in zip(axes,['低密度','高密度'],['75 人 / 49 km²（73 人乘车）','900 人 / 9 km²（813 人乘车）']):
  for offset,mode,color in [(-.18,'门到门','#617A9D'),(.18,'聚类站点','#248B75')]:
   r=[next(x for x in rows if x['密度情景']==label and x['容量_人']==c and x['服务方式']==mode) for c in [25,50]]
   bars=ax.bar([i+offset for i in [0,1]],[x['平均通勤_min'] for x in r],yerr=[x['通勤跨种子标准差_min'] for x in r],width=.34,color=color,capsize=4,label=mode)
   ax.bar_label(bars,fmt='%.2f',padding=5)
  ax.set_xticks([0,1],['25 座','50 座'],fontproperties=font);ax.set_ylabel('平均学生通勤时间 / min',fontproperties=font)
  ax.set_title(desc,fontproperties=font);ax.grid(axis='y',alpha=.2);ax.set_ylim(0,55 if label=='低密度' else 26)
  ax.legend(prop=font)
 fig.suptitle('容量、密度与服务方式对照\n各组为 3 个排线种子的均值；误差线为搜索种子标准差，非空间样本误差',fontproperties=font,fontsize=13)
 fig.savefig(folder/'容量密度服务方式对照.png',dpi=170);plt.close(fig)
if __name__=='__main__':main()

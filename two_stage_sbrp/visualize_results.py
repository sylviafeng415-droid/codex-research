import os,json,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from two_stage import Problem

def main():
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path,nargs='?',default=ROOT/'results/pilot');args=parser.parse_args();out=args.folder
    instance=json.loads((out/'instance.json').read_text());summary=json.loads((out/'summary.json').read_text())
    best=min(summary,key=lambda r:r['total_commute_student_min']);result=json.loads((out/f"seed_{best['seed']}.json").read_text());a=instance['assumptions']
    p=Problem(instance['students'],instance['schools'],instance['school_xy'],instance['stops'],a['capacity'],a['wheelchair_capacity'],a['homogeneous_fleet'])
    font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
    plt.rcParams['axes.unicode_minus']=False;colors=plt.get_cmap('tab10')
    studentxy=np.array([[s['x'],s['y']] for s in p.students])/1000;xy=p.xy/1000
    def base(ax):
        ax.scatter(studentxy[:,0],studentxy[:,1],s=12,c='#b9bfc4',alpha=.6,zorder=1)
        ax.scatter(xy[p.n:,0],xy[p.n:,1],s=180,c='#d14343',marker='*',zorder=6)
        for idx,(s,(x,y)) in enumerate(zip(p.schools,xy[p.n:])):ax.annotate(s,(x,y),xytext=[(8,9),(8,-13),(-42,4)][idx%3],textcoords='offset points',fontproperties=font,fontsize=8,color='#ad2727')
        ax.set_aspect('equal');ax.set_xlabel('局部投影东西坐标 / km',fontproperties=font);ax.set_ylabel('局部投影南北坐标 / km',fontproperties=font);ax.grid(alpha=.15)
    def route(ax,v,stops,order,labels=False):
        nodes=stops+[p.n+s for s in order];c=colors(v%10)
        ax.plot(xy[nodes,0],xy[nodes,1],color=c,lw=1.6,alpha=.8,label=f'V{v+1:02d}')
        ax.scatter(xy[stops,0],xy[stops,1],s=30,facecolor='white',edgecolor=c,zorder=4)
        fixed=[j for j in stops if p.stops[j]['fixed']]
        if fixed:ax.scatter(xy[fixed,0],xy[fixed,1],s=18,color=c,marker='s',zorder=5)
        for i,j in zip(nodes,nodes[1:]):
            ax.annotate('',xy[j],xy[i],arrowprops=dict(arrowstyle='->',color=c,lw=.9,shrinkA=5,shrinkB=5))
        if labels:
            for idx,j in enumerate(stops):ax.annotate(f'{idx+1}:P{j}',xy[j],xytext=(4,3),textcoords='offset points',fontsize=7,color=c)
    fig,ax=plt.subplots(figsize=(11,10),layout='constrained');base(ax)
    for v,(r,o) in enumerate(zip(result['routes'],result['school_orders'])):route(ax,v,r,o)
    ax.legend(ncol=4,loc='lower right',fontsize=9)
    ax.set_title(f"两阶段方法重建：{len(result['routes'])} 条混乘线路，{p.n} 个服务点\n178 名学生；平均通勤 {best['mean_commute_min']:.2f} 分钟\n学生点取自原合成数据；红星校址为假设；连线表示访问顺序，不代表真实道路",fontproperties=font,fontsize=12)
    fig.savefig(out/'线路总览.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(4,2,figsize=(16,18),layout='constrained')
    for v,(ax,r,o) in enumerate(zip(axes.flat,result['routes'],result['school_orders'])):
        base(ax);route(ax,v,r,o,False)
        load=int(p.load[r].sum());wc=int(p.wc[r].sum());schoolnames=' → '.join(p.schools[s] for s in o)
        detail=f'V{v+1:02d}：{len(r)} 个上车点，{load} 名普通学生' if a.get('student_mode')=='all-general' else f'V{v+1:02d}：{len(r)} 个上车点，{load} 人（含 {wc} 名轮椅乘客）'
        ax.set_title(detail+'\n送达顺序：'+schoolnames,fontproperties=font,fontsize=11)
    for ax in list(axes.flat)[len(result['routes']):]:ax.axis('off')
    fig.suptitle(('普通学生场景具体线路：箭头为访问方向' if a.get('student_mode')=='all-general' else '具体线路坐标示意：箭头为访问方向，方点为固定接送点')+'\n所有上车点先访问，再送达学校；完整站点顺序见 CSV；连线非道路，校址为假设',fontproperties=font,fontsize=14)
    fig.savefig(out/'各车线路.png',dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
    for row in summary:
        r=json.loads((out/f"seed_{row['seed']}.json").read_text());ax.plot([h['iteration'] for h in r['history']],[h['best_total_commute_s']/178/60 for h in r['history']],label=f"seed {row['seed']}")
    ax.set_xlabel('蚁群迭代次数',fontproperties=font);ax.set_ylabel('最优平均通勤时间 / min',fontproperties=font);ax.set_title('三个随机种子的搜索轨迹（固定同一组选站结果）',fontproperties=font);ax.legend();ax.grid(alpha=.2)
    fig.savefig(out/'优化过程.png',dpi=180);plt.close(fig)
    # Explicit sequences and vehicle metrics for reuse, not only figures.
    from two_stage import csv_write
    csv_write(out/'最佳线路.csv',[dict(vehicle=v+1,pickup_sequence=' -> '.join(f'P{j}' for j in r),school_sequence=' -> '.join(p.schools[s] for s in o),load=int(p.load[r].sum()),wheelchairs=int(p.wc[r].sum()),duration_min=p.evaluate_route(r,o)['duration_s']/60,distance_km=p.evaluate_route(r,o)['distance_m']/1000) for v,(r,o) in enumerate(zip(result['routes'],result['school_orders']))])
    csv_write(out/'学生站点分配.csv',[dict(student_id=s['id'],school=s['school'],stop=instance['assignment'][i],D2D=s['fixed'],wheelchair=s['wheelchair'],student_x=s['x'],student_y=s['y'],stop_x=p.stops[instance['assignment'][i]]['x'],stop_y=p.stops[instance['assignment'][i]]['y']) for i,s in enumerate(p.students)])
    print('Saved 3 plots, best routes and student assignment CSV')
if __name__=='__main__':main()

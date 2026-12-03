"""Plot solved route order with original node IDs; not a geographic map."""
import os,json,math,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',type=Path,default=ROOT/'results/mixed_stop_extension/ordered_blocks_assumption_2000/paper_Mixed.json')
    args=parser.parse_args();result=json.loads(args.result.read_text())
    mapping=result['node_mapping_to_original'];routes=[r for r in result['routes'] if len(r['nodes'])>2]
    font=FontProperties(fname='/System/Library/Fonts/Supplemental/Arial Unicode.ttf')
    colors=plt.get_cmap('tab20')
    for page in range(math.ceil(len(routes)/6)):
        fig,axes=plt.subplots(3,2,figsize=(18,13),layout='constrained')
        for ax,r in zip(axes.flat,routes[page*6:(page+1)*6]):
            color=colors(r['vehicle']%20);points=[]
            for event in r['events']:
                node=mapping[event['node']]
                if event['event']=='delivery':
                    if points and points[-1][0]=='school' and points[-1][1]==event['school']:
                        continue
                    points.append(('school',event['school']))
                elif event['event']=='pickup':points.append(('pickup',str(node)))
                else:points.append(('depot','D'))
            coords=[]
            for i,(kind,label) in enumerate(points):
                row,col=divmod(i,8);x=col if row%2==0 else 7-col;y=-row
                coords.append((x,y))
                if i:
                    ax.add_patch(FancyArrowPatch(coords[i-1],(x,y),arrowstyle='-|>',mutation_scale=12,
                         color=color,lw=1.6,shrinkA=19,shrinkB=19,zorder=1))
                style=dict(boxstyle='round,pad=.3',facecolor='#263849' if kind=='school' else '#eef7f4' if kind=='pickup' else '#eeeeee',
                           edgecolor=color if kind!='school' else '#263849',linewidth=1.4)
                text='学校\n'+label if kind=='school' else 'P'+label if kind=='pickup' else 'D'
                ax.text(x,y,text,fontproperties=font,fontsize=10,ha='center',va='center',bbox=style,
                        color='white' if kind=='school' else '#243346',zorder=3)
            ax.set_xlim(-.6,7.6);ax.set_ylim(-max(3,(len(points)-1)//8)-.65,.65)
            ax.set_title(f"车辆 V{r['vehicle']:02d}  |  {r['distance_m']/1000:.3f} 公里  |  {r['duration_s']/60:.1f} 分钟  |  服务 {r['boarded_regular']} 普通座位 + {r['boarded_wheelchair']} 轮椅乘客",fontproperties=font,fontsize=12,loc='left',pad=12)
            ax.axis('off')
        for ax in list(axes.flat)[len(routes[page*6:(page+1)*6]):]:ax.axis('off')
        fig.suptitle(f'混乘优化后的具体线路顺序（第 {page+1} 页，共 2 页）\n顺序分组假设 / 2,000 米假设步行上限 / 12 条线路 / 总里程 194.358 公里\n按箭头顺序行驶；P 为原始上车节点，深色框为学校，D 为零成本虚拟起终点\n本图为拓扑示意，排布不代表地理位置，连线不代表真实道路；连续同校下车事件合并显示',fontproperties=font,fontsize=15)
        out=args.result.parent/f'线路顺序图_{page+1}.png'
        fig.savefig(out,dpi=150);plt.close(fig);print(out)

if __name__=='__main__':main()

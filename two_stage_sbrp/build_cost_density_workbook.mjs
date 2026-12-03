import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';

const root=fileURLToPath(new URL('./results/cost_density_25', import.meta.url));
const output=fileURLToPath(new URL('../outputs/cost_density_25_20261201', import.meta.url));
await fs.mkdir(output,{recursive:true});
const p=JSON.parse(await fs.readFile(path.join(root,'workbook_payload.json'),'utf8'));
const wb=Workbook.create(),font='Helvetica Neue';
const names=['密度对照','场景方案','配对差异','逐车参数','搜索稳健性','参数说明'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
function col(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
function setup(name,title,headers,rows,widths){
 const sh=sheets[name],last=col(headers.length+1),end=6+rows.length;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;
 sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#233B50'};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};
 sh.getRange('B3').values=[[name]];sh.getRange(`B6:${last}6`).values=[headers];
 sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true,color:'#233B50'},horizontalAlignment:'center',wrapText:true,rowHeight:32};
 if(rows.length)sh.getRange(`B7:${last}${end}`).values=rows;
 sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let i=0;i<headers.length;i++)sh.getRange(`${col(i+2)}6:${col(i+2)}${end}`).format.columnWidth=widths?.[i]??18;
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(4);return sh;
}
function format(sh,columns,last,code){for(const c of columns)sh.getRange(`${c}7:${c}${last}`).format.numberFormat=code;}
function text(sh,columns,last){format(sh,columns,last,'General');for(const c of columns)sh.getRange(`${c}7:${c}${last}`).format.horizontalAlignment='left';}

const pars=[['固定成本 元/车次',p.design.cost_parameters.fixed_per_bus_trip],['里程成本 元/km',p.design.cost_parameters.variable_per_km],['步行时间权重',p.design.cost_parameters.walking_multiplier],['车辆容量 人',25],['服务面积 km²',p.design.area_km2],['主时间系数β 元/(人分钟)',.5],
 ['分布组数',p.design.spatial_seeds.length],['每组排线种子数',p.design.solver_seeds.length],['每次搜索步数',p.design.iterations],['地址扰动标准差 m',p.design.sigma_m],
 ['学生生成','仓库地址按学校比例重采样，加高斯扰动，越界反射；同种子不同人数使用嵌套前缀'],
 ['学校位置','原始178人各校地址坐标中位数，属于代理校址'],['距离与行车速度','局部曼哈顿距离，30km/h；没有真实道路与车场段'],
 ['学生时间','乘车含上下车服务等待，加步行；未设置最长个体乘车硬约束'],
 ['车队上限','max(14,2×ceil(N/25))；同一人数门到门与聚类一致'],
 ['站点方法','门到门逐户上车；聚类先生成固定站点，再排线'],
 ['结果选择','同一场景及站点布局，共享权重与排线种子的最好候选快照，再按目标选解'],
 ['结果范围','成本覆盖每辆车首个上车站至最后学校，一车一趟早高峰'],
 ['成本参数来源','唐月梅论文表5-4的100元/车与20元/km，仅作情景假设'],
 ['时间价值','β=0.25、0.5、1，仅作敏感性系数，未经现实标定'],
 ['汇总口径','只对5组生成分布汇总；原始178人baseline单列；车辆数均值可能非整数'],
 ['最长乘车汇总','平均值=每组最差个体时间的均值；最大值=五组所有学生中的最大值'],
 ['装载率','容量利用率=N/(K×25)；里程装载率=载客人公里/(25×车队公里)'],
 ['调整费用','费用公式只重算固定线路；更新线路选择需要重新运行Python'],
 ['数据来源','BUILTNYU/ShoolBusRouting_MixedRide，StudentsFinal.csv，178个合成学生地址'],
 ['源数据SHA256',p.design.source_sha256],['核验',`${p.validation.raw_searches_audited}次搜索最终解、${p.validation.selected_plans_audited}份所选方案均通过审计`],
 ['推断范围','有限密度点与随机搜索，不证明全局最优，也未识别普遍密度临界值']];
const param=setup('参数说明','25座密度实验的参数与解释',['参数','取值或说明'],pars,[36,112]);text(param,['B','C'],pars.length+6);
param.getRange('C7:C16').format.numberFormat='0.00';param.getRange('C7:C9').format.fill='#FFF2CC';
param.getRange('C17:C34').format.wrapText=true;param.getRange('C17:C34').format.rowHeight=29;

const rows=p.selected.map(r=>[r.label,r.students,r.density,r.mode==='door'?'门到门':'聚类',r.beta,r.stops,r.fleet_upper,r.vehicles,r.fleet_distance_km,null,r.distance_weighted_occupancy,null,r.mean_ride_min,r.mean_walk_min,r.mean_commute_min,r.max_individual_ride_min,r.student_ride_min,r.student_walk_min,null,null]);
const scene=setup('场景方案','每组学生分布的实际所选线路参数',['空间分布','学生人数','密度 人/km²','站点方式','β 元/人min','上车站数','车队上限 辆','实际用车 辆','车队里程 km','容量利用率','里程装载率','运营成本 元','人均乘车 min','人均步行 min','人均通勤 min','最长乘车 min','总乘车 人min','总步行 人min','广义时间 人min','联合目标 元'],rows,[23,12,17,13,17,13,14,14,17,16,16,18,18,18,18,18,20,20,21,20]);
const end=rows.length+6;format(scene,['C','G','H','I'],end,'0');format(scene,['K','L'],end,'0.0%');text(scene,['B','E'],end);
const index=new Map();
for(let i=0;i<p.selected.length;i++){
 const r=p.selected[i],n=i+7;index.set([r.label,r.students,r.beta,r.mode].join('|'),n);
 scene.getRange(`K${n}`).formulas=[[`=IFERROR(C${n}/(I${n}*'参数说明'!$C$10),"n.a.")`]];
 scene.getRange(`M${n}`).formulas=[[`=I${n}*'参数说明'!$C$7+J${n}*'参数说明'!$C$8`]];
 scene.getRange(`T${n}`).formulas=[[`=R${n}+'参数说明'!$C$9*S${n}`]];
 scene.getRange(`U${n}`).formulas=[[`=M${n}+F${n}*T${n}`]];
}

const pair=setup('配对差异','聚类相对门到门的逐组差异',['空间分布','学生人数','密度 人/km²','β 元/人min','门到门目标 元','聚类目标 元','联合目标节省','门到门成本 元','聚类成本 元','运营成本节省','门到门通勤 min','聚类通勤 min','通勤时间节省','聚类目标较低'],p.pairs.map(r=>[r.label,r.students,r.density,r.beta,...Array(10).fill(null)]),[23,12,17,17,20,20,18,20,20,18,21,21,18,18]);
text(pair,['B'],p.pairs.length+6);format(pair,['C','O'],p.pairs.length+6,'0');format(pair,['H','K','N'],p.pairs.length+6,'0.0%');
for(let i=0;i<p.pairs.length;i++){
 const r=p.pairs[i],n=i+7,d=index.get([r.label,r.students,r.beta,'door'].join('|')),c=index.get([r.label,r.students,r.beta,'cluster'].join('|'));
 pair.getRange(`F${n}:O${n}`).formulas=[[
  `='场景方案'!U${d}`,`='场景方案'!U${c}`,`=IFERROR((F${n}-G${n})/F${n},"n.a.")`,
  `='场景方案'!M${d}`,`='场景方案'!M${c}`,`=IFERROR((I${n}-J${n})/I${n},"n.a.")`,
  `='场景方案'!P${d}`,`='场景方案'!P${c}`,`=IFERROR((L${n}-M${n})/L${n},"n.a.")`,`=--(G${n}<F${n}-0.000001)`]];
}

const mainRows=p.summary.filter(r=>r.beta===.5);
const main=setup('密度对照','25座车的门到门与聚类站点密度对照',['学生人数','密度 人/km²','站点方式','用车均值 辆','里程均值 km','容量利用率','运营成本 元','人均通勤 min','最长乘车均值 min','最长乘车最大 min','人均乘车 min','人均步行 min','分布组数','时间权重β'],mainRows.map(r=>[r.students,r.density,r.mode==='door'?'门到门':'聚类',...Array(10).fill(null),r.beta]),[12,17,13,16,18,17,20,20,23,23,20,20,13,16]);
main.tabColor='#233B50';main.getRange('B5').values=[['5组地址分布均值；最长乘车均值是每组最差个体时间的均值。实际整数车数见场景方案。']];
text(main,['D'],18);format(main,['B','N'],18,'0');format(main,['G'],18,'0.0%');
const sceneRange=c=>`'场景方案'!$${c}$7:$${c}$${end}`;
for(let i=0;i<mainRows.length;i++){
 const r=mainRows[i],n=i+7,criteria=`${sceneRange('C')},B${n},${sceneRange('E')},D${n},${sceneRange('F')},O${n},${sceneRange('B')},"<>baseline"`;
 for(const [dst,src]of [['E','I'],['F','J'],['G','K'],['H','M'],['I','P'],['J','Q'],['L','N'],['M','O']])main.getRange(`${dst}${n}`).formulas=[[`=AVERAGEIFS(${sceneRange(src)},${criteria})`]];
 main.getRange(`K${n}`).formulas=[[`=MAX(${p.selected.map((s,j)=>s.spatial_seed!==null&&s.students===r.students&&s.beta===.5&&s.mode===r.mode?`'场景方案'!Q${j+7}`:null).filter(Boolean).join(',')})`]];
 main.getRange(`N${n}`).formulas=[[`=COUNTIFS(${criteria})`]];
}
// Weight sensitivity remains a captured statistical result, with each average
// linked to the live paired formula rows rather than to precomputed percentages.
main.getRange('B21').values=[['联合目标权重敏感性：正节省率表示聚类更低']];main.getRange('A21').values=[['x']];
main.getRange('B23:I23').values=[['学生人数','密度 人/km²','β 元/人min','联合目标节省','运营成本节省','通勤时间节省','聚类胜组数','配对组数']];
main.getRange('B23:I23').format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},rowHeight:30,horizontalAlignment:'center',wrapText:true};
for(let i=0;i<p.pair_summary.length;i++){
 const r=p.pair_summary[i],n=i+24;main.getRange(`B${n}:I${n}`).values=[[r.students,r.density,r.beta,null,null,null,null,null]];
 const matched=p.pairs.map((q,j)=>q.spatial_seed!==null&&q.students===r.students&&q.beta===r.beta?j+7:null).filter(Boolean);
 for(const [dst,src]of [['E','H'],['F','K'],['G','N']])main.getRange(`${dst}${n}`).formulas=[[`=AVERAGE(${matched.map(j=>`'配对差异'!${src}${j}`).join(',')})`]];
 main.getRange(`H${n}`).formulas=[[`=SUM(${matched.map(j=>`'配对差异'!O${j}`).join(',')})`]];
 main.getRange(`I${n}`).formulas=[[`=COUNT(${matched.map(j=>`'配对差异'!O${j}`).join(',')})`]];
}
main.getRange('B19:O43').format.font={name:font,size:10,color:'#233B50'};main.getRange('B24:I41').format.rowHeight=14;main.getRange('B24:I41').format.horizontalAlignment='right';main.getRange('B24:B41').format.numberFormat='0';main.getRange('C24:D41').format.numberFormat='0.00';main.getRange('E24:G41').format.numberFormat='0.0%';main.getRange('H24:I41').format.numberFormat='0';

const vehicleKeys=Object.keys(p.vehicles[0]);
const vehicle=setup('逐车参数','主权重β=0.5的逐车运行与服务参数',vehicleKeys,p.vehicles.map(r=>vehicleKeys.map(k=>r[k])),vehicleKeys.map(k=>/顺序/.test(k)?100:/场景/.test(k)?23:22));
for(let i=0;i<vehicleKeys.length;i++){
 const k=vehicleKeys[i],c=col(i+2),range=`${c}7:${c}${p.vehicles.length+6}`;
 if(typeof p.vehicles[0][k]==='string'){vehicle.getRange(range).format.numberFormat='General';vehicle.getRange(range).format.horizontalAlignment='left';}
 if(/装载率/.test(k))vehicle.getRange(range).format.numberFormat='0.0%';
 if(/人数|容量|站数|学校数/.test(k))vehicle.getRange(range).format.numberFormat='0';
}
const rob=setup('搜索稳健性','两次排线搜索与共同候选池的结果',['空间分布','学生人数','站点方式','β','独立搜索最好目标','独立搜索平均目标','两次目标极差/最好','候选池所选目标'],p.robustness.map(r=>[r.label,r.students,r.mode==='door'?'门到门':'聚类',r.beta,r.raw_best,r.raw_mean,r.raw_spread_pct/100,r.pool_selected]),[23,13,14,12,24,24,24,24]);
text(rob,['B','D'],p.robustness.length+6);format(rob,['C'],p.robustness.length+6,'0');format(rob,['H'],p.robustness.length+6,'0.0%');

wb.recalculate();
for(let i=0;i<p.selected.length;i++)if(Math.abs(scene.getRange(`U${i+7}`).values[0][0]-p.selected[i].objective)>1e-6)throw new Error('Scene objective mismatch');
for(let i=0;i<mainRows.length;i++)for(const [c,key]of [['E','vehicles_mean'],['H','operator_cost_mean'],['I','mean_commute_min_mean'],['K','max_individual_ride_min_max']])if(Math.abs(main.getRange(`${c}${i+7}`).values[0][0]-mainRows[i][key])>1e-6)throw new Error('Summary mismatch '+c);
for(let i=0;i<p.pairs.length;i++)if(Math.abs(pair.getRange(`H${i+7}`).values[0][0]-p.pairs[i].objective_saving_pct/100)>1e-7)throw new Error('Pair mismatch');
const original=param.getRange('C7').values[0][0],cost=scene.getRange('M7').values[0][0],k=scene.getRange('I7').values[0][0],independent=main.getRange('I7').values[0][0];
param.getRange('C7').values=[[original+10]];wb.recalculate();if(Math.abs(scene.getRange('M7').values[0][0]-cost-10*k)>1e-6)throw new Error('Fixed cost change failed');if(main.getRange('I7').values[0][0]!==independent)throw new Error('Independent time changed');param.getRange('C7').values=[[original]];wb.recalculate();
const error=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:15},maxChars:1000});console.log(error.ndjson);
for(const [sheetName,range]of [['密度对照','B2:O18'],['场景方案','B2:Q14'],['配对差异','B2:O14'],['逐车参数','B2:N13'],['搜索稳健性','B2:I14'],['参数说明','B2:C22']]){
 const png=await wb.render({sheetName,range,scale:1.2,format:'png'});await fs.writeFile(path.join(output,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(path.join(output,'25座不同学生密度_门到门与聚类对比.xlsx'));
console.log(JSON.stringify({output,plans:p.selected.length,pairs:p.pairs.length,vehicles:p.vehicles.length}));

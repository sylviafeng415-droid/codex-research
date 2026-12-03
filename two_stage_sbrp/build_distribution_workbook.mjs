import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';

const base=fileURLToPath(new URL('./results/distribution_types', import.meta.url));
const out=fileURLToPath(new URL('../outputs/distribution_types_20261127', import.meta.url));
await fs.mkdir(out,{recursive:true});
const p=JSON.parse(await fs.readFile(path.join(base,'workbook_payload.json'),'utf8'));
const design=JSON.parse(await fs.readFile(path.join(base,'design.json'),'utf8'));
const runs=JSON.parse(await fs.readFile(path.join(base,'全部运行记录.json'),'utf8'));
const wb=Workbook.create(),font='Arial Unicode MS';
const names=['类型对照','转换与形态','逐车参数','空间样本','全部求解记录','参数与假设'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
function col(i){let x=i+1,s='';while(x>0){x--;s=String.fromCharCode(65+x%26)+s;x=Math.floor(x/26);}return s;}
function setup(sh,title,last,rows){
  sh.showGridLines=false;const r=sh.getRange(`B2:${last}${rows}`);
  r.format.font={name:font,size:10,color:'#26394A'};r.format.rowHeight=24;r.format.verticalAlignment='center';
  sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#24465D'};
  sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#7C8F9F'}};
  sh.getRange('B2').format.rowHeight=30;
}
function table(sh,row,headers,data,widths){
  const end=col(headers.length),tail=row+data.length;
  sh.getRange(`B${row}:${end}${row}`).values=[headers];
  sh.getRange(`B${row}:${end}${row}`).format={fill:'#24465D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeight:40};
  if(data.length){
    sh.getRange(`B${row+1}:${end}${tail}`).values=data;
    sh.getRange(`B${row+1}:${end}${tail}`).format.numberFormat='0.00';
    sh.getRange(`B${row+1}:${end}${tail}`).format.horizontalAlignment='right';
    for(let i=2;i<=data.length;i+=2)sh.getRange(`B${row+i}:${end}${row+i}`).format.fill='#F1F5F8';
  }
  for(let i=0;i<headers.length;i++)sh.getRange(`${col(i+1)}${row}:${col(i+1)}${tail}`).format.columnWidth=widths?.[i]??21;
}
function text(sh,range){sh.getRange(range).format.horizontalAlignment='left';sh.getRange(range).format.numberFormat='General';}
function ints(sh,range){sh.getRange(range).format.numberFormat='0';}
function objects(sh,title,rows,options={}){
  const keys=Object.keys(rows[0]);setup(sh,title,col(keys.length),rows.length+7);
  table(sh,6,keys,rows.map(r=>keys.map(k=>r[k])),keys.map(k=>/顺序/.test(k)?60:/分布|方式/.test(k)?19:22));
  for(const [j,key]of keys.entries()){
    const range=`${col(j+1)}7:${col(j+1)}${rows.length+6}`;
    if(typeof rows[0][key]==='string')text(sh,range);
    if(/种子|人数|容量|组数|站点数|学校数/.test(key)&&typeof rows[0][key]==='number')ints(sh,range);
    if(/顺序/.test(key))sh.getRange(range).format.wrapText=true;
  }
  sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(options.freezeColumns??3);
  return keys;
}

const summary=sheets['类型对照'];setup(summary,'学生分布类型与校车接送方式对照','N',44);summary.tabColor='#24465D';
summary.getRange('B4').values=[[`固定区域${design.area_km2.toFixed(2)}km²；每类五套空间样本，每套三个排线种子。全部为模拟地址和代理校址。`]];
table(summary,6,['分布类型','容量/人','学生/人','名义密度/人每km²','门到门通勤/min','聚类通勤/min','聚类减门到门/min','空间间标准差/min','聚类较短组数','空间组数','门到门车辆/辆','聚类车辆/辆','聚类步行/min'],
  p.summary.map(r=>[r['分布类型'],r['容量_人'],r['学生人数'],r['密度_人每km2'],r['门到门通勤_min'],r['聚类通勤_min'],null,r['空间间标准差_min'],r['聚类较短组数'],r['空间组数'],r['门到门车辆数'],r['聚类车辆数'],r['聚类步行_min']]),
  [17,10,11,22,20,19,23,23,19,13,21,20,19]);
text(summary,'B7:B42');ints(summary,'C7:D42');ints(summary,'J7:K42');
for(let row=7;row<7+p.summary.length;row++)summary.getRange(`H${row}`).formulas=[[`=G${row}-F${row}`]];
summary.getRange('H7:H42').conditionalFormats.add('cellIs',{operator:'lessThan',formula:0,format:{fill:'#E1F1E7',font:{color:'#1B6440'}}});
summary.getRange('H7:H42').conditionalFormats.add('cellIs',{operator:'greaterThan',formula:0,format:{fill:'#FFF0DC',font:{color:'#975A18'}}});
summary.getRange('B44').values=[['负值表示聚类通勤较短。实际车辆数可变化；五套样本组数不是总体胜出概率。']];
summary.freezePanes.freezeRows(6);summary.freezePanes.freezeColumns(3);

const geo=sheets['转换与形态'];setup(geo,'采样转换区间与空间形态','J',76);
geo.getRange('B4').values=[['相邻人数之间变号仅表示采样区间；全部采样点同号时，不估计精确临界密度。']];
const ck=Object.keys(p.crossings[0]);table(geo,6,ck,p.crossings.map(r=>ck.map(k=>r[k])),[18,11,13,13,18,18,33]);
text(geo,`B7:B${6+p.crossings.length}`);text(geo,`H7:H${6+p.crossings.length}`);ints(geo,`C7:E${6+p.crossings.length}`);
const shapeRow=Math.max(20,6+p.crossings.length+6),effectRow=shapeRow+p.shape.length+6;
geo.getRange(`B${shapeRow-2}`).values=[['空间形态：五套学生样本的描述性均值']];
const sk=Object.keys(p.shape[0]);table(geo,shapeRow,sk,p.shape.map(r=>sk.map(k=>r[k])),[18,12,20,27,28,30,29,28]);
text(geo,`B${shapeRow+1}:B${shapeRow+p.shape.length}`);ints(geo,`C${shapeRow+1}:C${shapeRow+p.shape.length}`);
geo.getRange(`B${effectRow-2}`).values=[['相对均匀随机的配对变化：比较同空间种子的“聚类减门到门”差额。负值表示该差额更低。']];
const ek=Object.keys(p.contrasts[0]);table(geo,effectRow,ek,p.contrasts.map(r=>ek.map(k=>r[k])),[18,18,12,13,31,28,27,27,20]);
text(geo,`B${effectRow+1}:C${effectRow+p.contrasts.length}`);ints(geo,`D${effectRow+1}:E${effectRow+p.contrasts.length}`);ints(geo,`J${effectRow+1}:J${effectRow+p.contrasts.length}`);

const route=sheets['逐车参数'];const rk=objects(route,'178人、50座：三类分布的具体线路参数',p.routes,{freezeColumns:5});
route.getRange('B4').values=[['每个方案展示三个搜索种子中的最小通勤解；汇总表使用三次均值。完整线路顺序在右侧列。']];
route.getRange(`B7:${col(rk.length)}${p.routes.length+6}`).format.rowHeight=58;
const rate=col(rk.indexOf('载客率')+1);route.getRange(`${rate}7:${rate}${p.routes.length+6}`).format.numberFormat='0.0%';

const spatial=sheets['空间样本'];objects(spatial,'每套空间样本的配对结果',p.spatial,{freezeColumns:4});
spatial.getRange('B4').values=[['每行在同一套学生住址内平均三个搜索种子；保留搜索差额范围和实际用车数量。']];

const raw=sheets['全部求解记录'];
const fields=[['分布类型','distribution_family'],['空间种子','spatial_seed'],['学生人数','students'],['容量_人','capacity'],['服务方式','mode'],['搜索种子','solver_seed'],['上车站点','stops'],['车辆数','vehicles'],['平均步行_min','mean_walk_min'],['平均乘车含服务_min','mean_ride_min'],['平均通勤_min','mean_commute_min'],['最长乘车含服务_min','max_ride_min'],['最长步行_min','max_walk_min'],['车队里程_km','fleet_distance_km'],['车队纯行驶_min','fleet_driving_min'],['车队线路总时间_min','fleet_route_min'],['排线耗时_s','routing_seconds'],['核验通过','audit_passed']];
const rawRows=runs.map(r=>Object.fromEntries(fields.map(([label,key])=>[label,key==='distribution_family'?design.family_names[r[key]]:key==='mode'?(r[key]==='door'?'门到门':'聚类集合站点'):r[key]])));
objects(raw,'全部1080次求解运行记录',rawRows,{freezeColumns:5});
raw.getRange('B4').values=[['每次20轮×10蚂蚁；耗时受并行计算影响，不用于比较算法速度。']];

const params=sheets['参数与假设'];setup(params,'实验生成方式与固定参数','C',34);
params.getRange('B4').values=[['以下为求解参数快照；修改单元格不会重新生成学生或优化线路。']];
const parameters=[...p.parameters,
  ['四团中心局部坐标_m',JSON.stringify(design.geometry.clustered.centers_m)],
  ['带状中心线局部坐标_m',JSON.stringify([design.geometry.ribbon.start_m,design.geometry.ribbon.end_m])],
  ['源提交','b1b704708664d02e8e5ae1983028272e2b9667a9'],['源文件SHA-256',design.source_sha256]];
table(params,6,['参数','取值'],parameters,[26,110]);text(params,`B7:C${parameters.length+6}`);
params.getRange(`C7:C${parameters.length+6}`).format.wrapText=true;params.getRange(`B7:C${parameters.length+6}`).format.rowHeight=44;
params.getRange('B32').values=[['源数据：https://github.com/BUILTNYU/ShoolBusRouting_MixedRide/blob/master/Synthesized_StudentAddress/StudentsFinal.csv']];

wb.recalculate();
for(let i=0;i<p.summary.length;i++)if(Math.abs(summary.getRange(`H${7+i}`).values[0][0]-p.summary[i]['时间差_min'])>1e-7)throw new Error('Time difference mismatch');
const before=summary.getRange('G7').values[0][0],old=summary.getRange('H7').values[0][0];
summary.getRange('G7').values=[[before+1]];wb.recalculate();if(Math.abs(summary.getRange('H7').values[0][0]-old-1)>1e-7)throw new Error('Recalculation failed');
summary.getRange('G7').values=[[before]];wb.recalculate();
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:2000});
await fs.writeFile(path.join(out,'formula_scan.ndjson'),errors.ndjson);console.log(errors.ndjson);
for(const [sheetName,range]of [['类型对照','B2:N18'],['转换与形态','B2:I37'],['逐车参数','B2:M15'],['空间样本','B2:K15'],['全部求解记录','B2:M15'],['参数与假设','B2:C16']]){
  const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(path.join(out,'空间分布类型_校车实验结果.xlsx'));
console.log(JSON.stringify({rows:runs.length,sheets:names,out}));

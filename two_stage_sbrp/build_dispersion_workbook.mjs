import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';

const source=fileURLToPath(new URL('./results/dispersion_sensitivity', import.meta.url));
const out=fileURLToPath(new URL('../outputs/dispersion_sensitivity_20261130', import.meta.url));
await fs.mkdir(out,{recursive:true});
const p=JSON.parse(await fs.readFile(path.join(source,'workbook_payload.json'),'utf8'));
const design=JSON.parse(await fs.readFile(path.join(source,'design.json'),'utf8'));
const runs=JSON.parse(await fs.readFile(path.join(source,'全部启发式运行.json'),'utf8'));
const wb=Workbook.create(),font='Arial Unicode MS';
const names=['扩散与人数','精确小样本','空间样本','全部运行','精确逐组','示例线路','参数与假设'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
function col(i){let x=i+1,s='';while(x>0){x--;s=String.fromCharCode(65+x%26)+s;x=Math.floor(x/26);}return s;}
function table(sh,title,headers,data,widths){
  sh.showGridLines=false;const end=col(headers.length),last=data.length+6;
  const range=sh.getRange(`B2:${end}${last}`);range.format.font={name:font,size:10,color:'#26394A'};
  range.format.rowHeight=23;range.format.verticalAlignment='center';
  sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#24465D'};
  sh.getRange(`B2:${end}2`).format.borders={bottom:{style:'thin',color:'#7C8F9F'}};sh.getRange('B2').format.rowHeight=30;
  sh.getRange(`B6:${end}6`).values=[headers];
  sh.getRange(`B6:${end}6`).format={fill:'#24465D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeight:40};
  sh.getRange(`B7:${end}${last}`).values=data;sh.getRange(`B7:${end}${last}`).format.numberFormat='0.00';
  sh.getRange(`B7:${end}${last}`).format.horizontalAlignment='right';
  for(let i=2;i<=data.length;i+=2)sh.getRange(`B${6+i}:${end}${6+i}`).format.fill='#F1F5F8';
  for(let i=0;i<headers.length;i++)sh.getRange(`${col(i+1)}6:${col(i+1)}${last}`).format.columnWidth=widths?.[i]??22;
  sh.freezePanes.freezeRows(6);return last;
}
function text(sh,r){sh.getRange(r).format.horizontalAlignment='left';sh.getRange(r).format.numberFormat='General';}
function ints(sh,r){sh.getRange(r).format.numberFormat='0';}
function objects(sh,title,rows){
  const keys=Object.keys(rows[0]),last=table(sh,title,keys,rows.map(r=>keys.map(k=>r[k])),keys.map(k=>/顺序/.test(k)?60:/场景|方式|方法/.test(k)?23:24));
  for(let i=0;i<keys.length;i++){
    const key=keys[i],r=`${col(i+1)}7:${col(i+1)}${last}`;
    if(typeof rows[0][key]==='string')text(sh,r);
    if(typeof rows[0][key]==='number'&&/人数|容量|种子|组数|站点数|学校数/.test(key))ints(sh,r);
    if(/顺序/.test(key))sh.getRange(r).format.wrapText=true;
  }
  sh.freezePanes.freezeColumns(4);return {keys,last};
}
const main=sheets['扩散与人数'];main.tabColor='#24465D';
const last=table(main,'低人数与扩散尺度：校车接送对照',
  ['场景','容量/人','学生/人','密度/人每km²','门到门通勤/min','聚类通勤/min','聚类减门到门/min','空间间标准差/min','门到门较短组数','聚类较短组数','持平组数','绝对差额≤0.5min组数','门到门车辆/辆','聚类车辆/辆','聚类步行/min'],
  p.summary.map(r=>[r['场景'],r['容量_人'],r['学生人数'],r['密度_人每km2'],r['门到门通勤_min'],r['聚类通勤_min'],null,r['空间间标准差_min'],r['门到门较短组数'],r['聚类较短组数'],r['持平组数'],r['差额绝对值不超半分钟组数'],r['门到门车辆数'],r['聚类车辆数'],r['聚类步行_min']]),
  [24,11,11,20,21,20,23,24,22,21,15,26,21,20,20]);
main.getRange('B4').values=[['每格先平均三个搜索种子，再平均五套空间样本。时间差为负表示聚类较短；数学持平与半分钟内小差额分别统计。']];
text(main,`B7:B${last}`);ints(main,`C7:D${last}`);ints(main,`J7:M${last}`);
for(let i=7;i<=last;i++)main.getRange(`H${i}`).formulas=[[`=G${i}-F${i}`]];
main.getRange(`H7:H${last}`).conditionalFormats.add('cellIs',{operator:'lessThan',formula:0,format:{fill:'#E1F1E7',font:{color:'#1B6440'}}});
main.getRange(`H7:H${last}`).conditionalFormats.add('cellIs',{operator:'greaterThan',formula:0,format:{fill:'#FFF0DC',font:{color:'#975A18'}}});
main.freezePanes.freezeColumns(3);

const exact=sheets['精确小样本'];objects(exact,'5人与10人：固定站点、单车精确排线参照',p.exact);
exact.getRange('B4').values=[['精确优化上车与学校顺序，站点仍来自两阶段选站；不是整个选站问题的全局最优。25/50座在这些人数下均不绑定。']];
const spatial=sheets['空间样本'];objects(spatial,'每套空间样本的两种服务方式对照',p.spatial);
spatial.getRange('B4').values=[['同车数搜索子集仅作条件描述，不代表重新执行固定车队优化；空值表示没有同车数配对结果。']];
const precise=sheets['精确逐组'];objects(precise,'精确单车：各空间样本的配对结果',p.exact_pairs);
precise.getRange('B4').values=[['每个空间样本分别保留门到门和聚类的精确差额，并给出最好启发式解与精确值的距离。']];
const route=sheets['示例线路'];const info=objects(route,'10人单车示例：启发式与精确排线的逐车参数',p.routes);
route.getRange('B4').values=[['四团σ300m与斜带σ200m，空间种子20261127；完整场景线路、逐站日程及学生时间在复现包内。']];
route.getRange(`B7:${col(info.keys.length)}${info.last}`).format.rowHeight=58;
const rate=col(info.keys.indexOf('载客率')+1);route.getRange(`${rate}7:${rate}${info.last}`).format.numberFormat='0.0%';

const raw=sheets['全部运行'];
const display=new Map(design.configurations.map(c=>[c.key,c.name]));
const fields=[['场景','configuration'],['空间种子','spatial_seed'],['学生人数','students'],['容量/人','capacity'],['服务方式','mode'],['搜索种子','solver_seed'],['站点数','stops'],['车辆数','vehicles'],['平均步行/min','mean_walk_min'],['平均乘车含服务/min','mean_ride_min'],['平均通勤/min','mean_commute_min'],['最长乘车含服务/min','max_ride_min'],['车队里程/km','fleet_distance_km'],['车队纯行驶/min','fleet_driving_min'],['车队线路时间/min','fleet_route_min'],['排线耗时/s','routing_seconds'],['核验通过','audit_passed']];
const rawRows=runs.map(r=>Object.fromEntries(fields.map(([label,key])=>[label,key==='configuration'?display.get(r[key]):key==='mode'?(r[key]==='door'?'门到门':'聚类集合站点'):r[key]])));
objects(raw,'全部4860次启发式求解记录',rawRows);
raw.getRange('B4').values=[['每次20轮×10蚂蚁，三个搜索种子；360份精确参照另表记录。运行耗时受并行计算影响。']];
const params=sheets['参数与假设'];
const values=[...p.parameters,['源数据','BUILTNYU/ShoolBusRouting_MixedRide；StudentsFinal.csv；提交 b1b704708664d02e8e5ae1983028272e2b9667a9'],['源文件SHA-256',design.source_sha256]];
table(params,'固定参数与解释范围',['参数','取值'],values,[27,115]);
text(params,`B7:C${values.length+6}`);params.getRange(`C7:C${values.length+6}`).format.wrapText=true;params.getRange(`B7:C${values.length+6}`).format.rowHeight=44;
params.getRange('B4').values=[['此表为求解快照；更改单元格不会重新生成学生或优化线路。']];
params.getRange('B28').values=[['源数据：https://github.com/BUILTNYU/ShoolBusRouting_MixedRide/blob/master/Synthesized_StudentAddress/StudentsFinal.csv']];

wb.recalculate();
for(let i=0;i<p.summary.length;i++)if(Math.abs(main.getRange(`H${i+7}`).values[0][0]-p.summary[i]['时间差_min'])>1e-7)throw new Error('Formula mismatch');
const prior=main.getRange('G7').values[0][0],old=main.getRange('H7').values[0][0];
main.getRange('G7').values=[[prior+1]];wb.recalculate();if(Math.abs(main.getRange('H7').values[0][0]-old-1)>1e-7)throw new Error('Recalculation failed');
main.getRange('G7').values=[[prior]];wb.recalculate();
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:2000});
await fs.writeFile(path.join(out,'formula_scan.ndjson'),errors.ndjson);console.log(errors.ndjson);
for(const [sheetName,range]of [['扩散与人数','B2:K20'],['精确小样本','B2:M18'],['空间样本','B2:M15'],['全部运行','B2:M15'],['精确逐组','B2:K15'],['示例线路','B2:M14'],['参数与假设','B2:C16']]){
  const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(path.join(out,'低人数与扩散_校车实验结果.xlsx'));
console.log(JSON.stringify({out,heuristicRuns:runs.length,exactReferences:p.validation.saved_exact_reference_solutions_checked,sheets:names}));

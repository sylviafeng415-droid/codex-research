import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';

const root=fileURLToPath(new URL('./', import.meta.url));
const results=path.join(root,'results/address_density');
const destination=fileURLToPath(new URL('../outputs/address_density_20261127', import.meta.url));
await fs.mkdir(destination,{recursive:true});
const payload=JSON.parse(await fs.readFile(path.join(results,'workbook_payload.json'),'utf8'));
const design=JSON.parse(await fs.readFile(path.join(results,'design.json'),'utf8'));
const runs=JSON.parse(await fs.readFile(path.join(results,'全部运行结果.json'),'utf8')).map(x=>({...x,budget:'20轮×10蚂蚁'}));
for(const cap of [25,50]){
  const extra=JSON.parse(await fs.readFile(path.join(results,`longer_search/baseline_C${cap}/runs.json`),'utf8'));
  runs.push(...extra.map(x=>({...x,budget:'60轮×30蚂蚁'})));
}
const source=JSON.parse(await fs.readFile(path.join(results,'baseline_C25/N178_cluster/instance.json'),'utf8')).students;
const wb=Workbook.create();
const names=['结果汇总','逐车参数','空间分布对照','全部运行记录','参数与假设','学生与校址'];
const sheets=Object.fromEntries(names.map(name=>[name,wb.worksheets.add(name)]));
const font='Arial Unicode MS';
function col(index){let x=index+1,s='';while(x>0){x--;s=String.fromCharCode(65+x%26)+s;x=Math.floor(x/26);}return s;}
function base(sheet,title,lastCol,lastRow){
  sheet.showGridLines=false;
  const range=sheet.getRange(`B2:${lastCol}${lastRow}`);
  range.format.font={name:font,size:10,color:'#243447'};
  range.format.verticalAlignment='center';range.format.rowHeight=23;
  sheet.getRange(`B2:${lastCol}2`).format.borders={bottom:{style:'thin',color:'#6F8495'}};
  sheet.getRange('B2').values=[[title]];sheet.getRange('B2').format.font={name:font,size:14,bold:true,color:'#17354D'};
  sheet.getRange('B2').format.rowHeight=29;
  sheet.getRange(`B3:${lastCol}${lastRow}`).format.columnWidth=15;
}
function table(sheet,row,headers,data,widths){
  const end=col(headers.length);
  sheet.getRange(`B${row}:${end}${row}`).values=[headers];
  const h=sheet.getRange(`B${row}:${end}${row}`);
  h.format={fill:'#24465D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},
    wrapText:true,horizontalAlignment:'center',verticalAlignment:'center',rowHeight:38};
  if(data.length){
    sheet.getRange(`B${row+1}:${end}${row+data.length}`).values=data;
    sheet.getRange(`B${row+1}:${end}${row+data.length}`).format.numberFormat='0.00';
    sheet.getRange(`B${row+1}:${end}${row+data.length}`).format.horizontalAlignment='right';
    for(let i=1;i<=data.length;i++)if(i%2===0)sheet.getRange(`B${row+i}:${end}${row+i}`).format.fill='#F1F5F8';
  }
  for(let i=0;i<headers.length;i++)sheet.getRange(`${col(i+1)}${row}:${col(i+1)}${row+data.length}`).format.columnWidth=widths?.[i]??16;
}
function plain(sheet,range){sheet.getRange(range).format.horizontalAlignment='left';sheet.getRange(range).format.numberFormat='General';}
function integers(sheet,range){sheet.getRange(range).format.numberFormat='0';}

const sum=sheets['结果汇总'];base(sum,'仓库地址支持的校车接送对照实验','M',46);sum.tabColor='#24465D';
sum.getRange('B4').values=[[`固定区域 ${design.area_km2.toFixed(2)} km²，三处代理校址，全部普通学生；结果为坐标距离模型的求解快照`]];
sum.getRange('B5').values=[['原始178人基准：20轮×10蚂蚁，三个搜索种子均值']];
table(sum,6,['容量/人','服务方式','学生/人','上车点/个','车辆/辆','平均步行/min','平均乘车含服务/min','平均通勤/min','车队里程/km','车队纯行驶/min','车队线路时间/min'],
  payload.baseline.map(r=>[r['容量_人'],r['服务方式'],r['学生人数'],r['上车点均值'],r['车辆数均值'],r['平均步行_min'],r['平均乘车含服务_min'],null,r['平均车队里程_km'],r['平均车队纯行驶_min'],r['平均车队线路总时间_min']]),
  [9,18,9,11,10,14,18,15,15,18,19]);
for(let i=7;i<=10;i++)sum.getRange(`I${i}`).formulas=[[`=SUM(G${i}:H${i})`]];
plain(sum,'C7:C10');integers(sum,'B7:B10');integers(sum,'D7:E10');
sum.getRange('B12').values=[['密度扫描：五套生成住址，每套三个搜索种子；先组内平均，再按空间分布等权平均']];
table(sum,14,['容量/人','学生/人','密度/人每km²','门到门通勤/min','聚类通勤/min','聚类减门到门/min','相对时间变化','聚类较短组数','空间组数','空间间标准差/min','门到门车辆/辆','聚类车辆/辆'],
  payload.summary.map(r=>[r['容量_人'],r['学生人数'],r['密度_人每km2'],r['门到门平均通勤_min'],r['聚类平均通勤_min'],null,null,r['聚类较短组数'],r['空间组数'],r['空间间标准差_min'],r['门到门车辆数均值'],r['聚类车辆数均值']]),
  [9,10,17,18,17,20,17,16,12,20,18,17]);
for(let i=15;i<15+payload.summary.length;i++){
  sum.getRange(`G${i}:H${i}`).formulas=[[`=F${i}-E${i}`,`=G${i}/E${i}`]];
}
integers(sum,'B15:C30');integers(sum,'I15:J30');sum.getRange('H15:H30').format.numberFormat='0.0%';
sum.getRange('G15:G30').conditionalFormats.add('cellIs',{operator:'lessThan',formula:0,format:{fill:'#E1F1E7',font:{color:'#1B6440'}}});
sum.getRange('G15:G30').conditionalFormats.add('cellIs',{operator:'greaterThan',formula:0,format:{fill:'#FFF0DC',font:{color:'#975A18'}}});
sum.getRange('B32').values=[['时间差为负表示聚类通勤较短；五套空间分布的组数不是总体胜出概率。']];
sum.getRange('B33').values=[['实际车辆数可变化；无真实道路、车场段或90分钟乘车上限。']];
sum.getRange('B35').values=[['原始178人更长搜索检查：学生、选站和服务参数保持一致']];
table(sum,36,['容量/人','服务方式','搜索预算','平均通勤/min','最短种子/min','最长种子/min'],
  payload.budget.map(r=>[r['容量_人'],r['服务方式'],r['搜索预算'],r['平均通勤_min'],r['最短种子通勤_min'],r['最长种子通勤_min']]),[9,18,20,18,17,17]);
plain(sum,'C37:D44');integers(sum,'B37:B44');

const routes=sheets['逐车参数'];const routeKeys=Object.keys(payload.routes[0]);
base(routes,'原始178人逐车参数：每个方案展示三个种子中的最小通勤解',col(routeKeys.length),payload.routes.length+7);
routes.getRange('B4').values=[['此表使用20轮×10蚂蚁；与汇总表的三次均值区分。上车、下客服务均计入线路时间。']];
table(routes,6,routeKeys,payload.routes.map(r=>routeKeys.map(k=>r[k])),routeKeys.map(k=>/顺序/.test(k)?60:/服务方式/.test(k)?18:18));
for(const key of ['服务方式','线路','上车顺序','学校顺序']){const i=routeKeys.indexOf(key)+1;plain(routes,`${col(i)}7:${col(i)}${payload.routes.length+6}`);}
const orderCol=col(routeKeys.indexOf('上车顺序')+1);
routes.getRange(`${orderCol}7:${orderCol}${payload.routes.length+6}`).format.wrapText=true;
routes.getRange(`B7:${col(routeKeys.length)}${payload.routes.length+6}`).format.rowHeight=58;
for(const key of ['容量_人','展示种子','服务人数_人','上车站点数','学校数']){const i=routeKeys.indexOf(key)+1;integers(routes,`${col(i)}7:${col(i)}${payload.routes.length+6}`);}
const rateCol=col(routeKeys.indexOf('载客率')+1);routes.getRange(`${rateCol}7:${rateCol}${payload.routes.length+6}`).format.numberFormat='0.0%';
routes.freezePanes.freezeRows(6);routes.freezePanes.freezeColumns(4);

const space=sheets['空间分布对照'];const sk=Object.keys(payload.spatial[0]);
base(space,'各空间分布的配对结果',col(sk.length),payload.spatial.length+7);
space.getRange('B4').values=[['每行对应一套住址、一个人数和容量；时间为三个搜索种子的均值。']];
table(space,6,sk,payload.spatial.map(r=>sk.map(k=>r[k])),sk.map(k=>/种子/.test(k)?15:20));
for(let i=7;i<payload.spatial.length+7;i++)space.getRange(`H${i}`).formulas=[[`=G${i}-F${i}`]];
integers(space,`B7:D${payload.spatial.length+6}`);space.freezePanes.freezeRows(6);space.freezePanes.freezeColumns(4);

const raw=sheets['全部运行记录'];
const runFields=[['场景','label'],['空间种子','spatial_seed'],['人数','students'],['容量','capacity'],['服务方式','mode'],['搜索种子','solver_seed'],['搜索预算','budget'],['上车点','stops'],['车辆','vehicles'],['平均步行_min','mean_walk_min'],['平均乘车含服务_min','mean_ride_min'],['平均通勤_min','mean_commute_min'],['最长乘车含服务_min','max_ride_min'],['最长步行_min','max_walk_min'],['车队里程_km','fleet_distance_km'],['车队纯行驶_min','fleet_driving_min'],['车队线路总时间_min','fleet_route_min'],['排线耗时_s','routing_seconds'],['核验通过','audit_passed']];
base(raw,'全部求解运行记录',col(runFields.length),runs.length+7);
raw.getRange('B4').values=[[`主实验${design.expected_runs}次；更长搜索12次。运行耗时受并行计算影响，不用于比较算法速度。`]];
table(raw,6,runFields.map(x=>x[0]),runs.map(r=>runFields.map(([_,k])=>r[k]===null?'原始基准':k==='mode'?(r[k]==='door'?'门到门':'聚类集合站点'):r[k])),runFields.map(([k])=>k==='场景'?23:k==='搜索预算'||k==='服务方式'?20:20));
for(const c of ['B','C','F','H','T'])plain(raw,`${c}7:${c}${runs.length+6}`);
integers(raw,`D7:E${runs.length+6}`);integers(raw,`G7:G${runs.length+6}`);integers(raw,`I7:J${runs.length+6}`);
raw.freezePanes.freezeRows(6);raw.freezePanes.freezeColumns(5);

const inputs=sheets['参数与假设'];base(inputs,'数据来源与固定实验假设','C',34);
inputs.getRange('B4').values=[['参数为求解记录；修改这里不会自动重新排线。']];
table(inputs,6,['参数','取值'],payload.parameters,[24,100]);
inputs.getRange(`C7:C${payload.parameters.length+6}`).format.wrapText=true;
inputs.getRange(`B7:C${payload.parameters.length+6}`).format.rowHeight=44;
plain(inputs,`B7:C${payload.parameters.length+6}`);
inputs.getRange('B32').values=[['源数据：https://github.com/BUILTNYU/ShoolBusRouting_MixedRide/blob/master/Synthesized_StudentAddress/StudentsFinal.csv']];
inputs.getRange('B33').values=[[`源提交：b1b704708664d02e8e5ae1983028272e2b9667a9；SHA-256：${design.source_sha256}`]];
inputs.freezePanes.freezeRows(6);
const address=sheets['学生与校址'];base(address,'原始合成学生坐标与代理校址','M',source.length+7);
address.getRange('B4').values=[['校址取原各校学生坐标中位数；学生来源见参数与假设。']];
const originalHeaders=['学生编号','学校编号','经度','纬度','局部x_m','局部y_m','步行速度_m_s'];
table(address,6,originalHeaders,source.map(s=>[s.id,s.school,s.lon,s.lat,s.x,s.y,s.walking_speed]),[15,18,19,19,19,19,20]);
address.getRange('J6:L6').values=[['代理学校编号','局部x_m','局部y_m']];
address.getRange('J7:L9').values=design.schools.map((sc,i)=>[sc,...design.school_xy[i]]);
address.getRange('J6:L6').format={fill:'#24465D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},rowHeight:38};
address.getRange('J6:L9').format.columnWidth=20;address.getRange('K7:L9').format.numberFormat='0.00';
integers(address,`B7:B${source.length+6}`);plain(address,`C7:C${source.length+6}`);
address.getRange(`D7:E${source.length+6}`).format.numberFormat='0.000000';
address.freezePanes.freezeRows(6);

wb.recalculate();
for(let i=0;i<payload.baseline.length;i++){
  const actual=sum.getRange(`I${i+7}`).values[0][0];
  if(Math.abs(actual-payload.baseline[i]['平均通勤_min'])>1e-7)throw new Error('Baseline formula mismatch');
}
for(let i=0;i<payload.summary.length;i++){
  const actual=sum.getRange(`G${i+15}`).values[0][0];
  if(Math.abs(actual-payload.summary[i]['聚类减门到门均值_min'])>1e-7)throw new Error('Density difference mismatch');
}
const before=sum.getRange('G7').values[0][0],oldTotal=sum.getRange('I7').values[0][0];
sum.getRange('G7').values=[[before+1]];wb.recalculate();
if(Math.abs(sum.getRange('I7').values[0][0]-oldTotal-1)>1e-7)throw new Error('Formula does not recalculate');
sum.getRange('G7').values=[[before]];wb.recalculate();
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:2000});
await fs.writeFile(path.join(destination,'formula_scan.ndjson'),errors.ndjson);
console.log(errors.ndjson);
for(const [name,range] of [['结果汇总','B2:M30'],['逐车参数','B2:M14'],['空间分布对照','B2:J14'],['全部运行记录','B2:M14'],['参数与假设','B2:C15'],['学生与校址','B2:L14']]){
  const png=await wb.render({sheetName:name,range,scale:1.25,format:'png'});
  await fs.writeFile(path.join(destination,`${name}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(path.join(destination,'仓库地址_密度与车型实验结果.xlsx'));
console.log(JSON.stringify({output:destination,rows:runs.length,sheets:names}));

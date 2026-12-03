import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';

const root=fileURLToPath(new URL('./results/cost_time_tradeoff', import.meta.url));
const out=fileURLToPath(new URL('../outputs/cost_time_tradeoff_20261130', import.meta.url));
await fs.mkdir(out,{recursive:true});
const p=JSON.parse(await fs.readFile(path.join(root,'workbook_payload.json'),'utf8'));
const wb=Workbook.create(),font='Arial Unicode MS';
const names=['结果对照','逐车参数','学生时间','模式对照','搜索稳健性','参数与假设'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
function col(i){let x=i+1,s='';while(x>0){x--;s=String.fromCharCode(65+x%26)+s;x=Math.floor(x/26);}return s;}
function setup(sh,title,last,lastRow){sh.showGridLines=false;const r=sh.getRange(`B2:${last}${lastRow}`);r.format.font={name:font,size:10,color:'#273A4A'};r.format.rowHeight=24;r.format.verticalAlignment='center';sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#24465D'};sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#8193A0'}};sh.getRange('B2').format.rowHeight=30;}
function table(sh,row,headers,data,widths,start=1){const end=col(start+headers.length-1),begin=col(start),last=row+data.length;sh.getRange(`${begin}${row}:${end}${row}`).values=[headers];sh.getRange(`${begin}${row}:${end}${row}`).format={fill:'#24465D',font:{name:font,size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:40};sh.getRange(`${begin}${row+1}:${end}${last}`).values=data;sh.getRange(`${begin}${row+1}:${end}${last}`).format.numberFormat='0.00';sh.getRange(`${begin}${row+1}:${end}${last}`).format.horizontalAlignment='right';for(let i=2;i<=data.length;i+=2)sh.getRange(`${begin}${row+i}:${end}${row+i}`).format.fill='#F1F5F8';for(let i=0;i<headers.length;i++)sh.getRange(`${col(start+i)}${row}:${col(start+i)}${last}`).format.columnWidth=widths?.[i]??22;return last;}
function text(sh,r){sh.getRange(r).format.horizontalAlignment='left';sh.getRange(r).format.numberFormat='General';}
function ints(sh,r){sh.getRange(r).format.numberFormat='0';}
function objectTable(sh,title,rows){const keys=Object.keys(rows[0]);setup(sh,title,col(keys.length),rows.length+7);const last=table(sh,6,keys,rows.map(r=>keys.map(k=>r[k])),keys.map(k=>/顺序/.test(k)?60:/方案|模式|目标/.test(k)?22:24));for(let i=0;i<keys.length;i++){const range=`${col(i+1)}7:${col(i+1)}${last}`;if(typeof rows[0][keys[i]]==='string')text(sh,range);if(typeof rows[0][keys[i]]==='number'&&/容量|人数|用车|组数|次数|站数|学校数/.test(keys[i]))ints(sh,range);if(/装载率|容量利用率/.test(keys[i]))sh.getRange(range).format.numberFormat='0.0%';if(/顺序/.test(keys[i]))sh.getRange(range).format.wrapText=true;}sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(4);return {keys,last};}

const params=sheets['参数与假设'];setup(params,'求解参数与费用重算口径','F',35);
params.getRange('B4').values=[['调整费用只重算已选线路的账面值；需重新运行Python才能更新线路选择。']];
const keys=['固定费用f_元每车次','里程费用c_元每km','步行倍数η','车队上限_辆'];
const drivers=keys.map(k=>[k,p.parameters.find(([key])=>key===k)[1]]);
table(params,6,['费用与约束','求解时取值'],drivers,[32,22]);text(params,'B7:B10');ints(params,'C10');
params.getRange('D6:D35').format.columnWidth=3;
const detail=p.parameters.filter(([k])=>!keys.includes(k));
table(params,6,['参数或来源','说明'],detail,[32,115],4);text(params,`E7:F${6+detail.length}`);
params.getRange(`F7:F${6+detail.length}`).format.wrapText=true;params.getRange(`E7:F${6+detail.length}`).format.rowHeight=44;
params.getRange(`E${detail.length+9}`).values=[['源数据：https://github.com/BUILTNYU/ShoolBusRouting_MixedRide/blob/master/Synthesized_StudentAddress/StudentsFinal.csv']];
params.freezePanes.freezeRows(6);

const main=sheets['结果对照'];setup(main,'运营成本与学生时间：178名学生的方案对照','O',35);main.tabColor='#24465D';
main.getRange('B4').values=[['示例折中权重β=0.5元/(人·min)，未经现实标定；成本覆盖首站至末校服务段，无车场段。']];
const representatives=p.summary.filter(r=>r['时间权重_元每人min']===null||r['时间权重_元每人min']===0||r['时间权重_元每人min']===.5);
table(main,6,['容量/人','目标设置','站点模式','实际用车/辆','车队里程/km','平均容量利用率','运营成本/元','人均乘车含服务/min','人均通勤/min','最长个体乘车/min','里程加权装载率'],representatives.map(r=>[r['容量_人'],r['方案'],r['站点模式'],r['实际用车_辆'],r['车队里程_km'],r['平均容量利用率'],null,r['人均乘车含服务_min'],r['人均通勤_min'],r['最长个体乘车含服务_min'],r['里程加权装载率']]),[11,23,19,17,20,22,20,26,22,25,24]);
for(let i=7;i<=12;i++)main.getRange(`H${i}`).formulas=[[`=E${i}*'参数与假设'!$C$7+F${i}*'参数与假设'!$C$8`]];
text(main,'C7:D12');ints(main,'B7:B12');ints(main,'E7:E12');main.getRange('G7:G12').format.numberFormat='0.0%';main.getRange('L7:L12').format.numberFormat='0.0%';
main.getRange('B15').values=[['完整权重扫描：每个目标在门到门与集合站点两套候选布局中择优']];
table(main,17,['容量/人','求解目标','站点模式','时间系数β','车辆/辆','里程/km','容量利用率','运营成本/元','总乘车/人min','总步行/人min','广义时间S/人min','时间折算成本/元','加权目标J','目标单位'],p.summary.map(r=>[r['容量_人'],r['方案'],r['站点模式'],r['时间权重_元每人min']===null?'不适用':r['时间权重_元每人min'],r['实际用车_辆'],r['车队里程_km'],r['平均容量利用率'],null,r['学生总乘车_人min'],r['学生总步行_人min'],null,null,null,r['目标单位']]),[11,23,19,18,15,20,22,20,23,23,24,25,23,16]);
for(let i=0;i<p.summary.length;i++){const row=18+i,r=p.summary[i];main.getRange(`I${row}`).formulas=[[`=F${row}*'参数与假设'!$C$7+G${row}*'参数与假设'!$C$8`]];main.getRange(`L${row}`).formulas=[[`=J${row}+'参数与假设'!$C$9*K${row}`]];if(r['时间权重_元每人min']===null){main.getRange(`N${row}`).formulas=[[`=L${row}`]];}else{main.getRange(`M${row}`).formulas=[[`=E${row}*L${row}`]];main.getRange(`N${row}`).formulas=[[`=SUM(I${row},M${row})`]];}}
text(main,'C18:D31');text(main,'O18:O31');ints(main,'B18:B31');ints(main,'F18:F31');main.getRange('H18:H31').format.numberFormat='0.0%';
main.getRange('B34').values=[['最长乘车含本人上下车服务；容量利用率=178/(车辆×座位)，里程加权装载率另计。费用重算不自动重新排线。']];

const route=sheets['逐车参数'];const info=objectTable(route,'全部所选方案的逐车运行与成本参数',p.routes);route.getRange('B4').values=[['同一线路编号在不同容量、目标方案内分别使用；完整上车顺序、学校顺序与人数在右侧列。']];route.getRange(`B7:${col(info.keys.length)}${info.last}`).format.rowHeight=58;
const students=sheets['学生时间'];objectTable(students,'全部所选方案的学生时间与站点对应',p.students);students.getRange('B4').values=[['每个方案覆盖相同178人；乘车含服务时间从本人上车站到达至本校下客服务结束。']];
const modes=sheets['模式对照'];objectTable(modes,'两套固定站点布局的结果对照',p.all_modes);modes.getRange('B4').values=[['门到门和集合站点分别优化，再按同一加权目标选择；不是连续站点位置的联合优化。']];
const robustness=sheets['搜索稳健性'];objectTable(robustness,'三次独立搜索与共同候选池选择',p.robustness);robustness.getRange('B4').values=[['均值和标准差来自三个排线种子，不是三套学生分布；时间优先目标值单位为人min，其余为情景元。']];

wb.recalculate();
for(let i=0;i<representatives.length;i++)if(Math.abs(main.getRange(`H${7+i}`).values[0][0]-representatives[i]['运营成本合计_元'])>1e-6)throw new Error('Cost formula mismatch');
for(let i=0;i<p.summary.length;i++)if(Math.abs(main.getRange(`N${18+i}`).values[0][0]-p.summary[i]['加权目标值'])>1e-6)throw new Error('Weighted objective mismatch');
const old=params.getRange('C7').values[0][0],original=main.getRange('H7').values[0][0],vehicles=main.getRange('E7').values[0][0];
params.getRange('C7').values=[[old+10]];wb.recalculate();if(Math.abs(main.getRange('H7').values[0][0]-original-10*vehicles)>1e-6)throw new Error('Cost recalculation failed');params.getRange('C7').values=[[old]];wb.recalculate();
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:20},maxChars:2000});await fs.writeFile(path.join(out,'formula_scan.ndjson'),errors.ndjson);console.log(errors.ndjson);
for(const [sheetName,range]of [['结果对照','B2:L12'],['逐车参数','B2:N15'],['学生时间','B2:K15'],['模式对照','B2:M15'],['搜索稳健性','B2:J15'],['参数与假设','B2:F17']]){const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(path.join(out,'运营成本与学生时间_联合优化结果.xlsx'));console.log(JSON.stringify({out,plans:p.summary.length,vehicleRows:p.routes.length,studentRows:p.students.length}));

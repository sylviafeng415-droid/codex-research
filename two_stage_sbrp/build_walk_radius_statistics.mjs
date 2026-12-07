import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const here=path.dirname(fileURLToPath(import.meta.url));
const input=process.argv[2]||path.join(here,'results/walk_radius_statistics_20261207/workbook_data.json');
const out=process.argv[3]||path.resolve(here,'../outputs/walk_radius_statistics_20261207');
const filename=process.argv[4]||'走行上限_接送与运营统计.xlsx';
await fs.mkdir(out,{recursive:true});
const data=JSON.parse(await fs.readFile(input,'utf8'));
const wb=Workbook.create(),font='Helvetica Neue';
const names=['方案汇总','接送方式分组','学生明细','车辆明细','指标口径'];
const sheets=Object.fromEntries(names.map(n=>[n,wb.worksheets.add(n)]));
function col(n){let s='';for(;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
function base(name,title,last,end){
 const sh=sheets[name];sh.showGridLines=false;sh.getRange('A1').format.columnWidth=2.83203125;
 sh.getRange('B2:'+last+end).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center',columnWidth:16};
 sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#233B50'};
 sh.getRange('B2:'+last+'2').format.borders={bottom:{style:'thin',color:'#B6C6D0'}};
 sh.getRange('B2').format.rowHeight=23;sh.getRange('B3').values=[[name]];return sh;
}
function header(sh,row,labels){
 const r='B'+row+':'+col(labels.length+1)+row;sh.getRange(r).values=[labels];
 sh.getRange(r).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true,color:'#233B50'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:30};
}
function raw(name,title,records,note){
 const keys=Object.keys(records[0]),last=col(keys.length+1),end=records.length+7,sh=base(name,title,last,end);
 sh.getRange('B5').values=[[note]];header(sh,7,keys);
 sh.getRange('B8:'+last+end).values=records.map(r=>keys.map(k=>r[k]??null));
 sh.getRange('B8:'+last+end).format={horizontalAlignment:'right',numberFormat:'0.00',font:{name:font,size:10,color:'#233B50'}};
 const ids=new Set(['选中布局','学生编号','线路','学校','接送方式','上车顺序','学校顺序']);
 keys.forEach((k,j)=>{
  const c=col(j+2),r=sh.getRange(c+'8:'+c+end);sh.getRange(c+'7:'+c+end).format.columnWidth=/顺序/.test(k)?58:20;
  if(ids.has(k)){r.format.numberFormat='@';r.format.horizontalAlignment='left';}
  if(/利用率|装载率/.test(k))r.format.numberFormat='0.0%';
  if(/人数|走行上限_m|上车点$|容量_人|学校数|上车站数|集合站数|到户点数/.test(k))r.format.numberFormat='0';
 });
 sh.freezePanes.freezeRows(7);sh.freezePanes.freezeColumns(4);
 return {sh,keys,end,range:(key,a,b)=>"'"+name+"'!$"+col(keys.indexOf(key)+2)+'$'+a+':$'+col(keys.indexOf(key)+2)+'$'+b};
}
const pupils=raw('学生明细','学生走行与乘车明细',data.students,'来源：已归档的逐生运行记录');
const vehicles=raw('车辆明细','车辆运营与线路明细',data.vehicles,'来源：已归档的逐车运行记录');
function bounds(records,cap){
 const indices=records.map((r,i)=>r['走行上限_m']===cap?i:-1).filter(i=>i>=0);
 const a=Math.min(...indices)+8,b=Math.max(...indices)+8;if(b-a+1!==indices.length)throw Error('Noncontiguous scenario');return [a,b];
}
for(let r=8;r<=pupils.end;r++){
 pupils.sh.getRange('N'+r).formulas=[['=IF(H'+r+'>=2,"集合站","门到门")']];
 pupils.sh.getRange('O'+r).formulas=[['=L'+r+'-INDEX($L$8:$L$185,MATCH(D'+r+',$D$8:$D$185,0))']];
}
const sum=base('方案汇总','各走行上限的接送与运营统计','L',30);
sum.getRange('B5').values=[['178名学生']];sum.getRange('D5').values=[['25座车辆']];sum.getRange('F5').values=[['线路≤30分钟']];sum.getRange('I5').values=[['里程'+(data.cost_parameters?.variable_per_km??20)+'元/km']];
for(const [r,label]of [[6,'接送人数与运营成本'],[18,'走行与学生出行时间']]){
 sum.getRange('B'+r+':L'+r).format.fill='#E7EEF3';sum.getRange('B'+r).values=[[label]];sum.getRange('B'+r).format.font.bold=true;
}
header(sum,7,['走行上限\nm','学生总数','门到门人数','集合站人数','集合站占比','实际用车\n辆','车队里程\nkm','运营成本\n假定元','平均每车成本\n假定元','容量利用率','平均每生成本\n假定元']);
header(sum,20,['走行上限\nm','平均走行\nm','最大走行\nm','P95走行\nm','平均走行\nmin','平均乘车\nmin','最长乘车\nmin','平均出行\nmin','最大出行\nmin','P95出行\nmin','最长线路\nmin']);
for(const r of ['B8:L16','B21:L29']){sum.getRange(r).format.horizontalAlignment='right';sum.getRange(r).format.numberFormat='#,##0.00';}
for(const r of ['B8:E16','G8:G16','B21:B29'])sum.getRange(r).format.numberFormat='0';
for(const r of ['F8:F16','K8:K16'])sum.getRange(r).format.numberFormat='0.0%';
const group=base('接送方式分组','按上车方式分组的学生统计','L',25);
group.getRange('B5').values=[['集合站服务人数≥2；费用按完整方案统计']];
header(group,7,['走行上限\nm','上车方式','学生人数','人数占比','平均走行\nm','最大走行\nm','平均乘车\nmin','最长乘车\nmin','平均出行\nmin','最大出行\nmin','平均走行\nmin']);
group.getRange('B8:L25').format.horizontalAlignment='right';group.getRange('B8:L25').format.numberFormat='0.00';
group.getRange('B8:D25').format.numberFormat='0';group.getRange('C8:C25').format.horizontalAlignment='left';group.getRange('C8:C25').format.numberFormat='@';
group.getRange('E8:E25').format.numberFormat='0.0%';group.freezePanes.freezeRows(7);group.freezePanes.freezeColumns(3);
for(let i=0;i<data.summary.length;i++){
 const rec=data.summary[i],cap=rec['走行上限_m'],[ps,pe]=bounds(data.students,cap),[vs,ve]=bounds(data.vehicles,cap),r=i+8,t=i+21;
 const P=k=>pupils.range(k,ps,pe),V=k=>vehicles.range(k,vs,ve);
 sum.getRange('B'+r).values=[[cap]];
 const top=['=COUNTA('+P('学生编号')+')','=COUNTIFS('+P('接送方式')+',"门到门")','=COUNTIFS('+P('接送方式')+',"集合站")',
  '=IFERROR(E'+r+'/C'+r+',"n.a.")','=COUNTA('+V('线路')+')','=SUM('+V('行驶距离_km')+')','=SUM('+V('运营成本_元')+')',
  '=IFERROR(I'+r+'/G'+r+',"n.a.")','=IFERROR(C'+r+'/SUM('+V('容量_人')+'),"n.a.")','=IFERROR(I'+r+'/C'+r+',"n.a.")'];
 sum.getRange('C'+r+':L'+r).formulas=[top];sum.getRange('B'+t).formulas=[['=B'+r]];
 sum.getRange('C'+t+':L'+t).formulas=[[
  '=AVERAGE('+P('走行距离_m')+')','=MAX('+P('走行距离_m')+')','=PERCENTILE.INC('+P('走行距离_m')+',0.95)',
  '=AVERAGE('+P('走行_min')+')','=AVERAGE('+P('乘车_min')+')','=MAX('+P('乘车_min')+')',
  '=AVERAGE('+P('通勤_min')+')','=MAX('+P('通勤_min')+')','=PERCENTILE.INC('+P('通勤_min')+',0.95)','=MAX('+V('线路总时间_min')+')']];
 for(let m=0;m<2;m++){
  const g=8+i*2+m,mode=m===0?'门到门':'集合站';group.getRange('B'+g+':C'+g).values=[[cap,mode]];
  group.getRange('D'+g).formulas=[['=COUNTIFS('+P('接送方式')+',C'+g+')']];
  group.getRange('E'+g).formulas=[['=IFERROR(D'+g+'/COUNTA('+P('学生编号')+'),"n.a.")']];
  const stats=[['走行距离_m','AVERAGEIFS'],['走行距离_m','_xlfn.MAXIFS'],['乘车_min','AVERAGEIFS'],['乘车_min','_xlfn.MAXIFS'],['通勤_min','AVERAGEIFS'],['通勤_min','_xlfn.MAXIFS'],['走行_min','AVERAGEIFS']];
  group.getRange('F'+g+':L'+g).formulas=[stats.map(([k,fx])=>'=IF(D'+g+'=0,"n.a.",'+fx+'('+P(k)+','+P('接送方式')+',C'+g+'))')];
 }
}
const defs=base('指标口径','指标定义与使用范围','C',21);
defs.getRange('B5').values=[['单程早高峰结果快照']];header(defs,7,['指标','统计口径']);
defs.getRange('B8:C21').values=data.definitions.map(r=>[r['指标'],r['统计口径']]);
defs.getRange('B7:B21').format.columnWidth=28;defs.getRange('C7:C21').format.columnWidth=108;
defs.getRange('B8:C21').format.wrapText=true;defs.getRange('B8:C21').format.autofitRows();
wb.recalculate();
const checks=[];
for(let i=0;i<data.summary.length;i++){
 const rec=data.summary[i],r=i+8,t=i+21;
 const top=sum.getRange('C'+r+':L'+r).values[0],bottom=sum.getRange('C'+t+':L'+t).values[0];
 const e=[rec['学生总数'],rec['门到门人数'],rec['集合站人数'],rec['集合站人数占比'],rec['实际用车数'],rec['车队里程_km'],rec['运营成本_假定元'],rec['平均每车成本_假定元'],rec['容量利用率'],rec['平均每生成本_假定元']];
 const eb=['平均走行_m','最大走行_m','P95走行_m','平均走行_min','平均乘车_min','最大乘车_min','平均出行_min','最大出行_min','P95出行_min','最长线路时间_min'].map(k=>rec[k]);
 for(let j=0;j<10;j++){
  if(typeof top[j]!=='number'||Math.abs(top[j]-e[j])>1e-6)throw Error('Top mismatch '+r+'/'+j+':'+top[j]+'/'+e[j]);
  if(typeof bottom[j]!=='number'||Math.abs(bottom[j]-eb[j])>1e-6)throw Error('Time mismatch '+t+'/'+j+':'+bottom[j]+'/'+eb[j]);
 }
 checks.push({cap:rec['走行上限_m'],passed:true});
}
const costCol=col(vehicles.keys.indexOf('运营成本_元')+2),cell=vehicles.sh.getRange(costCol+'8'),saved=cell.values[0][0];
cell.values=[[saved+100]];const changed=sum.getRange('I8:J8').values[0];
if(Math.abs(changed[0]-data.summary[0]['运营成本_假定元']-100)>1e-6||Math.abs(changed[1]-(data.summary[0]['运营成本_假定元']+100)/data.summary[0]['实际用车数'])>1e-6)throw Error('Cost driver did not update');
cell.values=[[saved]];wb.recalculate();
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
const output=await SpreadsheetFile.exportXlsx(wb);await output.save(path.join(out,filename));
for(const [sheetName,range]of [['方案汇总','B2:L30'],['接送方式分组','B2:L25'],['学生明细','B2:O17'],['车辆明细','B2:Q17'],['指标口径','B2:C21']]){
 const png=await wb.render({sheetName,range,scale:1.3,format:'png'});await fs.writeFile(path.join(out,sheetName+'_预览.png'),new Uint8Array(await png.arrayBuffer()));
}
await fs.writeFile(path.join(out,'workbook_validation.json'),JSON.stringify({checks,source_cost_change_and_restore_passed:true,sheets:names},null,2));
console.log(JSON.stringify({sheets:names,headline_reconciliations:180,driver_recalculation:true}));


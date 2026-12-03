import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=fileURLToPath(new URL('./results/cluster_threshold_walking', import.meta.url));
const out=fileURLToPath(new URL('../outputs/threshold_walking_20261202', import.meta.url));
await fs.mkdir(out,{recursive:true});
const load=async n=>JSON.parse(await fs.readFile(path.join(root,n+'.json'),'utf8'));
const priority=['样本','人数门槛','实际走行人数','全体平均_m','走行者平均_m','全体P95_m','走行者P95_m','最长走行_m','超过500m人数','超过500m比例'];
const summary=(await load('走行距离门槛汇总')).map(r=>Object.fromEntries([...priority,...Object.keys(r).filter(k=>!priority.includes(k))].map(k=>[k,r[k]])));
const sets=[['距离汇总','各人数门槛的学生走行距离',summary],['学生明细','按住宅与上车站重算的逐人走行距离',await load('逐学生走行距离')],
 ['候选簇','原固定候选簇的人数与走行代价',await load('原候选簇走行距离')],['统计口径','走行距离的定义与统计范围',await load('统计口径')]];
const wb=Workbook.create(),font='Helvetica Neue',metadata=[];
function col(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
for(const [name,title,rows] of sets){
 const sh=wb.worksheets.add(name),keys=Object.keys(rows[0]),last=col(keys.length+1),end=rows.length+6;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};sh.getRange('B3').values=[[name]];
 sh.getRange('B5').values=[[name==='距离汇总'?'单程代理距离，单位米；走行者统计只含正距离者，无人走行时为空白。':'原线路的补充统计，未重新排线；住宅至上车站的局部曼哈顿距离。']];
 sh.getRange(`B6:${last}6`).values=[keys];sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},rowHeight:32,horizontalAlignment:'center',wrapText:true};
 sh.getRange(`B7:${last}${end}`).values=rows.map(r=>keys.map(k=>r[k]??null));sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let i=0;i<keys.length;i++){
  const c=col(i+2),k=keys[i],range=sh.getRange(`${c}7:${c}${end}`);
  sh.getRange(`${c}6:${c}${end}`).format.columnWidth=k==='说明'?110:/样本|对应人数门槛/.test(k)?28:/索引/.test(k)?80:22;
  if(typeof rows[0][k]==='string'){range.format.numberFormat='General';range.format.horizontalAlignment='left';}
  if(/人数|人数门槛|原簇人数|服务人数/.test(k)&&typeof rows[0][k]==='number')range.format.numberFormat='0';
  if(/比例/.test(k))range.format.numberFormat='0.0%';
  if(/速度/.test(k))range.format.numberFormat='0.0000';
 }
 if(name==='统计口径'){sh.getRange(`B6:B${end}`).format.columnWidth=35;sh.getRange(`C7:C${end}`).format.wrapText=true;sh.getRange(`C7:C${end}`).format.rowHeight=29;}
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(name==='统计口径'?1:3);metadata.push({name,last,rows:rows.length,columns:keys.length});
}
wb.recalculate();
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:10},maxChars:1000});console.log(errors.ndjson);
for(const [sheetName,range]of [['距离汇总','B2:K18'],['学生明细','B2:O15'],['候选簇','B2:J15'],['统计口径','B2:C21']]){
 const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(path.join(out,'学生走行距离_门槛实验补充统计.xlsx'));
await fs.writeFile(path.join(out,'workbook_structure.json'),JSON.stringify(metadata,null,2));console.log(JSON.stringify(metadata));

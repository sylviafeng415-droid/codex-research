import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=fileURLToPath(new URL('./results/joint_pickup_25', import.meta.url));
const out=fileURLToPath(new URL('../outputs/joint_pickup_25_20261202', import.meta.url));
await fs.mkdir(out,{recursive:true});
const load=async name=>JSON.parse(await fs.readFile(path.join(root,name+'.json'),'utf8'));
const sets=[['固定规则结果','原始样本选规则后的各样本实际结果',await load('固定规则应用结果')],['基准对比','同一步行权重下的四种接送方案',await load('基准与选定规则对比')],
 ['全部规则','人数与平均走行距离规则的全部结果',await load('完整规则结果')],['逐车参数','固定规则应用方案的实际车辆参数',await load('所选规则逐车参数')],
 ['学生时间','固定规则应用方案的逐名学生距离与时间',await load('所选规则学生时间')],['实验口径','联合规则实验的参数与统计定义',await load('workbook_parameters')]];
const wb=Workbook.create(),font='Helvetica Neue',metadata=[];
function col(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
for(const [name,title,rows] of sets){
 const sh=wb.worksheets.add(name),keys=Object.keys(rows[0]),last=col(keys.length+1),end=rows.length+6;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};sh.getRange('B3').values=[[name]];
 sh.getRange('B5').values=[[name==='实验口径'?'静态运行结果，费用和步行权重均为假设场景参数。':'距离门槛空白表示不限；规则在原始样本选择后固定用于验证样本。平均距离门槛不等于最长距离上限。']];
 sh.getRange(`B6:${last}6`).values=[keys];sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},horizontalAlignment:'center',wrapText:true,rowHeight:32};
 sh.getRange(`B7:${last}${end}`).values=rows.map(r=>keys.map(k=>r[k]??null));sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let i=0;i<keys.length;i++){
  const c=col(i+2),k=keys[i],range=sh.getRange(`${c}7:${c}${end}`);
  sh.getRange(`${c}6:${c}${end}`).format.columnWidth=k==='说明'?112:/样本|方案/.test(k)?28:/顺序/.test(k)?95:/相对/.test(k)?32:23;
  if(typeof rows[0][k]==='string'){range.format.numberFormat='General';range.format.horizontalAlignment='left';}
  if(/利用率|装载率|改善|差距/.test(k))range.format.numberFormat='0.0%';
  if(/人数|用车数|站数|学校数|人数门槛|容量_人/.test(k)&&typeof rows[0][k]==='number')range.format.numberFormat='0';
  if(/顺序/.test(k)){range.format.wrapText=true;range.format.autofitRows();}
 }
 if(name==='实验口径'){sh.getRange(`B6:B${end}`).format.columnWidth=30;sh.getRange(`C7:C${end}`).format.wrapText=true;sh.getRange(`C7:C${end}`).format.rowHeight=29;}
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(name==='实验口径'?1:3);metadata.push({name,last,rows:rows.length,columns:keys.length});
}
wb.recalculate();
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
for(const [sheetName,range]of [['固定规则结果','B2:O21'],['基准对比','B2:N15'],['全部规则','B2:N14'],['逐车参数','B2:N14'],['学生时间','B2:J14'],['实验口径','B2:C20']]){
 const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(path.join(out,'人数与走行距离_联合接送规则实验.xlsx'));
await fs.writeFile(path.join(out,'workbook_structure.json'),JSON.stringify(metadata,null,2));console.log(JSON.stringify(metadata));

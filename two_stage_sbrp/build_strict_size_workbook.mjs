import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=fileURLToPath(new URL('./results/strict_size_only_25', import.meta.url)),out=fileURLToPath(new URL('../outputs/strict_size_only_20261203', import.meta.url));
await fs.mkdir(out,{recursive:true});
const load=async n=>JSON.parse(await fs.readFile(path.join(root,n+'.json'),'utf8'));
const datasets=[['门槛结果','仅按聚类人数选择接送方式的实验结果',await load('仅人数门槛结果')],['固定门槛验证','原始样本所选门槛在验证样本的结果',await load('固定门槛验证')],
 ['逐车参数','全部站点布局的实际线路与车辆参数',await load('逐车参数')],['学生时间','每种布局中学生的走行与乘车时间',await load('学生时间')],['统计口径','人数规则及线路限制的定义',await load('统计口径')]];
const wb=Workbook.create(),font='Helvetica Neue',metadata=[];
function col(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
for(const [name,title,rows]of datasets){
 const sh=wb.worksheets.add(name),keys=Object.keys(rows[0]),last=col(keys.length+1),end=rows.length+6;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};sh.getRange('B3').values=[[name]];
 sh.getRange('B5').values=[['仅按人数选站；距离只统计。固定簇继承历史可达性条件，仍保留10km/30min/3上车站限制。']];
 sh.getRange(`B6:${last}6`).values=[keys];sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},horizontalAlignment:'center',wrapText:true,rowHeight:32};
 sh.getRange(`B7:${last}${end}`).values=rows.map(r=>keys.map(k=>r[k]??null));sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let j=0;j<keys.length;j++){
  const c=col(j+2),k=keys[j],r=sh.getRange(`${c}7:${c}${end}`);sh.getRange(`${c}6:${c}${end}`).format.columnWidth=k==='说明'?120:/顺序/.test(k)?90:/样本|对应/.test(k)?28:23;
  if(typeof rows[0][k]==='string'){r.format.numberFormat='General';r.format.horizontalAlignment='left';}
  if(/利用率|装载率/.test(k))r.format.numberFormat='0.0%';
  if(/人数|用车数|上车站数|最多上车站|学校数|人数门槛|容量_人/.test(k)&&typeof rows[0][k]==='number')r.format.numberFormat='0';
  if(/顺序/.test(k)){r.format.wrapText=true;r.format.autofitRows();}
 }
 if(name==='统计口径'){sh.getRange(`B6:B${end}`).format.columnWidth=29;sh.getRange(`C7:C${end}`).format.wrapText=true;sh.getRange(`C7:C${end}`).format.rowHeight=31;}
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(name==='统计口径'?1:3);metadata.push({name,last,rows:rows.length,columns:keys.length});
}
wb.recalculate();
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
for(const [sheetName,range]of [['门槛结果','B2:O18'],['固定门槛验证','B2:N9'],['逐车参数','B2:O15'],['学生时间','B2:J15'],['统计口径','B2:C18']]){
 const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(path.join(out,'仅按聚类人数选择接送方式_实验结果.xlsx'));
await fs.writeFile(path.join(out,'workbook_structure.json'),JSON.stringify(metadata,null,2));console.log(JSON.stringify(metadata));

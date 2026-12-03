import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=fileURLToPath(new URL('./results/strict_pickup_25', import.meta.url));
const out=fileURLToPath(new URL('../outputs/strict_pickup_25_20261203', import.meta.url));
await fs.mkdir(out,{recursive:true});
const load=async n=>JSON.parse(await fs.readFile(path.join(root,n+'.json'),'utf8'));
const sets=[['方案对比','10km、30分钟、3上车站的接送方案对比',await load('严格约束方案对比')],['完整规则','全部局部集聚规则在严格约束下的结果',await load('规则完整结果')],
 ['逐车核验','每种实际站点布局的逐车运行参数',await load('全部布局逐车参数')],['所选学生','所选规则下每名学生的走行与乘车时间',await load('所选规则学生时间')],
 ['限制前后','固定接送规则时增加线路限制的前后比较',await load('固定规则前后对照')],['实验口径','严格线路限制及数据参数',await load('workbook_parameters')]];
const wb=Workbook.create(),font='Helvetica Neue',metadata=[];
function col(n){let s='';while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);}return s;}
for(const [name,title,rows] of sets){
 const sh=wb.worksheets.add(name),keys=Object.keys(rows[0]),last=col(keys.length+1),end=rows.length+6;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};sh.getRange('B3').values=[[name]];
 sh.getRange('B5').values=[[name==='实验口径'?'静态实验结果。学校访问另计；时长含行驶及上下客；完整服务每批178名学生。':'全部线路严格满足≤10km、≤30min、≤3个上车站；同一规则在验证样本固定应用。']];
 sh.getRange(`B6:${last}6`).values=[keys];sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},horizontalAlignment:'center',wrapText:true,rowHeight:32};
 sh.getRange(`B7:${last}${end}`).values=rows.map(r=>keys.map(k=>r[k]??null));sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let j=0;j<keys.length;j++){
  const c=col(j+2),k=keys[j],range=sh.getRange(`${c}7:${c}${end}`);
  sh.getRange(`${c}6:${c}${end}`).format.columnWidth=k==='说明'?120:/顺序/.test(k)?90:/样本|方案/.test(k)?28:/下限|最多|相对/.test(k)?27:23;
  if(typeof rows[0][k]==='string'){range.format.numberFormat='General';range.format.horizontalAlignment='left';}
  if(/利用率|装载率|改善/.test(k))range.format.numberFormat='0.0%';
  if(/人数|车辆|门槛$|站点数|上车站点|学校数|容量_人|上车站数/.test(k)&&rows.some(r=>typeof r[k]==='number'))range.format.numberFormat='0';
  if(/顺序/.test(k)){range.format.wrapText=true;range.format.autofitRows();}
 }
 if(name==='实验口径'){sh.getRange(`B6:B${end}`).format.columnWidth=31;sh.getRange(`C7:C${end}`).format.wrapText=true;sh.getRange(`C7:C${end}`).format.rowHeight=32;}
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(name==='实验口径'?1:3);metadata.push({name,last,rows:rows.length,columns:keys.length});
}
wb.recalculate();
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
for(const [sheetName,range]of [['方案对比','B2:O16'],['完整规则','B2:N15'],['逐车核验','B2:O15'],['所选学生','B2:J15'],['限制前后','B2:N12'],['实验口径','B2:C24']]){
 const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(path.join(out,'严格线路约束_局部集聚混合接送实验.xlsx'));
await fs.writeFile(path.join(out,'workbook_structure.json'),JSON.stringify(metadata,null,2));console.log(JSON.stringify(metadata));

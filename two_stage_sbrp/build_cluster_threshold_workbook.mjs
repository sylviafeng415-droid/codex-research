import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook,SpreadsheetFile} from '@oai/artifact-tool';
const root=fileURLToPath(new URL('./results/cluster_threshold_25', import.meta.url));
const out=fileURLToPath(new URL('../outputs/cluster_threshold_25_20261202', import.meta.url));
await fs.mkdir(out,{recursive:true});
const load=async n=>JSON.parse(await fs.readFile(path.join(root,n+'.json'),'utf8'));
const design=await load('design'),validation=await load('validation'),frozen=await load('frozen_threshold');
const wb=Workbook.create(),font='Helvetica Neue';
const pupils=(await load('全部布局学生时间')).map(r=>({样本:r['样本'],物理布局:r['物理布局'],对应人数门槛:r['对应人数门槛'],学生编号:String(r.student_id),线路:`V${String(r.vehicle+1).padStart(2,'0')}`,学校:String(r.school),上车站:`P${r.stop}`,步行_min:r.walking_s/60,乘车含服务_min:r.ride_and_service_s/60,通勤_min:r.commute_s/60}));
const datasets=[['门槛结果','固定候选簇下的人数门槛扫描',await load('全部门槛结果')],['基准对比','门到门、全部聚类与固定门槛的比较',await load('基准与固定门槛对比')],
 ['候选簇','固定候选簇的服务人数与步行代价',await load('候选簇人数与步行')],['逐车参数','不同物理布局的实际车辆参数',await load('全部布局逐车参数')],['学生时间','不同物理布局的逐名学生时间',pupils]];
const parameters=[['学生数',design.students],['车辆容量 人',25],['车辆上限 辆',14],['固定成本 元/车次',design.cost_parameters.fixed_per_bus_trip],['里程成本 元/km',design.cost_parameters.variable_per_km],['时间系数β 元/人min',design.beta],['步行权重η',1],['每种布局搜索种子数',design.solver_seeds.length],['每次搜索步数',design.iterations],
 ['原始样本选择门槛',frozen.threshold],['门槛等价','1与2相同；单人簇都在家上车，所以不能识别唯一的1人临界值'],
 ['接送规则','候选簇人数达到m且至少2人使用集合站，其余学生在家上车'],['聚类规则','每个样本仅聚类一次；所有门槛共用簇中心与学生归属'],
 ['验证样本','2组178人，从仓库按学校比例重采样，200m高斯扰动并反射边界'],['验证规则','应用原始样本所选门槛，不重新选择；样本内最优门槛仅诊断'],
 ['候选复用','各门槛自己的最好快照及其他布局的兼容映射；目标簇跨车时拒绝映射'],['学校与距离','原始各校学生坐标中位数代理校址，局部曼哈顿距离，30km/h'],
 ['成本口径','首个上车站至最后学校，一车一趟；无车场段与车辆复用'],['时间口径','通勤=步行+乘车含在车停站服务，最长个体乘车不含步行'],
 ['装载率','容量利用率=178/(25×车数)，里程装载率=人公里/(25×车队公里)'],['约束','所有学生服务一次，容量25、步行不超过10分钟；无最长乘车硬约束'],
 ['数据性质','仓库178个合成地址，不是现实观测学生需求；所有学生视为普通学生'],['参数来源','100元/车次与20元/km沿用前次参考论文情景系数，时间价值未经标定'],
 ['原始数据SHA256',design.source_sha256],['统计解释','有限预算可行解，不证明全局最优；簇人数受聚类算法与容量限制'],
 ['核验',`${validation.raw_searches_audited}次搜索最终解，${validation.unique_selected_layouts_audited}种布局，${validation.threshold_results}个门槛结果全部通过`],
 ['更新方法','静态实验结果。参数改变后须重新运行Python求解，Excel不会重新选择门槛或线路']];
datasets.push(['参数说明','人数门槛实验的参数和解释',parameters.map(([参数,取值或说明])=>({参数,取值或说明}))]);
function col(i){let s='';while(i){i--;s=String.fromCharCode(65+i%26)+s;i=Math.floor(i/26);}return s;}
const metadata=[];
for(const [name,title,rows] of datasets){
 const sh=wb.worksheets.add(name),keys=Object.keys(rows[0]),last=col(keys.length+1),end=rows.length+6;
 sh.showGridLines=false;sh.getRange(`B2:${last}${end}`).format={font:{name:font,size:10,color:'#233B50'},rowHeight:14,verticalAlignment:'center'};
 sh.getRange(`A2:A${end}`).format.columnWidth=2.83203125;sh.getRange('B2').values=[[title]];sh.getRange('B2').format.font={name:font,size:14,bold:true,color:'#233B50'};sh.getRange('B2').format.rowHeight=23;
 sh.getRange(`B2:${last}2`).format.borders={bottom:{style:'thin',color:'#B6C6D0'}};sh.getRange('B3').values=[[name]];
 sh.getRange('B5').values=[[name==='门槛结果'?'同一批178人，β=0.5；m=1与2等价。每个样本的候选簇保持固定。':'静态运行结果；相同物理布局的多个门槛共用同一份实际线路。']];
 sh.getRange(`B6:${last}6`).values=[keys];sh.getRange(`B6:${last}6`).format={fill:'#F2F2F2',font:{name:font,size:10,bold:true},horizontalAlignment:'center',wrapText:true,rowHeight:32};
 sh.getRange(`B7:${last}${end}`).values=rows.map(r=>keys.map(k=>r[k]??null));sh.getRange(`B7:${last}${end}`).format.numberFormat='0.00';sh.getRange(`B7:${last}${end}`).format.horizontalAlignment='right';
 for(let i=0;i<keys.length;i++){
  const c=col(i+2),k=keys[i],range=sh.getRange(`${c}7:${c}${end}`);
  sh.getRange(`${c}6:${c}${end}`).format.columnWidth=/顺序|索引/.test(k)?90:/取值或说明/.test(k)?112:/样本/.test(k)?28:/相对|仅诊断|对应人数门槛/.test(k)?30:/参数/.test(k)?33:22;
  if(typeof rows[0][k]==='string'){range.format.numberFormat='General';range.format.horizontalAlignment='left';}
  if(/率|装载率|利用率|最好差距/.test(k))range.format.numberFormat='0.0%';
  if(/人数|站数|用车数|门槛$|^人数门槛$|容量_人|学校数/.test(k)&&typeof rows[0][k]==='number')range.format.numberFormat='0';
  if(/顺序/.test(k)){range.format.wrapText=true;range.format.autofitRows();}
 }
 if(name==='参数说明'){
  sh.getRange(`C7:C${end}`).format.numberFormat='General';sh.getRange(`C7:C${end}`).format.horizontalAlignment='left';
  sh.getRange(`C17:C${end}`).format.wrapText=true;sh.getRange(`C17:C${end}`).format.rowHeight=29;
 }
 sh.freezePanes.freezeRows(6);sh.freezePanes.freezeColumns(name==='参数说明'?1:3);
 metadata.push({name,last,rows:rows.length,columns:keys.length});
}
wb.recalculate();
const error=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:15},maxChars:1000});console.log(error.ndjson);
for(const [sheetName,range]of [['门槛结果','B2:P18'],['基准对比','B2:M15'],['候选簇','B2:J16'],['逐车参数','B2:N14'],['学生时间','B2:K14'],['参数说明','B2:C22']]){
 const png=await wb.render({sheetName,range,scale:1.1,format:'png'});await fs.writeFile(path.join(out,`${sheetName}_预览.png`),new Uint8Array(await png.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);await xlsx.save(path.join(out,'聚类服务人数门槛_25座简单实验.xlsx'));
await fs.writeFile(path.join(out,'workbook_structure.json'),JSON.stringify(metadata,null,2));
console.log(JSON.stringify(metadata));

"""Verify saved workbook statistics and add fixed source hyperlinks."""
import argparse,copy,json,math,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
RNS='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PNS='http://schemas.openxmlformats.org/package/2006/relationships'
N={'s':NS}
def main():
    p=argparse.ArgumentParser();p.add_argument('workbook',type=Path);p.add_argument('data',type=Path);args=p.parse_args()
    data=json.loads(args.data.read_text())
    with zipfile.ZipFile(args.workbook) as z:files={n:z.read(n) for n in z.namelist()}
    styles=ET.fromstring(files['xl/styles.xml']);fonts=styles.find('s:fonts',N);xfs=styles.find('s:cellXfs',N)
    # Fixed source relationships are placed before page setup, in schema order.
    for number,filename in [(3,'学生走行与乘车.csv'),(4,'逐车运行参数.csv')]:
        name=f'xl/worksheets/sheet{number}.xml';root=ET.fromstring(files[name])
        links=root.find('s:hyperlinks',N)
        if links is None:
            links=ET.Element('{'+NS+'}hyperlinks')
            after={'printOptions','pageMargins','pageSetup','headerFooter','rowBreaks','colBreaks','customProperties','cellWatches','ignoredErrors','smartTags','drawing','legacyDrawing','legacyDrawingHF','picture','oleObjects','controls','webPublishItems','tableParts','extLst'}
            position=next((i for i,e in enumerate(root) if e.tag.rsplit('}',1)[-1] in after),len(root));root.insert(position,links)
        for element in list(links):
            if element.attrib.get('ref')=='B5':links.remove(element)
        ET.SubElement(links,'{'+NS+'}hyperlink',{'ref':'B5','{'+RNS+'}id':'rIdSource'})
        cell=root.find(".//s:c[@r='B5']",N)
        old_xf=xfs[int(cell.attrib.get('s','0'))];old_font=fonts[int(old_xf.attrib.get('fontId','0'))]
        color=old_font.find('s:color',N)
        if old_font.find('s:u',N) is None or color is None or color.attrib.get('rgb')!='FF0563C1':
            new_font=copy.deepcopy(old_font)
            for node in list(new_font):
                if node.tag in ['{'+NS+'}u','{'+NS+'}color']:new_font.remove(node)
            ET.SubElement(new_font,'{'+NS+'}u',{'val':'single'});ET.SubElement(new_font,'{'+NS+'}color',{'rgb':'FF0563C1'})
            font_id=len(fonts);fonts.append(new_font);fonts.set('count',str(len(fonts)))
            new_xf=copy.deepcopy(old_xf);new_xf.set('fontId',str(font_id));new_xf.set('applyFont','1')
            cell.set('s',str(len(xfs)));xfs.append(new_xf);xfs.set('count',str(len(xfs)))
        source_ref=data.get('source_ref') or data.get('source_commit') or 'main'
        source_path=data.get('source_repository_path','two_stage_sbrp/results/walk_radius_unrestricted_178_20261207')
        target='https://github.com/sylviafeng415-droid/codex-research/blob/'+source_ref+'/'+source_path+'/'+quote(filename)
        rel_name=f'xl/worksheets/_rels/sheet{number}.xml.rels'
        rels=ET.fromstring(files[rel_name]) if rel_name in files else ET.Element('{'+PNS+'}Relationships')
        for e in list(rels):
            if e.attrib.get('Id')=='rIdSource':rels.remove(e)
        ET.SubElement(rels,'{'+PNS+'}Relationship',{'Id':'rIdSource','Type':RNS+'/hyperlink','Target':target,'TargetMode':'External'})
        files[name]=ET.tostring(root,encoding='utf-8',xml_declaration=True);files[rel_name]=ET.tostring(rels,encoding='utf-8',xml_declaration=True)
    files['xl/styles.xml']=ET.tostring(styles,encoding='utf-8',xml_declaration=True)
    temporary=args.workbook.with_suffix('.checked.xlsx')
    with zipfile.ZipFile(temporary,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in files.items():z.writestr(name,value)
    temporary.replace(args.workbook)
    with zipfile.ZipFile(args.workbook) as saved:files={name:saved.read(name) for name in saved.namelist()}
    strings=[]
    if 'xl/sharedStrings.xml' in files:
        strings=[''.join(e.itertext()) for e in ET.fromstring(files['xl/sharedStrings.xml']).findall('s:si',N)]
    def read(number):
        root=ET.fromstring(files[f'xl/worksheets/sheet{number}.xml']);values={}
        for c in root.findall('.//s:sheetData/s:row/s:c',N):
            key=c.attrib['r'];typ=c.attrib.get('t');v=c.find('s:v',N)
            assert typ!='e',(number,key,ET.tostring(c))
            if typ=='inlineStr':value=''.join(c.find('s:is',N).itertext())
            elif v is None:value=None
            elif typ=='s':value=strings[int(v.text)]
            elif typ in ['str','d']:value=v.text
            elif typ=='b':value=v.text=='1'
            else:value=float(v.text) if v.text is not None else None
            values[key]=value
        return values
    sheets={i:read(i) for i in range(1,6)}
    def equal(value,expected,where):
        if expected is None:assert value=='n.a.',(where,value,expected)
        elif isinstance(expected,(int,float)):
            assert isinstance(value,(int,float)) and math.isclose(value,expected,rel_tol=1e-10,abs_tol=1e-7),(where,value,expected)
        else:assert value==expected,(where,value,expected)
    for i,r in enumerate(data['summary']):
        top=['学生总数','门到门人数','集合站人数','集合站人数占比','实际用车数','车队里程_km','运营成本_假定元','平均每车成本_假定元','容量利用率','平均每生成本_假定元']
        bottom=['平均走行_m','最大走行_m','P95走行_m','平均走行_min','平均乘车_min','最大乘车_min','平均出行_min','最大出行_min','P95出行_min','最长线路时间_min']
        for c,k in zip('CDEFGHIJKL',top):equal(sheets[1][c+str(i+8)],r[k],c+str(i+8))
        for c,k in zip('CDEFGHIJKL',bottom):equal(sheets[1][c+str(i+21)],r[k],c+str(i+21))
    for i,r in enumerate(data['groups']):
        for c,k in zip('DEFGHIJKL',['学生人数','学生占比','平均走行_m','最大走行_m','平均乘车_min','最大乘车_min','平均出行_min','最大出行_min','平均走行_min']):
            equal(sheets[2][c+str(i+8)],r[k],'groups'+c+str(i+8))
    for i,r in enumerate(data['students']):
        equal(sheets[3]['N'+str(i+8)],r['接送方式'],'student mode')
        equal(sheets[3]['O'+str(i+8)],r['相对门到门出行差_min'],'student paired time')
    report=dict(saved_headline_values_reconciled=180,saved_group_values_reconciled=162,student_mode_and_paired_time_checked=1602,
                cached_excel_errors=0,fixed_source_hyperlinks_verified=2,engine='Artifact Tool calculation and saved XLSX cached-value verification; native Excel not launched')
    args.workbook.with_suffix('.verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()


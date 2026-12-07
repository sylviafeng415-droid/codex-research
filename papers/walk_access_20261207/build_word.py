"""Build an editable DOCX with native OMML equations from the approved source.

MathML conversion is deliberately restricted to tags actually used by the
manuscript. Unknown tags fail instead of silently dropping mathematical content.
"""
from pathlib import Path
import sys,re,json,xml.etree.ElementTree as ET
sys.path.append('/Users/sylvia/Documents/research/walk_radius_20261207/.venv/lib/python3.11/site-packages')
from latex2mathml.converter import convert
from docx import Document
from docx.shared import Inches,Pt,Cm,RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT

O=Path(__file__).resolve().parent
def el(tag,val=None):
 x=OxmlElement('m:'+tag)
 if val is not None:x.set(qn('m:val'),val)
 return x
def run(text,plain=False):
 r=el('r')
 if plain:
  p=el('rPr');p.append(el('sty','p'));r.append(p)
 t=el('t');t.text=text;t.set(qn('xml:space'),'preserve');r.append(t);return r
def box(tag,nodes):
 x=el(tag)
 for a in nodes:x.append(a)
 return x
def mathml(node):
 tag=node.tag.rsplit('}',1)[-1];ch=list(node)
 if tag in ['math','mrow','mstyle']:
  if node.attrib.get('mathvariant') in ['bold','bold-italic']:
   for descendant in node.iter():
    if descendant.tag.rsplit('}',1)[-1]=='mi':descendant.set('mathvariant',node.attrib['mathvariant'])
  return [part for child in ch for part in mathml(child)]
 if tag in ['mi','mn','mo','mtext']:
  r=run(node.text or '',tag in ['mn','mo','mtext'] or len(node.text or '')>1)
  if node.attrib.get('mathvariant') in ['bold','bold-italic']:
   pr=r.find(qn('m:rPr'))
   if pr is None:pr=el('rPr');r.insert(0,pr)
   pr.append(el('sty','b'))
  return [r]
 if tag=='mspace':return [run('\u2003' if node.attrib.get('width')=='1em' else '\u2009',True)]
 if tag=='mfrac':return [box('f',[box('num',mathml(ch[0])),box('den',mathml(ch[1]))])]
 if tag in ['msub','msup','msubsup']:
  mt={'msub':'sSub','msup':'sSup','msubsup':'sSubSup'}[tag]
  parts=[box('e',mathml(ch[0]))]
  parts.append(box('sub' if tag!='msup' else 'sup',mathml(ch[1])))
  if tag=='msubsup':parts.append(box('sup',mathml(ch[2])))
  return [box(mt,parts)]
 if tag=='mover':
  accent=''.join(ch[1].itertext())
  if accent in ['¯','‾','―']:
   p=el('barPr');p.append(el('pos','top'));return [box('bar',[p,box('e',mathml(ch[0]))])]
  p=el('accPr');p.append(el('chr','̂' if accent in ['^','ˆ'] else accent))
  return [box('acc',[p,box('e',mathml(ch[0]))])]
 raise ValueError('Unsupported MathML: '+tag)

def font(runobj,size=None,bold=None):
 runobj.font.name='Times New Roman'
 rpr=runobj._element.get_or_add_rPr();f=rpr.find(qn('w:rFonts'))
 if f is None:f=OxmlElement('w:rFonts');rpr.insert(0,f)
 f.set(qn('w:eastAsia'),'STSong')
 for key in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:f.attrib.pop(qn('w:'+key),None)
 if size:runobj.font.size=Pt(size)
 if bold is not None:runobj.bold=bold

def add_inline(p,text,size=9.5,bold=False):
 for part in re.split(r'(\$[^$]+\$)',text):
  if part.startswith('$') and part.endswith('$'):
   omath=el('oMath')
   for node in mathml(ET.fromstring(convert(part[1:-1]))):omath.append(node)
   p._p.append(omath)
  else:
   font(p.add_run(part),size,bold)

def make_table(doc,rows):
 t=doc.add_table(rows=1,cols=len(rows[0]));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 n=len(rows[0]);width=6.57
 if n==2:ws=[1.3,width-1.3]
 elif n==3:ws=[1.1,4.85,.62] if rows[0][-1]=='概率' else [1.1,2.6,2.87]
 elif n==8:ws=[.48,.58,.58,.48,.72,.91,1.0,.82]
 elif n==7:ws=[.48,.88,.78,1.05,1.05,1.13,1.2]
 elif n==6:ws=[.48,.98,1.15,1.13,.95,1.45]
 else:ws=[width/n]*n
 scale=width/sum(ws);ws=[w*scale for w in ws]
 for c,w in zip(t.columns,ws):c.width=Inches(w)
 for ix,row in enumerate(rows):
  cells=t.rows[0].cells if ix==0 else t.add_row().cells
  for j,(cell,text) in enumerate(zip(cells,row)):
   cell.width=Inches(ws[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3);p.paragraph_format.line_spacing=1.0
   p.paragraph_format.keep_with_next=ix<len(rows)-1
   p.alignment=WD_ALIGN_PARAGRAPH.LEFT if n<=3 else WD_ALIGN_PARAGRAPH.CENTER
   for lineix,line in enumerate(text.split('<br>')):
    if lineix:p.add_run().add_break()
    add_inline(p,line,9.5,ix==0)
   tcpr=cell._tc.get_or_add_tcPr()
   borders=OxmlElement('w:tcBorders')
   for edge in ['top','left','bottom','right']:
    z=OxmlElement('w:'+edge);z.set(qn('w:val'),'single');z.set(qn('w:sz'),'4');z.set(qn('w:color'),'BDBDBD');borders.append(z)
   tcpr.append(borders)
   if ix==0:
    sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'ECEFF1');tcpr.append(sh)
  trpr=t.rows[ix]._tr.get_or_add_trPr();trpr.append(OxmlElement('w:cantSplit'))
  if ix==0:trpr.append(OxmlElement('w:tblHeader'))
 doc.add_paragraph().paragraph_format.space_after=Pt(0)
 return t

def main():
 inp=Path(sys.argv[1]) if len(sys.argv)>1 else O/'考虑走行距离约束的通学公交混合接送优化.md'
 out=Path(sys.argv[2]) if len(sys.argv)>2 else O/'考虑走行距离约束的通学公交混合接送优化_修订稿.docx'
 doc=Document();sec=doc.sections[0];sec.page_height=Cm(29.7);sec.page_width=Cm(21)
 sec.top_margin=sec.bottom_margin=Cm(2.2);sec.left_margin=sec.right_margin=Cm(2.15)
 sec.header_distance=Cm(.9);sec.footer_distance=Cm(.9)
 styles=doc.styles
 for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption','Header','Footer']:
  st=styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
  st._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'STSong')
  for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:st._element.rPr.rFonts.attrib.pop(qn('w:'+attr),None)
 styles['Normal'].font.size=Pt(11);styles['Normal'].paragraph_format.line_spacing=1.18
 styles['Normal'].paragraph_format.space_after=Pt(5)
 for n,size in [('Title',18),('Heading 1',14),('Heading 2',12),('Heading 3',11)]:
  styles[n].font.size=Pt(size);styles[n].font.bold=True
  styles[n].paragraph_format.keep_with_next=True;styles[n].paragraph_format.space_before=Pt(10);styles[n].paragraph_format.space_after=Pt(6)
 for border in styles['Title'].element.xpath('./w:pPr/w:pBdr/w:bottom'):border.set(qn('w:val'),'nil')
 footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
 field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
 header=sec.header.paragraphs[0];rr=header.add_run('通学公交混合接送优化');font(rr,9);header.alignment=WD_ALIGN_PARAGRAPH.RIGHT
 doc.core_properties.author='';doc.core_properties.title='考虑走行距离约束的通学公交混合接送优化'
 text=inp.read_text();lines=text.splitlines();i=0;equations=0;tables=0;images=0
 while i<len(lines):
  line=lines[i].strip();i+=1
  if not line:continue
  if line=='$$':
   content=[]
   while i<len(lines) and lines[i].strip()!='$$':content.append(lines[i]);i+=1
   i+=1;formula=' '.join(content);m=re.search(r'\\qquad\s*\((\d+)\)\s*$',formula)
   number=m.group(1) if m else '';formula=formula[:m.start()] if m else formula
   p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_together=True;p.paragraph_format.space_before=Pt(4);p.paragraph_format.space_after=Pt(6)
   omath=el('oMath');root=ET.fromstring(convert(formula))
   for node in mathml(root):omath.append(node)
   p._p.append(omath)
   if number:font(p.add_run('    ('+number+')'),10)
   equations+=1;continue
  if line.startswith('|'):
   rows=[]
   while True:
    cells=[c.strip() for c in line.strip('|').split('|')]
    if not all(re.fullmatch(':?-+:?',c) for c in cells):rows.append(cells)
    if i>=len(lines) or not lines[i].strip().startswith('|'):break
    line=lines[i].strip();i+=1
   make_table(doc,rows);tables+=1;continue
  image=re.fullmatch(r'!\[([^]]*)\]\(([^)]+)\)',line)
  if image:
   p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
   rr=p.add_run();rr.add_picture(str(inp.parent/image.group(2)),width=Inches(6.55))
   p.paragraph_format.keep_with_next=True;images+=1;continue
  if line.startswith('# '):
   title=line[2:].replace('通学公交聚类','通学公交\n聚类')
   p=doc.add_paragraph(title,'Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
  elif line.startswith('### '):p=doc.add_paragraph(line[4:],'Heading 2')
  elif line.startswith('## '):p=doc.add_paragraph(line[3:],'Heading 1')
  elif re.match(r'^[表图]\d+\s',line):
   p=doc.add_paragraph(line,'Caption');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
   p.paragraph_format.keep_with_next=line.startswith('表')
   for rr in p.runs:font(rr,10)
  else:
   p=doc.add_paragraph()
   # Preserve reference numbering style of the supplied Chinese journal example.
   for part in re.split(r'(\[[1-6](?:-[1-6])?\]|\$[^$]+\$)',line):
    if part.startswith('$') and part.endswith('$'):
     add_inline(p,part,11);continue
    rr=p.add_run(part);font(rr)
    if re.fullmatch(r'\[[1-6](?:-[1-6])?\]',part) and not line.startswith(part):rr.font.superscript=True;rr.font.size=Pt(8)
   if not line.startswith('[') and not line.startswith('关键词'):p.paragraph_format.first_line_indent=Cm(.74)
  for rr in p.runs:font(rr)
 out.parent.mkdir(parents=True,exist_ok=True);doc.save(out)
 from zipfile import ZipFile
 with ZipFile(out) as z:
  x=z.read('word/document.xml').decode()
  assert x.count('<m:oMath>')>=equations
  assert '$$' not in x and '@@' not in x
 (O/'source_audit/docx_structure.json').write_text(json.dumps(dict(source=str(inp),output=str(out),equations=equations,inline_math=x.count('<m:oMath>')-equations,tables=tables,images=images,native_math=True),ensure_ascii=False,indent=2)+'\n')
 print(out)
if __name__=='__main__':main()

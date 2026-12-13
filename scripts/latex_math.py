"""Path-only equations for ppt-doctor. All lengths are physical PowerPoint points.
Use equation_row / s.equation for authoring. Run --help to refresh formulas
from their alt text. No runtime downloads, no automatic TeX package installation.
"""
from __future__ import annotations
import argparse
import io
import os
import posixpath
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from PIL import Image
from inspect_template import NS, q, entries, relationships, links, geometry

ASVG = 'http://schemas.microsoft.com/office/drawing/2016/SVG/main'
SVG = 'http://www.w3.org/2000/svg'
EXT = '{96DAC541-7B7A-43D3-8B79-37D633B846F1}'
DPI = 600
STYLES = ('mathtype', 'latex')
BACKENDS = ('auto', 'tex', 'mathjax', 'mathtext')

@dataclass(frozen=True)
class Formula:
    svg: bytes
    png: bytes
    width: float
    height: float
    axis: float
    backend: str
    size: float
    style: str

def _run(argv, **kw):
    return subprocess.run(argv, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=kw.pop('timeout',20), **kw).stdout

def _tex_files(style):
    return ('standalone.cls','amsmath.sty','amssymb.sty','xcolor.sty') + (
        ('newtxtext.sty','newtxmath.sty') if style=='mathtype' else ('lmodern.sty',))

@lru_cache(2)
def _tex(style):
    from importlib.util import find_spec
    if not find_spec('pymupdf'):return None
    locator=shutil.which('kpsewhich')
    if locator:
        try:
            if any(not _run([locator,fn],timeout=5).strip() for fn in _tex_files(style)):return None
        except (OSError,subprocess.SubprocessError):return None
    return shutil.which('pdflatex') or shutil.which('xelatex')

@lru_cache(1)
def _node_root():
    node=shutil.which('node')
    if not node:return None
    # KaTeX HTML by itself cannot produce independent outline SVGs.
    try:
        result=_run([node,'-e',"process.stdout.write(require.resolve('mathjax-full/js/mathjax.js'))"],
                    cwd=Path(__file__).resolve().parent,timeout=5)
        return str(Path(result.decode()).parent)
    except (OSError,subprocess.SubprocessError):
        return None

def probe(style='mathtype'):
    """Availability of two vector pipelines. A real conversion is still checked at render."""
    if style not in STYLES:raise ValueError(style)
    from importlib.util import find_spec
    return dict(tex=_tex(style),mathjax=_node_root(),mathtext=bool(find_spec('matplotlib')),
                raster='PyMuPDF' if find_spec('pymupdf') else 'CairoSVG' if find_spec('cairosvg') else 'Agg' if find_spec('matplotlib') else None)

def _tex_layout(src,style,size,ink):
    engine=_tex(style)
    if not engine: raise RuntimeError('No complete local TeX + PyMuPDF pipeline')
    import pymupdf
    # PDF uses bp (72 per inch) while TeX pt are 72.27 per inch.
    preamble=(r'\usepackage{newtxtext,newtxmath}' if style=='mathtype' else r'\usepackage{lmodern}')
    tex=(r'''\documentclass[border=1bp]{standalone}
\usepackage{amsmath,amssymb,xcolor}
''' +preamble+r'''
\begin{document}
\fontsize{%sbp}{%sbp}\selectfont
\definecolor{equation}{HTML}{%s}\color{equation}
\setbox0=\hbox{$\displaystyle %s$}
\typeout{PPTAXIS:\the\dimexpr\ht0-\fontdimen22\textfont2\relax}
\box0
\end{document}
'''%(size,size*1.22,ink,src))
    with tempfile.TemporaryDirectory(prefix='pptmath-') as folder:
        root=Path(folder)
        (root/'eq.tex').write_text(tex,encoding='utf-8')
        args=[engine,'-no-shell-escape','-halt-on-error','-interaction=nonstopmode','eq.tex']
        if 'miktex' in engine.lower():args.insert(1,'--disable-installer')
        env=dict(os.environ,openin_any='p',openout_any='p',shell_escape='f')
        try:
            log=_run(args,cwd=folder,env=env,timeout=25)
        except subprocess.CalledProcessError as ex:
            raise ValueError(ex.stdout.decode('utf-8','replace')[-500:]) from ex
        with pymupdf.open(root/'eq.pdf') as doc:
            if len(doc)!=1:raise ValueError('Expected one formula, one page')
            p=doc[0]
            svg=p.get_svg_image(text_as_path=True).encode()
            w,h=p.rect.width,p.rect.height
            axis=1+float(re.search(rb'PPTAXIS:\s*([0-9.-]+)pt',log)[1])*72/72.27
            return svg,w,h,axis

_JS=r"""
const fs=require('fs'), base=process.argv[1]+'/', fn=s=>require(base+s+'.js');
const {mathjax}=fn('mathjax'), {TeX}=fn('input/tex'), {SVG}=fn('output/svg'),
      {liteAdaptor}=fn('adaptors/liteAdaptor'), {RegisterHTMLHandler}=fn('handlers/html');
require(base+'input/tex/ams/AmsConfiguration.js');
const adaptor=liteAdaptor();RegisterHTMLHandler(adaptor);
const tex=new TeX({packages:['base','ams'],formatError:(_j,e)=>{throw e}});
const doc=mathjax.document('',{InputJax:tex,OutputJax:new SVG({fontCache:'none'})});
const output=doc.convert(fs.readFileSync(0,'utf8'),{display:true});
process.stdout.write(adaptor.outerHTML(adaptor.firstChild(output)));
"""

def _mj_layout(src,style,size,ink):
    base=_node_root()
    if not base: raise RuntimeError('mathjax-full SVG unavailable')
    # The standard mathjax-full TeX font is Computer Modern-like, not a Times substitute.
    if style!='latex':raise RuntimeError('This MathJax installation lacks a matched STIX output font')
    svg=_run([shutil.which('node'),'-e',_JS,base],input=src.encode())
    root=ET.fromstring(svg)
    if b'data-mml-node="merror"' in svg:raise ValueError('MathJax parse error')
    x,y,w,h=map(float,root.get('viewBox').split())
    root.attrib.pop('style',None)
    return ET.tostring(root).replace(b'currentColor',('#'+ink).encode()),w*size/1000,h*size/1000,(-y-250)*size/1000

def _normal(svg,w,h):
    """Reject font/raster dependencies. Expand local glyph definitions for Office."""
    from copy import deepcopy
    root=ET.fromstring(svg,ET.XMLParser(resolve_entities=False,no_network=True))
    if root.tag!='{'+SVG+'}svg':raise ValueError('Expected SVG root')
    root.set('width','%.5fpt'%w)
    root.set('height','%.5fpt'%h)
    if not root.get('viewBox'):root.set('viewBox','0 0 %.5f %.5f'%(w,h))
    refs={o.get('id'):o for o in root.iter() if o.get('id')}
    for el in list(root.iter()):
        if not isinstance(el.tag,str):continue
        tag=ET.QName(el).localname
        if tag in ('text','tspan','image','foreignObject','script','style','font'):
            raise ValueError('SVG must contain outlines only: '+tag)
        if tag=='use':
            link=el.get('{http://www.w3.org/1999/xlink}href') or el.get('href','')
            if not link.startswith('#') or link[1:] not in refs:raise ValueError('Missing SVG glyph')
            g=ET.Element('{'+SVG+'}g')
            for key in ('fill','fill-opacity','stroke','opacity'):
                if key in el.attrib:g.set(key,el.get(key))
            g.set('transform',(el.get('transform','')+' translate('+el.get('x','0')+' '+el.get('y','0')+')').strip())
            glyph=deepcopy(refs[link[1:]])
            glyph.attrib.pop('id',None)
            g.append(glyph)
            el.getparent().replace(el,g)
    if not root.findall('.//{'+SVG+'}path'):raise ValueError('Empty equation')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)

def _png(svg,w,h):
    # Rasterize exactly the same paths as the scalable picture, including alpha.
    x,y=round(w*DPI/72),round(h*DPI/72)
    if min(x,y)<2 or x*y>30_000_000:raise ValueError('Invalid formula canvas')
    try:
        import pymupdf
    except ImportError:
        import cairosvg
        data=cairosvg.svg2png(bytestring=svg,output_width=x,output_height=y)
        with Image.open(io.BytesIO(data)) as src:im=src.convert('RGBA')
    else:
        with pymupdf.open(stream=svg,filetype='svg') as doc:
            p=doc[0]
            pix=p.get_pixmap(matrix=pymupdf.Matrix((x-.001)/p.rect.width,(y-.001)/p.rect.height),alpha=True)
            # MuPDF's PNG writer converts premultiplied alpha back to straight alpha.
            pix.set_dpi(DPI,DPI)
            with Image.open(io.BytesIO(pix.tobytes('png'))) as src:im=src.convert('RGBA')
    with im:
        if not im.getbbox() or im.getchannel('A').getextrema()[0]!=0:
            raise ValueError('Empty or opaque math fallback')
        out=io.BytesIO()
        im.save(out,format='PNG',dpi=(DPI,DPI))
        return out.getvalue()

def _validate(src):
    if not isinstance(src,str) or not src.strip() or len(src)>12000:
        raise ValueError('Supply a single LaTeX math source string without dollar signs.')
    # Source can come from a presentation's alt text. Accept math commands only.
    if re.search(r'(?<!\\)[$%#]|\^\^|[\x00-\x08\x0b\x0c\x0e-\x1f]',src):
        raise ValueError('Invalid LaTeX math input')
    if re.search(r'\\(?:begin|end)\s*\{(?![bpvBV]?matrix\}|aligned\}|cases\}|gathered\}|array\}|smallmatrix\})',src):
        raise ValueError('Only math environments are allowed')
    if re.search(r'\\(?:input|include|write|read|open|close|usepackage|document|new|special|csname|def|edef|gdef|let|catcode|directlua|pdf|shipout|immediate|loop|scantokens|expandafter|verb|every|font|usefont|output|jobname|file|url|href|html|require|renew|Declare|typeout|command|@)',src,re.I):
        raise ValueError('Non-mathematical command in equation')

@lru_cache(maxsize=24)
def render(source,style='mathtype',size=15.5,ink='171A1E',backend='auto'):
    _validate(source)
    if style not in STYLES or backend not in BACKENDS:raise ValueError('Unknown style or backend')
    if not 14<=size<=16:raise ValueError('Match the surrounding 14–16 pt body. Do not scale a formula to fill a box.')
    if not re.fullmatch('[0-9A-Fa-f]{6}',ink):raise ValueError('Use a six-digit RGB color')
    errors=[]
    choices=[backend] if backend!='auto' else ['tex','mathjax','mathtext']
    for name in choices:
        try:
            if name=='tex': layout=_tex_layout
            elif name=='mathjax': layout=_mj_layout
            else: from mathtext_layout import layout
            svg,w,h,axis=layout(source,style,size,ink)
            svg=_normal(svg,w,h)
            try:png=_png(svg,w,h)
            except ImportError:
                if name!='mathtext':raise
                from mathtext_layout import agg_png
                png=agg_png(source,style,size,ink,DPI)
            return Formula(svg,png,w,h,axis,name,size,style)
        except Exception as exc:
            if backend!='auto':raise
            errors.append(name+': '+str(exc))
    raise ValueError('No faithful math rendering available. '+' | '.join(errors))


def _rect(rect,form,align):
    x,y,w,h=rect
    if align not in ('ctr','l','r') or min(w-form.width,h-form.height)<-.075:
        raise ValueError('Reserve more space (%.2f × %.2f pt required; %.2f × %.2f pt available); never stretch math.'
                         %(form.width,form.height,w,h))
    return (x+(w-form.width)*{'l':0,'ctr':.5,'r':1}[align],y+(h-form.height)/2,
            form.width,form.height)

def _key(form,ink,slot,align):
    # Stored separately from plain LaTeX alt text. Preserve the usable width and
    # height as layout limits, allowing authors to move the row before refresh.
    return 'ppt-doctor|%s|%g|%s|%.3f|%.3f|%s|%s'%(form.style,form.size,ink,slot[2],slot[3],align,form.backend)

def _rid(rels,prefix):
    ids={r.get('Id') for r in rels}
    i=1
    while f'{prefix}{i}' in ids:i+=1
    return f'{prefix}{i}'

def equation_row(slide,source,rect,number=None,size=15.5,align='ctr',*,style='mathtype',
                 body_size=None,number_size=13.5,ink='171A1E',backend='auto'):
    """Return (SVG with transparent PNG fallback, editable right-hand number or None)."""
    from build_deck_base import add,transform,relationship
    if body_size is not None and abs(size-body_size)>1.5:
        raise ValueError('Match the nearby body text')
    if number is not None and not 13<=number_size<=14:raise ValueError('Use 13–14 pt equation numbers')
    slide.check(rect)
    x,y,w,h=rect
    label='' if number is None else '('+str(number).strip('()')+')'
    nw=max(34,len(label)*number_size*.56+5) if label else 0
    slot=x,y,w-nw-(8 if label else 0),h
    form=render(source,style,size,ink,backend)
    bounds=_rect(slot,form,align)
    deck=slide.deck
    obj=slide._new('Pic','math.latex'+label)
    obj[0][0].set('descr',source)
    obj[0][0].set('title',_key(form,ink,slot,align))
    add(obj[0][1],'a:picLocks',noChangeAspect=1)
    blips={}
    n=len(deck.extra)//2+1
    while any('ppt/media/equation%d.%s'%(n,ext) in parts for ext in ('svg','png')
              for parts in (deck.extra,deck.static)):n+=1
    for ext,data in [('png',form.png),('svg',form.svg)]:
        name='equation%d.%s'%(n,ext)
        part='ppt/media/'+name
        deck.extra[part]=data
        if ext=='svg':deck.overrides[part]='image/svg+xml'
        blips[ext]=rid=_rid(slide.rels,'rEquation')
        relationship(slide.rels,rid,'image','../media/'+name)
    fill=add(obj,'p:blipFill')
    base=add(fill,'a:blip')
    base.set(q('r:embed'),blips['png'])
    extra=add(add(base,'a:extLst'),'a:ext',uri=EXT)
    svg=ET.SubElement(extra,'{'+ASVG+'}svgBlip',nsmap={'asvg':ASVG})
    svg.set(q('r:embed'),blips['svg'])
    add(add(fill,'a:stretch'),'a:fillRect')
    sp=add(obj,'p:spPr')
    transform(sp,bounds)
    add(add(sp,'a:prstGeom',prst='rect'),'a:avLst')
    num=None
    if label:
        # Centre the native Times number on the real math axis, not the image box.
        cy=bounds[1]+form.axis
        num=slide._shape('math.number'+label,(x+w-nw,cy-10.5,nw,21),label,number_size,
                         ink=ink,bold=False,align='r',spacing=100)
        num.find('p:txBody/a:bodyPr',NS).set('rIns','38100')
        for pr in num.findall('.//a:rPr',NS):
            pr.set('lang','en-US')
            pr.find(q('a:latin')).set('typeface','Times New Roman')
    return obj,num

def _xml(obj):
    return ET.tostring(obj,encoding='utf-8',xml_declaration=True,standalone=True)

def _coords(pic,geom):
    tf=pic.find('p:spPr/a:xfrm',NS)
    for node,names,pair in zip((tf[0],tf[1]),(('x','y'),('cx','cy')),(geom[:2],geom[2:])):
        for name,value in zip(names,pair):node.set(name,str(round(value*12700)))

def _streams(z,path,item):
    rel=links(z,path)
    ref=item.find('p:blipFill/a:blip',NS)
    svg=ref.find('.//{'+ASVG+'}svgBlip') if ref is not None else None
    if svg is None:raise ValueError('Missing SVG relationship')
    return [rel[tag.get(q('r:embed'))] for tag in (svg,ref)]

def _write(z,updates,dest):
    """Bounded, non-overwriting PPTX export. The original ZIP is never opened writable."""
    dest=Path(dest).resolve()
    if dest.suffix.lower()!='.pptx' or dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,suffix='.partial') as tmp:temp=Path(tmp.name)
    try:
        with ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=3) as out:
            for member in z.infolist():
                k=member.filename
                if k not in updates:
                    with z.open(member) as a,out.open(k,'w') as b:shutil.copyfileobj(a,b,1024*512)
            for k,data in updates.items():out.writestr(k,data)
        if os.name=='nt':temp.rename(dest)
        else:os.link(temp,dest)
    finally:temp.unlink(missing_ok=True)

def refresh(src,dest,*,pages=None,style=None,backend='auto',size=None):
    """Refresh only matching formula objects using their edited PowerPoint Alternative Text."""
    updates={}
    report=[]
    with ZipFile(src) as z:
        main=entries(z,'ppt/presentation.xml','sldId')
        content=ET.fromstring(z.read('[Content_Types].xml'))
        from collections import Counter
        use_count=Counter(k for p in main for k in links(z,p).values() if k.startswith('ppt/media/'))
        occupied=set(z.namelist())
        for i,path in enumerate(main,1):
            if pages and i not in pages:continue
            root=ET.fromstring(z.read(path))
            rels=ET.fromstring(z.read(relationships(path)))
            changed=False
            for pic in root.iter(q('p:pic')):
                meta=pic[0][0]
                key=meta.get('title','')
                if not key.startswith('ppt-doctor|'):continue
                _,sty,pt,ink,sw,sh,align,_=key.split('|')
                source=meta.get('descr','')
                f=render(source,style or sty,size or float(pt),ink,backend)
                x,y,w,h=geometry(pic)
                aw,ah=float(sw),float(sh)
                slot=(x-(aw-w)*{'l':0,'ctr':.5,'r':1}[align],y-(ah-h)/2,aw,ah)
                bounds=_rect(slot,f,align)
                _coords(pic,bounds)
                meta.set('title',_key(f,ink,slot,align))
                base=pic.find('p:blipFill/a:blip',NS)
                svg=base.find('.//{'+ASVG+'}svgBlip')
                if svg is None:raise ValueError('Missing SVG. Original presentation preserved.')
                # Office may reuse one media part for several copies. Retarget only this object.
                for element,ext,data in [(svg,'svg',f.svg),(base,'png',f.png)]:
                    rid=element.get(q('r:embed'))
                    orig=links(z,path)[rid]
                    if not orig.startswith('ppt/media/'):raise ValueError('Embedded media required')
                    shared=(use_count[orig]>1 or len(root.xpath('.//*[@r:embed=$id]',namespaces=NS,id=rid))!=1 or
                            not re.fullmatch('ppt/media/equation[0-9]+[.](svg|png)',orig) or orig in updates)
                    if shared:
                        from build_deck_base import relationship
                        n=1
                        while 'ppt/media/math_%d_%d.%s'%(i,n,ext) in occupied:n+=1
                        orig='ppt/media/math_%d_%d.%s'%(i,n,ext)
                        occupied.add(orig)
                        rid=_rid(rels,'rMath')
                        relationship(rels,rid,'image','../media/'+posixpath.basename(orig))
                        element.set(q('r:embed'),rid)
                        ET.SubElement(content,q('ct:Override'),PartName='/'+orig,ContentType='image/'+('svg+xml' if ext=='svg' else 'png'))
                        updates['[Content_Types].xml']=_xml(content)
                    updates[orig]=data
                sibling=pic.getnext()
                if sibling is not None and sibling.tag==q('p:sp') and sibling[0][0].get('name','').startswith('math.number'):
                    u,v,b,t=geometry(sibling)
                    _coords(sibling,(u,bounds[1]+f.axis-t/2,b,t))
                report.append((i,meta.get('name'),f.backend,f.style))
                changed=True
            if changed:
                updates[path]=_xml(root)
                updates[relationships(path)]=_xml(rels)
        if not report:raise ValueError('No ppt-doctor LaTeX objects on the requested pages')
        _write(z,updates,dest)
    return report

def examples():
    return (r'K_{\mathrm{sec},j}=\frac{Q_j^{+}-Q_j^{-}}{s_j^{+}-s_j^{-}}',
            r'E_j=\left|\oint_{\Gamma_j} Q\,\mathrm{d}s\right|',
            r'\Delta\mathbf{f}_e=k_{\mathrm{t},e}\begin{bmatrix}1&-1\\-1&1\end{bmatrix}'
            r'\begin{bmatrix}\Delta u_{\mathrm{s}}\\\Delta u_{\mathrm{c}}\end{bmatrix}')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',nargs='?',type=Path)
    cli.add_argument('output',nargs='?',type=Path)
    cli.add_argument('--probe',action='store_true')
    cli.add_argument('--pick',action='store_true',help='Choose a presentation interactively')
    cli.add_argument('--style',choices=STYLES)
    cli.add_argument('--backend',default='auto',choices=BACKENDS)
    cli.add_argument('--pages',nargs='+',type=int)
    cli.add_argument('--size',type=float)
    opt=cli.parse_args()
    if opt.probe:print(probe(opt.style or 'mathtype'))
    if opt.pick and not opt.input:
        import tkinter as tk
        from tkinter.filedialog import askopenfilename,asksaveasfilename
        win=tk.Tk()
        win.withdraw()
        fn=askopenfilename(title='选择已编辑公式替代文字的演示文稿',filetypes=[('PowerPoint','*.pptx')])
        if not fn:raise SystemExit(0)
        opt.input=Path(fn)
        new=opt.input.with_name(opt.input.stem+'_rerendered.pptx')
        if new.exists():
            fn=asksaveasfilename(title='请选择新的输出文件名，保留旧版',defaultextension='.pptx',
                                 initialdir=str(new.parent),filetypes=[('PowerPoint','*.pptx')])
            if not fn:raise SystemExit(0)
            opt.output=Path(fn)
    if opt.input:
        dest=opt.output or opt.input.with_name(opt.input.stem+'_rerendered.pptx')
        for record in refresh(opt.input,dest,pages=opt.pages,style=opt.style,backend=opt.backend,size=opt.size):
            print(*record)
        print(dest)
    elif not opt.probe:cli.error('Specify a presentation or --probe')

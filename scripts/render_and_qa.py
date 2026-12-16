"""Render a presentation through desktop PowerPoint and flag measurable layout risks.
Requires Windows, PowerPoint, pywin32, lxml and Pillow. Run on saved files, not open edits.
"""
import argparse
import json
import re
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET
from PIL import Image, ImageDraw, ImageFont
import win32com.client as win32
from inspect_template import BODY, TITLE, NS, entries, links, geometry, q
from math import radians, sin, cos


def intersects(a, b):
    x, y, w, h = a
    u, v, bw, bh = b
    return min(x+w, u+bw)-max(x,u), min(y+h, v+bh)-max(y,v)


def extent(shape):
    return (shape.Left, shape.Top, shape.Width, shape.Height)


def outside(box, safe, tolerance=1.5):
    x,y,w,h = box
    a,b,r,s = safe
    return min(x-a,y-b,a+r-x-w,b+s-y-h) < -tolerance


def text_overflow(shape, rect):
    tf = shape.TextFrame2
    if not tf.HasText:
        return False
    text = tf.TextRange
    return text.BoundHeight > rect[3]+2 or text.BoundWidth > rect[2]+2


def picture_qa(z, slide, root):
    out = []
    targets = links(z, slide)
    for pic in root.iter(q('p:pic')):
        name = pic[0][0].get('name')
        if name.startswith('tpl.'):
            continue
        ref = pic.find('p:blipFill/a:blip', NS)
        source = targets.get(ref.get(q('r:embed'))) if ref is not None else None
        rect = geometry(pic)
        if not source or not rect or not rect[3]:
            out.append(name+' 缺少图源或几何信息')
            continue
        try:
            with z.open(source) as stream, Image.open(stream) as im:
                w,h = im.size
                if name.startswith('sci.figure.'):
                    try:
                        from sci_figure import check_embedded
                        check_embedded(z,slide,pic)
                    except (KeyError,ValueError,TypeError,OSError,ET.XMLSyntaxError) as err:
                        out.append(name+' 科研插图双轨检查失败 '+str(err))
                if name.startswith('math.latex'):
                    from latex_math import _streams,SVG
                    try:
                        svgfile,pngfile=_streams(z,slide,pic)
                        vector=ET.fromstring(z.read(svgfile))
                        if (not vector.findall('.//{'+SVG+'}path') or
                            vector.xpath('.//*[local-name()="text" or local-name()="image" or local-name()="foreignObject"]')):
                            out.append(name+' 公式 SVG 未完全转为轮廓')
                        if not pic[0][0].get('descr','').strip():
                            out.append(name+' 缺少 LaTeX 源码')
                        key=pic[0][0].get('title','').split('|')
                        if len(key)!=8 or not 14<=float(key[2])<=16:
                            out.append(name+' 公式需保存 14–16 pt 的排版设置')
                        if im.format!='PNG' or 'A' not in im.getbands() or im.getchannel('A').getextrema()[0]!=0:
                            out.append(name+' 缺透明 PNG')
                        if min(w*72/rect[2],h*72/rect[3])<594 or im.info.get('dpi',(0,))[0]<599:
                            out.append(name+' 未达 600 dpi 或公式已被放大')
                    except (KeyError,ValueError,ET.XMLSyntaxError) as err:
                        out.append(name+' 公式源或双轨关系异常 '+str(err))
        except (ValueError, OSError):
            out.append(name+' 矢量或未知图像格式，需目检')
            continue
        crop = pic.find('p:blipFill/a:srcRect',NS)
        if crop is not None:
            w *= 1 - sum(float(crop.get(k,0)) for k in 'lr')/100000
            h *= 1 - sum(float(crop.get(k,0)) for k in 'tb')/100000
        if min(w,h)<=0 or abs(rect[2]*h/(rect[3]*w)-1)>.012:
            out.append(name+' 纵横比异常')
    return out


def _leaves(objects, parent=''):
    for sh in objects:
        if sh.Type==6:
            yield from _leaves(sh.GroupItems, parent+sh.Name+'/')
        else:
            yield sh, parent+sh.Name


def _rotated(shape, box):
    x,y,w,h=box
    r=radians(shape.Rotation)
    tw,th=abs(w*cos(r))+abs(h*sin(r)),abs(w*sin(r))+abs(h*cos(r))
    return x+(w-tw)/2, y+(h-th)/2, tw, th


def _native(root, counts, findings):
    """Inspect mathematical structures and route endpoint IDs, independently of COM."""
    math='{http://schemas.openxmlformats.org/officeDocument/2006/math}'
    for key,tag in [('omml','oMath'),('fraction','f'),('integral','nary'),('matrix','m')]:
        counts[key]=sum(1 for _ in root.iter(math+tag))
    counts['latex']=sum(p[0][0].get('name','').startswith('math.latex') for p in root.iter(q('p:pic')))
    nodes={sh[0][0].get('id') for sh in root.iter(q('p:sp'))
           if sh[0][0].get('name','').startswith('node.')}
    for obj in root.iter(q('p:sp')):
        name=obj[0][0].get('name','')
        if name.startswith('math.equation'):
            if obj.find('.//'+math+'oMath') is None:
                findings.append(name+' 缺少原生 OMML')
            # Check the base size, not the smaller integral control or script glyphs.
            bases=obj.xpath('p:txBody/a:p/a:pPr/a:defRPr/@sz',namespaces=NS)
            runs=[pr.get('sz') for run in obj.iter(math+'r') for pr in run.findall(q('a:rPr')) if pr.get('sz')]
            if any(not 1500 <= int(sz) <= 1700 for sz in bases+runs):
                findings.append(name+' 公式须与正文同级，检查 15–17 pt 基字号')
        if name.startswith('text.符号说明'):
            for r in obj.findall('.//a:r',NS):
                text=r.findtext('a:t','',NS)
                pr=r.find('a:rPr',NS)
                if pr is None:findings.append(name+' 文字没有明确字体');continue
                if any('一'<=v<='鿿' for v in text) and pr.xpath('./a:ea/@typeface',namespaces=NS)!=['微软雅黑']:
                    findings.append(name+' 中文未锁定微软雅黑')
                if pr.xpath('./a:latin/@typeface',namespaces=NS)!=['Times New Roman']:
                    findings.append(name+' 西文非 Times New Roman')
                if pr.get('baseline','0')!='0' and pr.get('i')=='1':
                    findings.append(name+' 请核查说明性下标的正斜体')
        if name.startswith('math.number'):
            if any(v!='Times New Roman' for v in obj.xpath('.//a:rPr/a:latin/@typeface',namespaces=NS)):
                findings.append(name+' 编号须用 Times New Roman')
            if any(not 1300 <= int(sz) <= 1400 for sz in obj.xpath('.//a:rPr/@sz',namespaces=NS)):
                findings.append(name+' 式号须为 13–14 pt')
    for obj in root.iter(q('p:cxnSp')):
        name=obj[0][0].get('name','')
        if not name.startswith(('flow.','return.')):
            continue
        counts['route']+=1
        ends=[obj.find('./p:nvCxnSpPr/p:cNvCxnSpPr/a:'+key,NS) for key in ('stCxn','endCxn')]
        if any(e is None or e.get('id') not in nodes or e.get('idx') not in {'0','1','2','3'} for e in ends):
            findings.append(name+' 连接端口或目标节点无效')


BAD_HEAD='、，。；：！？）》】〉〕」』”’'
BAD_TAIL='（《【〈〔「『“‘'
def inspect_lines(shape, name, alerts):
    """PowerPoint reports actual visual lines (including soft wraps); never guess from widths."""
    if name.startswith(('math.', 'field.')):return
    try:
        r=shape.TextFrame.TextRange
        raw=r.Text or ''
        if not any('\u3400'<=c<='\u9fff' for c in raw):return
        if not any(c in BAD_HEAD+BAD_TAIL for c in raw):return
        for i in range(1,r.Lines().Count+1):
            line=(r.Lines(i,1).Text or '').strip(' \r\n\t\v\u200b\ufeff\u3000\xa0')
            if line and (line[0] in BAD_HEAD or line[-1] in BAD_TAIL):
                alerts.append(f'{name} 第{i}行标点避头尾：{line[:55]}')
    except Exception as ex:
        alerts.append(f'{name} 实际断行未检：{type(ex).__name__}')

RHYTHM='连续通栏：'
def check_sequence(report):
    count=0
    last=0
    for item in sorted(report,key=lambda r:r['page']):
        item['warnings']=[v for v in item['warnings'] if not v.startswith(RHYTHM)]
        if last+1!=item['page']:count=0
        count=count+1 if item['counts'].get('full_footer') else 0
        last=item['page']
        if count>2:item['warnings'].append(RHYTHM+'同式结论带已连续使用三页，请改为图下注解、侧栏或因果递进。')

def check_guides(root,counts,flags,strict=False):
    pics={p[0][0].get('id'):p[0][0].get('name','') for p in root.iter(q('p:pic'))
          if p[0][0].get('name','').startswith('fig.')}
    guided=set()
    for p in root.iter(q('p:cNvPr')):
        name=p.get('name','')
        if name.startswith(('mark.focus.','guide.focus.','line.focus.')):
            guided.add(name.split('.')[2])
    counts['guided']=len(guided & set(pics))
    counts['scientific']=sum(1 for p in root.iter(q('p:pic')) if p[0][0].get('name','').startswith('sci.figure.'))
    for group in root.iter(q('p:grpSp')):
        title=group[0][0].get('name','')
        if any(word in title for word in ('锁频','滞回环','振幅响应','循环剪力与滑移关系')) and group.findall('.//a:custGeom',NS):
            flags.append(title+' 发现手拼曲线，请使用 sci_figure.py 生成。')
    if strict:
        for ident,label in pics.items():
            if ident not in guided:flags.append(label+' 外文原图缺少原生导览，请核对图组共享的标注。')

def check_body_style(root,theme,counts,findings):
    """Inspect DrawingML in authored body objects. Preserve template labels and figure colours."""
    counts.update(native_heads=0,reference_rows=0)
    for sh in root.iter(q('p:sp')):
        name=sh[0][0].get('name','')
        if name.startswith('mark.领题'):
            findings.append('独立竖条领题，改用段落原生项目符号')
        if not name.startswith('text.'):continue
        text=''.join(t.text or '' for t in sh.iter(q('a:t'))).strip()
        box=geometry(sh)
        if name in ('text.分题','text.二级导览','text.汇报点'):
            for pp in sh.findall('p:txBody/a:p/a:pPr',NS):
                mark=pp.find('a:buChar',NS)
                symbol=mark.get('char','') if mark is not None else ''
                if symbol in ('□','▫','◻','▢') or (name!='text.汇报点' and symbol not in ('●','■','◆')):
                    findings.append(name+' 请用随段落移动的实心标记')
                elif symbol and name!='text.汇报点':
                    counts['native_heads']+=1
        if name in ('text.参考文献','text.出处','text.文献'):
            counts['reference_rows']+=1
            if not re.match(r'^\[[1-9]\d*\]\s+',text) or re.search('文献依据|资料来源|原图|待补充|待核定',text):
                findings.append(name+' 应以 [序号] 起排，只保留文献信息')
            for pr in sh.findall('p:txBody/a:p/a:r/a:rPr', NS):
                required=(('a:latin','typeface',('Times New Roman',)),('a:ea','typeface',('微软雅黑',)),
                          ('a:solidFill/a:srgbClr','val',('111111','000000')))
                if any(pr.find(path,NS) is None or pr.find(path,NS).get(attr) not in values
                       for path,attr,values in required):
                    findings.append(name+' 请核对黑色、微软雅黑和 Times New Roman')
                    break
            if box and (box[0]+box[2]>922 or box[1]+box[3]>540):
                findings.append(name+' 未避开页码或底边')
        elif box and box[1]>=460 and re.search(r'^(?:适用边界|资料来源|文献依据|原图|式[（(]\d+)|[\[【]待(?:核|填|补)',text):
            findings.append(name+' 页脚补充说明请放入演讲者备注')
        if theme=='blue':
            for c in sh.findall('p:txBody/a:p/a:r/a:rPr/a:solidFill/a:srgbClr', NS):
                if c.get('val','').upper() in ('B64D28','B13924','A63825','A45012'):
                    findings.append(name+' 正文强调改用正红')
                    break

def scan_slide(slide, role, theme, canvas, root=None, paper=False):
    findings, boxes, todo = [], [], []
    counts = dict.fromkeys(('table','picture','connector','text','chart','route','bound'),0)
    if root is not None:
        _native(root, counts, findings)
        check_guides(root,counts,findings,paper)
        if role in ("body","gallery"):check_body_style(root,theme,counts,findings)
    counts['full_footer']=0
    mask=None
    for sh,display in _leaves(slide.Shapes):
        name=sh.Name
        rect=extent(sh)
        visible=_rotated(sh,rect)
        is_art='tpl.art-' in display
        in_body=theme and role in ('body','gallery')
        if sh.Connector or sh.Type==9:
            counts['connector']+=1
            if name.startswith(('flow.','return.')):
                c=sh.ConnectorFormat
                if c.BeginConnected and c.EndConnected:
                    counts['bound']+=1
                else:
                    findings.append(display+' PowerPoint 未识别双端绑定')
            continue
        # Some inherited text boxes include a transparent paragraph tail past the edge.
        # Their visible text is always checked below.
        native_text = name.startswith('slot.') and sh.HasTextFrame and sh.TextFrame2.HasText and not sh.Fill.Visible and not sh.Line.Visible
        if not native_text and not is_art and outside(visible, canvas):
            findings.append(display+' 超出画布')
        if name.startswith('panel.结论带') and in_body and rect[2]>=canvas[2]*.80 and rect[1]+rect[3]>=canvas[3]*.87:
            counts['full_footer']=1
        if name=='mark.题签底':
            mask=rect
            if rect[3]>5:findings.append('题签底过高，检查异色补丁')
        reserve = name.startswith(('node.','nav.','tag.','band.'))
        collision=visible
        if sh.HasTable:
            counts['table']+=1
            table=sh.Table
            for i in range(1,table.Rows.Count+1):
                for j in range(1,table.Columns.Count+1):
                    cell=table.Cell(i,j).Shape
                    inspect_lines(cell,f'{display} 单元格 {i},{j}',findings)
                    if text_overflow(cell,(0,0,table.Columns(j).Width,table.Rows(i).Height)):
                        findings.append(f'{display} 单元格 {i},{j} 文字溢出')
        elif sh.HasChart:
            counts['chart']+=1
        elif sh.HasTextFrame and sh.TextFrame2.HasText:
            counts['text']+=1
            inspect_lines(sh,display,findings)
            tr=sh.TextFrame2.TextRange
            if name.startswith(('missing.','slot.fig')) or (name.startswith('slot.') and
                    any(t in tr.Text for t in ('待补','待填','待插图'))):
                todo.append(tr.Text.replace('\r',' '))
            actual=(tr.BoundLeft,tr.BoundTop,tr.BoundWidth,tr.BoundHeight)
            if mask and name=='text.压边题签':
                if mask[0]+mask[2]-actual[0]-actual[2]>9:findings.append('题签遮线过宽')
                mask=None
            if not is_art and not name.startswith('tpl.') and outside(actual,visible,3):
                findings.append(f'{display} 文本越框，实占 {actual[2]:.1f} × {actual[3]:.1f} pt，框 {rect[2]:.1f} × {rect[3]:.1f} pt')
            if outside(actual,canvas,2) and not is_art:
                findings.append(display+' 文字超出画布')
            if not reserve:
                collision=actual
        elif sh.Type in (11,13,28,29):
            counts['picture']+=1
        elif name.startswith(('art.','panel.','mark.','band.')):
            # Drawing backgrounds and authored diagrams are intentionally layered.
            # A later opaque panel must still not obscure an earlier text or plot.
            if name.startswith('panel.') and sh.Fill.Visible and sh.Fill.Transparency<.1:
                for label,prev in boxes:
                    if min(intersects(visible,prev))>3:
                        findings.append(display+' 遮挡 '+label)
            continue
        if is_art:
            continue
        if in_body and not name.startswith('field.'):
            safe=TITLE[theme] if name=='tpl.title' or name.startswith('nav.chapter.') else BODY[theme]
            if outside(collision,safe):
                findings.append(display+' 侵入校徽、页眉或分隔线保留区')
        boxes.append((display,collision))
    for (n,a),(m,b) in combinations(boxes,2):
        w,h=intersects(a,b)
        if w>2 and h>2:
            if (n.startswith('guide.focus.') and m.startswith('fig.')) or (m.startswith('guide.focus.') and n.startswith('fig.')):
                counts['labels_on_images']=counts.get('labels_on_images',0)+1
                continue  # Intentional placement on image white space. Review in exported PNG.
            findings.append(f'{n} 与 {m} 相交 {w:.1f} × {h:.1f} pt')
    return findings,counts,todo


def make_overview(out, pages, cell=1280):
    """Two-column contact sheet. Never cover a slide with the page number."""
    out=Path(out)
    gap,tag=20,42
    pages=list(pages)
    if not pages:
        raise ValueError('No pages to assemble')
    with Image.open(out/f'slide_{pages[0]:02d}.png') as first:
        h=round(cell*first.height/first.width)
    sheet=Image.new('RGB',(2*cell+gap*3,((len(pages)+1)//2)*(h+tag+gap)+gap),'#E8EDF2')
    draw=ImageDraw.Draw(sheet)
    try:
        font=ImageFont.truetype('arialbd.ttf',26)
    except OSError:
        font=ImageFont.load_default()
    for j,number in enumerate(pages):
        x=gap+(j%2)*(cell+gap)
        y=gap+(j//2)*(h+tag+gap)
        draw.text((x+3,y+2),f'{number:02d}',fill='#35475B',font=font)
        with Image.open(out/f'slide_{number:02d}.png') as page:
            page.thumbnail((cell,h),Image.Resampling.LANCZOS)
            sheet.paste(page,(x+(cell-page.width)//2,y+tag+(h-page.height)//2))
    path=out/'overview.png'
    sheet.save(path)
    sheet.close()
    return path


def render(source, out, theme=None, selected=None, width=1920, overview=False, paper=False):
    source=Path(source).resolve(strict=True)
    out=Path(out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    results=[]
    pp=win32.DispatchEx('PowerPoint.Application')
    pr=None
    try:
        # A private untitled, read-only copy leaves any user editing session untouched.
        pr=pp.Presentations.Open(str(source),ReadOnly=True,Untitled=True,WithWindow=False)
        canvas=(0,0,pr.PageSetup.SlideWidth,pr.PageSetup.SlideHeight)
        height=round(width*canvas[3]/canvas[2])
        with ZipFile(source) as z:
            ordered=entries(z,'ppt/presentation.xml','sldId')
            if pr.Slides.Count!=len(ordered):
                raise RuntimeError('PowerPoint and file slide counts differ.')
            all_pages=range(1,len(ordered)+1)
            for i in selected or all_pages:
                if i not in all_pages:
                    raise IndexError(i)
                key=ordered[i-1]
                root=ET.fromstring(z.read(key))
                role=root.find(q('p:cSld')).get('name','')
                sl=pr.Slides(i)
                png=out/f'slide_{i:02d}.png'
                sl.Export(str(png),'PNG',width,height)
                with Image.open(png) as image:
                    if image.size!=(width,height):
                        raise RuntimeError(f'Unexpected PNG dimensions: {i}, {image.size}')
                flags,counts,todo=scan_slide(sl,role,theme,canvas,root,paper)
                flags.extend(picture_qa(z,key,root))
                results.append(dict(page=i,role=role,layout=sl.CustomLayout.Index,
                                    image=png.name,counts=counts,warnings=flags,missing=todo))
    finally:
        if pr is not None:
            pr.Close()
    report=out/('qa_selected.json' if selected else 'qa.json')
    merged=results
    if selected and (out/'qa.json').is_file():
        earlier=json.loads((out/'qa.json').read_text('utf-8'))
        combined={row['page']:row for row in earlier+results}
        if set(combined)==set(all_pages):
            merged=[combined[i] for i in all_pages]
    check_sequence(merged)
    if merged is not results:
        (out/'qa.json').write_text(json.dumps(merged,ensure_ascii=False,indent=2),'utf-8')
    report.write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf-8')
    if overview:
        complete=all((out/f'slide_{i:02d}.png').is_file() for i in all_pages)
        make_overview(out,all_pages if complete else selected,min(width,1280))
    return results


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('out',help='Use one dedicated output directory per presentation.')
    parser.add_argument('--theme',choices=['blue','red'])
    parser.add_argument('--pages',type=int,nargs='+',help='Redraw only these one-based pages, reusing the other PNGs.')
    parser.add_argument('--width',type=int,default=1920)
    parser.add_argument('--overview',action='store_true',help='Also assemble overview.png.')
    parser.add_argument('--paper',action='store_true',help='Require focus marks on paper figures. Check overlay positions visually.')
    args=parser.parse_args()
    report=render(args.source,args.out,args.theme,args.pages,args.width,args.overview,args.paper)
    print('Rendered:',len(report),'Pending figures:',sum(len(v['missing']) for v in report))
    for item in report:
        for warning in item['warnings']:
            print(item['page'],warning)
    if any(v['warnings'] for v in report):
        raise SystemExit(2)

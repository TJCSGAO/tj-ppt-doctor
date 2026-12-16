"""Build an editable slide subset from the two shipped prototypes (Python 3.10+, lxml, Pillow).
See references/template-spec.md for the API. All coordinates are PowerPoint points.
"""
import argparse
import posixpath
import uuid
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from PIL import Image
import prototypes
from studio import Components, palette, text_properties
from inspect_template import NS, BODY, TITLE, ASSETS, entries, q, relationships, resolve

INK = '191F25'
MUTED = '405362'


def element(tag, **attrs):
    return ET.Element(q(tag), {k: str(v) for k, v in attrs.items()})


def add(parent, tag, **attrs):
    obj = element(tag, **attrs)
    parent.append(obj)
    return obj


def serialize(tree):
    return ET.tostring(tree, encoding='UTF-8', xml_declaration=True, standalone=True)


def em(pt):
    return round(pt * 12700)


def transform(parent, rect, tag='a:xfrm'):
    x, y, w, h = rect
    obj = add(parent, tag)
    add(obj, 'a:off', x=em(x), y=em(y))
    add(obj, 'a:ext', cx=em(w), cy=em(h))
    return obj


def color(parent, value):
    add(add(parent, 'a:solidFill'), 'a:srgbClr', val=value)


def relationship(tree, rid, kind, target):
    add(tree, 'pr:Relationship', Id=rid, Type=NS['r'] + '/' + kind, Target=target)


def format_run(r, size, face, bold, ink):
    text_properties(r, 'a:rPr', size, ink, bold, face)


def write_text(body, text, size, ink=INK, bold=False, align='l', face='微软雅黑',
               accent='044581', spacing=110, margin=0, field=False):
    for child in list(body):
        body.remove(child)
    bp = add(body, 'a:bodyPr', wrap='square', anchor='ctr', lIns=em(margin),
             rIns=em(margin), tIns=0, bIns=0)
    add(bp, 'a:noAutofit')
    add(body, 'a:lstStyle')
    for line in text.split('\n'):
        if line.count('**') % 2:
            raise ValueError('Unpaired emphasis in ' + line)
        p = add(body, 'a:p')
        pp = add(p, 'a:pPr', algn=align, marL=0, indent=0)
        add(add(pp, 'a:lnSpc'), 'a:spcPct', val=round(spacing*1000))
        for space in ['spcBef','spcAft']:
            add(add(pp, 'a:'+space), 'a:spcPts', val=0)
        add(pp, 'a:buNone')
        text_properties(pp, 'a:defRPr', size, ink, bold, face)
        for i, part in enumerate(line.split('**')):
            if not part:
                continue
            if field:
                r = add(p, 'a:fld', id='{'+str(uuid.uuid4()).upper()+'}', type='slidenum')
            else:
                r = add(p, 'a:r')
            format_run(r, size, face, bold or i % 2 == 1, accent if i%2 else ink)
            add(r, 'a:t').text = part
        text_properties(p, 'a:endParaRPr', size, ink, bold, face)


def inside(rect, bounds):
    x, y, w, h = rect
    a, b, width, height = bounds
    return w >= 0 and h >= 0 and x >= a and y >= b and x+w <= a+width+.01 and y+h <= b+height+.01


def notes(text):
    node = element('p:notes')
    tree = add(add(node, 'p:cSld'), 'p:spTree')
    n = add(tree, 'p:nvGrpSpPr')
    add(n, 'p:cNvPr', id=1, name='')
    add(n, 'p:cNvGrpSpPr')
    add(n, 'p:nvPr')
    add(tree, 'p:grpSpPr')
    for i, role in enumerate(('sldImg','body'), 2):
        sp = add(tree, 'p:sp')
        nv = add(sp, 'p:nvSpPr')
        add(nv, 'p:cNvPr', id=i, name=role)
        add(nv, 'p:cNvSpPr')
        ph = add(add(nv, 'p:nvPr'), 'p:ph', type=role)
        add(sp, 'p:spPr')
        if role == 'body':
            ph.set('idx','1')
            write_text(add(sp, 'p:txBody'), text, 12)
    add(add(node, 'p:clrMapOvr'), 'a:masterClrMapping')
    return node


class Slide(Components):
    def __init__(self, deck, role, title, byline, note, number, keep_body=False):
        self.deck, self.role, self.note = deck, role, note
        self.root, self.rels = deepcopy(deck.prototypes[role])
        self.tree = self.root.find('p:cSld/p:spTree', NS)
        self.uid = max(int(o.get('id')) for o in self.tree.iter(q('p:cNvPr')))
        self.accent = deck.accent
        self.safe = BODY[deck.theme]
        self.root.find(q('p:cSld')).set('name', role)
        self.colors=deck.colors
        prototypes.prepare(self,title,byline,number,keep_body=keep_body)
        if role in ('body','gallery') and deck.first is not None:
            # Real slide-number field in the margin, clear of the closing statement.
            self._shape('field.page',(930,512,23,17),str(deck.first+len(deck.slides)),11.5,
                        self.colors['folio'],False,'ctr',field=True,spacing=100)

    def fill_slot(self, key, text):
        return prototypes.fill_slot(self,key,text)

    def fill_image(self, key, path, alt):
        """Replace one figure slot without changing the prototype's z-order or its geometry."""
        from inspect_template import geometry
        slot=prototypes._slot(self.tree,key)
        if slot.getparent() is not self.tree or not slot[0][0].get('name','').startswith('slot.fig'):
            raise ValueError('Expected a top-level prototype figure slot')
        image=self.image(path,geometry(slot),alt)
        image[0][0].set('id',slot[0][0].get('id'))
        self.tree.remove(image)
        self.tree.replace(slot,image)
        return image

    def figure_band(self, figures, rect=None, *, weights=None, gap=14, title_height=22, size=14):
        """Fit any sequence of (path, caption) pairs, preserving aspect ratio and the label relationship.
        If rect is omitted, consume the original template's complete figure band in this working slide.
        """
        from inspect_template import geometry
        from studio import partition
        figures=list(figures)
        weights=weights or [1]*len(figures)
        if len(figures)!=len(weights) or not figures:
            raise ValueError('One positive width per figure required')
        slots=[]
        if rect is None:
            slots=[o for o in list(self.tree)[2:] if o.find('./*/p:cNvPr',NS) is not None
                   and o[0][0].get('name','').startswith(('slot.fig','slot.caption'))]
            if not slots: raise ValueError('Supply a band rectangle or retain a figure template')
            areas=[geometry(o) for o in slots if o[0][0].get('name','').startswith('slot.fig')]
            x=min(t[0] for t in areas)
            y=min(t[1] for t in areas)
            rect=(x,y,max(t[0]+t[2] for t in areas)-x,max(t[1]+t[3] for t in areas)-y)
        self.check(rect)
        if rect[3] <= title_height + 4: raise ValueError('Band too short for image and caption')
        cells=partition(rect,weights,gap)
        for o in slots: self.tree.remove(o)
        groups=[]
        for (x,y,w,h),(src,caption) in zip(cells,figures):
            start=len(self.tree)
            self.image(src,(x,y,w,h-title_height-4),caption)
            self.label(caption,(x,y+h-title_height,w,title_height),size,bold=True,align='ctr',name='图名')
            groups.append(self.group_from(start,caption))
        return groups

    def _new(self, tag, name):
        self.uid += 1
        item = add(self.tree, 'p:'+tag[0].lower()+tag[1:])
        nv = add(item, 'p:nv'+tag+'Pr')
        add(nv, 'p:cNvPr', id=self.uid, name=name)
        add(nv, 'p:cNv'+tag+'Pr')
        add(nv, 'p:nvPr')
        return item

    def _shape(self, name, rect, text, size, ink=INK, bold=False, align='l',
               fill=None, edge=None, dash=False, margin=0, spacing=110, field=False):
        obj = self._new('Sp', name)
        sp = add(obj, 'p:spPr')
        transform(sp, rect)
        add(add(sp, 'a:prstGeom', prst='rect'), 'a:avLst')
        if fill:
            color(sp, fill)
        else:
            add(sp, 'a:noFill')
        line = add(sp, 'a:ln', w=em(1.1))
        if edge:
            color(line, edge)
            if dash:
                add(line, 'a:prstDash', val='dash')
        else:
            add(line, 'a:noFill')
        if text:
            write_text(add(obj, 'p:txBody'), text, size, ink, bold, align,
                       accent=self.colors['focus'], margin=margin, spacing=spacing, field=field)
        return obj

    def check(self, rect):
        if self.role not in ('body','gallery') or not inside(rect, self.safe):
            raise ValueError(f'Outside {self.role} content envelope: {rect}, allowed {self.safe}')

    def text(self, text, rect, size=18, *, name='文字', **style):
        self.check(rect)
        return self._shape('text.'+name, rect, text, size, **style)

    def node(self, text, rect, *, primary=False, size=17, name='流程节点'):
        return self.route().node(name,text,rect,kind='focus' if primary else 'input',size=size)

    def placeholder(self, instruction, rect):
        self.check(rect)
        if not instruction.strip():
            raise ValueError('Specify the object, view and required marks.')
        return self._shape('missing.待补图', rect, '待补图\n'+instruction, 16, MUTED,
                           False, 'ctr', 'FAFBFC', '8093A0', True, 12, 132)

    def line(self, start, end, *, ink=None, width=1.3, arrow=False, dash=False,
             name='示意线', bind=None):
        x, y = start
        u, v = end
        rect = (min(x,u), min(y,v), abs(u-x), abs(v-y))
        self.check(rect)
        obj = self._new('CxnSp', 'line.'+name)
        if bind:
            for key, (target, index) in zip(('stCxn','endCxn'), bind):
                add(obj[0][1], 'a:'+key, id=target[0][0].get('id'), idx=index)
        sp = add(obj, 'p:spPr')
        tf = transform(sp, rect)
        if u < x:
            tf.set('flipH','1')
        if v < y:
            tf.set('flipV','1')
        add(add(sp, 'a:prstGeom', prst='line'), 'a:avLst')
        stroke = add(sp, 'a:ln', w=em(width))
        color(stroke, ink or self.accent)
        if dash:
            add(stroke, 'a:prstDash', val='dash')
        if arrow:
            add(stroke, 'a:tailEnd', type='triangle', w='med', len='med')
        return obj

    def image(self, path, rect, alt):
        self.check(rect)
        path = Path(path).resolve(strict=True)
        with Image.open(path) as im:
            if im.format not in ('JPEG', 'PNG') or im.getexif().get(274, 1) != 1:
                raise ValueError('Use an upright PNG or JPEG. Normalize EXIF orientation first.')
            ext = 'jpg' if im.format == 'JPEG' else 'png'
            w, h = im.size
        x, y, bw, bh = rect
        ratio = min(bw/w, bh/h)
        dw, dh = w*ratio, h*ratio
        dest = self.deck.media.setdefault(path, 'ppt/media/evidence%d.%s' % (len(self.deck.media)+1, ext))
        rid = f'rPic{self.uid+1}'
        relationship(self.rels, rid, 'image', '../media/'+posixpath.basename(dest))
        obj = self._new('Pic','fig.'+alt)
        obj[0][0].set('descr', alt)
        add(obj[0][1], 'a:picLocks', noChangeAspect=1)
        fill = add(obj, 'p:blipFill')
        add(fill, 'a:blip').set(q('r:embed'), rid)
        add(add(fill, 'a:stretch'), 'a:fillRect')
        sp = add(obj, 'p:spPr')
        transform(sp, (x+(bw-dw)/2,y+(bh-dh)/2,dw,dh))
        add(add(sp, 'a:prstGeom', prst='rect'), 'a:avLst')
        return obj

    def table(self, rows, x, y, widths, heights, size=16, align=None):
        if len(rows) != len(heights) or any(len(row) != len(widths) for row in rows):
            raise ValueError('Table grid and row sizes disagree.')
        rect = (x,y,sum(widths),sum(heights))
        self.check(rect)
        obj = self._new('GraphicFrame', 'table.三线表')
        transform(obj, rect, 'p:xfrm')
        data = add(add(obj,'a:graphic'), 'a:graphicData', uri='http://schemas.openxmlformats.org/drawingml/2006/table')
        table = add(data, 'a:tbl')
        add(table, 'a:tblPr')
        grid = add(table, 'a:tblGrid')
        for w in widths:
            add(grid, 'a:gridCol', w=em(w))
        for i, row in enumerate(rows):
            tr = add(table, 'a:tr', h=em(heights[i]))
            for j, val in enumerate(row):
                tc = add(tr,'a:tc')
                justification = align[j] if i and align else 'ctr'
                write_text(add(tc, 'a:txBody'), str(val), size, INK, i == 0, justification,
                           accent=self.colors['focus'], spacing=102)
                pr = add(tc, 'a:tcPr', marL=em(7), marR=em(7), marT=0, marB=0, anchor='ctr')
                for side in 'LRTB':
                    edge = (side=='T' and i==0) or (side=='B' and i==len(rows)-1)
                    middle = side=='B' and i==0
                    ln = add(pr, 'a:ln'+side, w=em(1.35 if edge else .8))
                    if edge or middle:
                        color(ln, '283744')
                    else:
                        add(ln,'a:noFill')
                add(pr, 'a:noFill')
        return obj

class Deck:
    def __init__(self, theme='blue', first=1, *, manual=False, colors=None):
        if theme not in BODY:
            raise ValueError('Choose blue or red.')
        self.theme, self.first = theme, first
        self.colors=palette(theme,**(colors or {}))
        self.manual=manual
        self.extra, self.overrides = {}, {}
        self.accent, self.tint = ('044581','EFF5FA') if theme=='blue' else ('B7282D','FCF2F2')
        self.media, self.slides, self.prototypes = {}, [], {}
        with ZipFile(resolve(theme)) as z:
            for part in entries(z, 'ppt/presentation.xml', 'sldId'):
                root = ET.fromstring(z.read(part))
                key = root.find(q('p:cSld')).get('name')
                self.prototypes[key] = (root, ET.fromstring(z.read(relationships(part))))
            self.static = {k:z.read(k) for k in z.namelist() if not k.startswith('ppt/slides/')}
        if not {'cover','body','outline','section','closing'} <= set(self.prototypes):
            raise ValueError('Asset prototype names have changed. Inspect template before proceeding.')

    def page(self, title='', role='body', *, byline='', note='', number=1, keep_body=False):
        if not title.strip() and role not in ('closing','outline'):
            raise ValueError('Supply a title.')
        slide = Slide(self, role, title, byline, note, number, keep_body)
        if self.manual:
            for tr in slide.root.iter(q('p:transition')):
                tr.attrib.pop('advTm',None)
                tr.set('advClick','1')
        self.slides.append(slide)
        return slide

    def outline(self, items, active=None, *, note=''):
        if active is not None and not 1<=active<=len(items):
            raise ValueError('Invalid one-based active index')
        role='outline'
        if active and self.theme=='red':
            role={1:'section',2:'section2',3:'section3'}.get(active,'section')
        s=self.page(items[active-1] if active else ('汇报大纲' if self.theme=='blue' else '目录'),
                    role,number=active or 1,note=note)
        prototypes.agenda(s,items,active)
        return s

    def save(self, filename):
        dest = Path(filename).resolve()
        if dest in self.media:
            raise ValueError('Cannot overwrite a source image.')
        if not self.slides or dest.suffix.lower() != '.pptx' or dest.is_relative_to(ASSETS.resolve()):
            raise ValueError('Use a new nonempty .pptx outside assets.')
        files = {**self.static, **self.extra}
        manifest = ET.fromstring(files['[Content_Types].xml'])
        main = 'ppt/presentation.xml'
        pres = ET.fromstring(files[main])
        rels = ET.fromstring(files[relationships(main)])
        for item in list(manifest):
            if item.get('PartName','').startswith('/ppt/slides/'):
                manifest.remove(item)
        for r in list(rels):
            if r.get('Type').endswith('/slide'):
                rels.remove(r)
        ids = pres.find(q('p:sldIdLst'))
        ids.clear()
        pres.set('firstSlideNum', str(self.first if self.first is not None else 1))
        def declare(path, kind):
            add(manifest,'ct:Override',PartName='/'+path,
                ContentType='application/vnd.openxmlformats-officedocument.presentationml.'+kind+'+xml')
        for i, page in enumerate(self.slides,1):
            path = f'ppt/slides/slide{i}.xml'
            rid = f'rSlide{i}'
            add(ids, 'p:sldId', id=255+i).set(q('r:id'),rid)
            relationship(rels, rid, 'slide', path[4:])
            declare(path, 'slide')
            links = deepcopy(page.rels)
            if page.note:
                part = f'ppt/notesSlides/notesSlide{i}.xml'
                declare(part, 'notesSlide')
                files[part] = serialize(notes(page.note))
                relationship(links, 'rNote', 'notesSlide', '../'+part[4:])
                nr = element('pr:Relationships')
                relationship(nr,'rId1','notesMaster','../notesMasters/notesMaster1.xml')
                relationship(nr,'rId2','slide','../'+path[4:])
                files[relationships(part)] = serialize(nr)
            files[path] = serialize(page.root)
            files[relationships(path)] = serialize(links)
        defaults = {n.get('Extension','').lower() for n in manifest}
        for ext,mime in [('jpg','image/jpeg'),('png','image/png'),
                         ('xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')]:
            if ext not in defaults and any(k.endswith('.'+ext) for k in [*files,*self.media.values()]):
                add(manifest,'ct:Default',Extension=ext,ContentType=mime)
        for path,mime in self.overrides.items():
            add(manifest,'ct:Override',PartName='/'+path.lstrip('/'),ContentType=mime)
        files[main] = serialize(pres)
        files[relationships(main)] = serialize(rels)
        files['[Content_Types].xml'] = serialize(manifest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        linked_media = set()
        for key, data in files.items():
            if key.endswith('.rels'):
                for rel in ET.fromstring(data):
                    if rel.get('Type').endswith('/image'):
                        linked_media.add(posixpath.basename(rel.get('Target')))
        for key in list(files):
            if key.startswith('ppt/media/') and posixpath.basename(key) not in linked_media:
                del files[key]
        # Export to a private temporary file, then claim the requested name without overwriting.
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix='.partial') as fh:
            temp = Path(fh.name)
        try:
            with ZipFile(temp, 'w', ZIP_DEFLATED, compresslevel=5) as out:
                for path, data in files.items():
                    out.writestr(path, data)
                for path, name in self.media.items():
                    out.write(path, name)
            if os.name == 'nt':
                temp.rename(dest)
            else:
                os.link(temp, dest)
        finally:
            temp.unlink(missing_ok=True)



if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('theme', choices=['blue','red'])
    cli.add_argument('output', type=Path)
    cli.add_argument('--title', required=True)
    cli.add_argument('--byline', default='')
    cli.add_argument('--claim', action='append', required=True, help='One body title per argument.')
    config = cli.parse_args()
    deck = Deck(config.theme)
    deck.page(config.title, 'cover', byline=config.byline)
    for claim in config.claim:
        deck.page(claim)
    deck.save(config.output)

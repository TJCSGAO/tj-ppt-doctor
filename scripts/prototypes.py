"""Fill the group's native PowerPoint shapes, preserving each prototype's own typography."""
from copy import deepcopy
import re

from lxml import etree as ET

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
EMU = 12700


def _slot(tree, key):
    """Prefer a role name; original shape IDs also work for nested text slots."""
    names = {str(key), 'tpl.' + str(key), 'slot.' + str(key)}
    for obj in tree.iter(P+'cNvPr'):
        if obj.get('name') in names or obj.get('id') == str(key):
            return obj.getparent().getparent()
    raise KeyError('Unknown prototype slot: ' + str(key))


def _paragraph_text(p, value):
    # Keep the original run for the numbered chapter prefix when present.
    # Other original runs remain style carriers without stale sample content.
    texts = list(p.iter(A+'t'))
    if not texts:
        run = ET.Element(A+'r')
        end = p.find(A+'endParaRPr')
        if end is not None:
            rp = deepcopy(end)
            rp.tag = A+'rPr'
            run.append(rp)
            p.insert(p.index(end), run)
        else:
            p.append(run)
        texts = [ET.SubElement(run, A+'t')]
    values = [value]
    if len(texts) > 1 and re.fullmatch(r'\d+[.、]?\s*', texts[0].text or ''):
        match = re.match(r'^(\d+(?:\.\d+)*[.、]?\s*)(.*)$', value)
        values = list(match.groups()) if match else ['', value]
    for j, t in enumerate(texts):
        t.text = values[j] if j < len(values) else ''


def _paragraphs(sh, value, keep_tail=False):
    body = sh.find(P+'txBody')
    if body is None:
        raise ValueError('Text can only be placed in a native shape with a text body.')
    paragraphs = list(body.findall(A+'p'))
    lines = value.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if keep_tail and not ''.join(paragraphs[-1].itertext()).strip() and len(lines) < len(paragraphs):
        lines.extend(['']*(len(paragraphs)-len(lines)))
    while len(paragraphs) < len(lines):
        extra = deepcopy(paragraphs[-1])
        body.append(extra)
        paragraphs.append(extra)
    for p, line in zip(paragraphs, lines):
        if ''.join(p.itertext()) != line:
            _paragraph_text(p, line)
    for p in paragraphs[len(lines):]:
        body.remove(p)


def fill_slot(slide, key, text):
    """Fill a named textbox or numeric source shape ID. Newlines use native paragraph styles."""
    sh = _slot(slide.tree, key)
    red_cover = slide.role == 'cover' and slide.deck.theme == 'red'
    _paragraphs(sh, text, red_cover and sh[0][0].get('name') == 'tpl.byline')
    return sh


def _geometry(sh):
    container = 'grpSpPr' if sh.tag == P+'grpSp' else 'spPr'
    tf = sh.find(P+container+'/'+A+'xfrm')
    return tf.find(A+'off'), tf.find(A+'ext')


def _allow_width(sh, width):
    _, ext = _geometry(sh)
    ext.set('cx',str(max(int(ext.get('cx')), round(width*EMU))))


def _prototype(slide, role, key):
    root = slide.deck.prototypes[role][0]
    return _slot(root.find(P+'cSld/'+P+'spTree'), key)


def _blue_agenda(group, items, active):
    labels = group.find(P+'sp')
    _paragraphs(labels, '\n'.join(items))
    if active is not None:
        for i, p in enumerate(labels.find(P+'txBody').findall(A+'p'), 1):
            if i != active:
                for shade in p.iter(A+'srgbClr'):
                    if shade.get('val') == '073E68':
                        shade.set('val', '667481')
    # Native circles have slightly different radii and individual line placement.
    # Retain rows in place, reducing the parent and child extents by the same ratio.
    def y(obj):
        return int(_geometry(obj)[0].get('y'))
    rules = sorted(group.findall(P+'cxnSp'), key=y)
    circles = sorted((s for s in group.findall(P+'sp') if s is not labels), key=y)
    n = len(items)
    if len(rules) != 6 or len(circles) != 6:
        raise ValueError('The blue agenda no longer has its original circle and line pairs.')
    lost = y(rules[-1]) - y(rules[n-1])
    for node in circles[n:]+rules[n:]:
        group.remove(node)
    if lost:
        off, ext = _geometry(group)
        child = group.find(P+'grpSpPr/'+A+'xfrm/'+A+'chExt')
        child_h, parent_h = int(child.get('cy')), int(ext.get('cy'))
        delta = round(lost*parent_h/child_h)
        off.set('y', str(int(off.get('y')) + round(delta/2)))
        ext.set('cy', str(parent_h-delta))
        child.set('cy', str(child_h-lost))
        label_ext = _geometry(labels)[1]
        label_ext.set('cy',str(int(label_ext.get('cy'))-lost))


def _red_agenda(slide, box, items, active):
    # S2 is all black. S3 supplies the dimmed row including the native bullet and spacer.
    pri = _prototype(slide,'outline','agenda').find(P+'txBody').findall(A+'p')
    dim = _prototype(slide,'section','agenda').find(P+'txBody').findall(A+'p')
    body = box.find(P+'txBody')
    for p in list(body.findall(A+'p')):
        body.remove(p)
    for i, label in enumerate(items):
        if active is None or active == i+1:
            template = pri[i*2:i*2+2]
        else:
            j = 2*i if i else 2
            template = dim[j:j+2]
        line, spacer = map(deepcopy, template)
        _paragraph_text(line, label)
        body.extend([line, spacer])
    off, ext = _geometry(box)
    if len(items) == 4:
        gap = round(int(ext.get('cy'))/5)
        off.set('y',str(int(off.get('y')) + round(gap/2)))
        ext.set('cy',str(int(ext.get('cy'))-gap))
    # Widen rightward without changing the bullet indent or the text's starting position.
    if max(map(len,items)) > 4:
        _allow_width(box, 520)


def agenda(slide, items, active=None):
    """Fill an outline or red chapter replay. Pass one-based active or None."""
    blue = slide.deck.theme == 'blue'
    limits = (3,6) if blue else (4,5)
    if not limits[0] <= len(items) <= limits[1]:
        raise ValueError('Agenda length must be in %s..%s' % limits)
    if any(not row.strip() or '\n' in row or '\r' in row for row in items):
        raise ValueError('Use one short, nonempty chapter name per item.')
    if active is not None and not 1 <= active <= len(items):
        raise ValueError('Active chapter is one-based and must be in the agenda.')
    old = _slot(slide.tree,'agenda')
    box = deepcopy(_prototype(slide,slide.role,'agenda'))
    if blue:
        if active and ''.join(_slot(slide.tree,'title').itertext()) == items[active-1]:
            fill_slot(slide,'title','汇报大纲')
        _blue_agenda(box, items, active)
    else:
        _red_agenda(slide,box,items,active)
    slide.tree.replace(old,box)
    return slide


def prepare(slide, title, byline='', number=1, keep_body=False):
    """Fill a freshly cloned page. Keep all original title bands, logos and section art."""
    role = slide.role
    blue = slide.deck.theme == 'blue'
    if role in ('body','gallery'):
        if not keep_body:
            for shape in list(slide.tree)[2:]:
                if shape[0][0].get('name','').startswith('slot.'):
                    slide.tree.remove(shape)
            # The source gallery has one click effect, targeting its lower summary.
            # Never remove the independent mc:AlternateContent transition.
            if role == 'gallery':
                timing = slide.root.find(P+'timing')
                if timing is not None:
                    targets = {item.get('spid') for item in timing.iter() if item.get('spid')}
                    surviving = {obj.get('id') for obj in slide.tree.iter(P+'cNvPr')}
                    if targets - surviving:
                        slide.root.remove(timing)
        if title:
            sh = fill_slot(slide,'title',title)
            _allow_width(sh,823 if blue else 555)
            if blue:
                for pr in sh.findall('p:txBody/a:p/a:r/a:rPr',{'p':P[1:-1],'a':A[1:-1]}):
                    pr.set('sz','2860')
                    for node in list(pr):
                        if node.tag in {A+x for x in ('noFill','gradFill','solidFill','pattFill')}:
                            pr.remove(node)
                    shade=ET.Element(A+'solidFill')
                    ET.SubElement(shade,A+'srgbClr',val=slide.colors['title'])
                    pr.insert(1 if pr.find(A+'ln') is not None else 0,shade)
    elif role == 'cover':
        if title:
            fill_slot(slide,'title',title)
        if byline:
            sh = fill_slot(slide,'byline',byline)
            if blue and max(map(len,byline.splitlines())) > 10:
                _allow_width(sh,530)
    elif role in ('section','section_long') and blue:
        if title:
            fill_slot(slide,'title',title)
        if number is not None:
            fill_slot(slide,'number',str(number))
    elif role in ('section','section2','section3') and not blue:
        current = {'section':1,'section2':2,'section3':3}[role]
        if role == 'section' and number is not None:
            current = int(number)
        labels = ['工程概况','研究目标','研究内容','技术路线','研究基础']
        if not 1 <= current <= len(labels):
            raise ValueError('Choose a valid red chapter between 1 and 5.')
        if title and title != '目录':
            labels[current-1] = title
        agenda(slide,labels,current)
    elif role in ('closing','outline'):
        if title:
            fill_slot(slide,'title',title)
    else:
        raise ValueError('Unsupported template role: '+role)
    return slide

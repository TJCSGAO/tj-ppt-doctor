"""Report native layouts, inherited placeholder geometry and slide-level artwork.
Run with a .pptx path or the shorthand blue / red. Requires lxml.
"""
import argparse
import json
import posixpath
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET

ASSETS = Path(__file__).resolve().parents[1] / 'assets' / 'templates'
NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'pr': 'http://schemas.openxmlformats.org/package/2006/relationships',
    'ct': 'http://schemas.openxmlformats.org/package/2006/content-types',
}
# Visible canvas below the inherited rule. The title may extend to the logo clearance.
BODY = {'blue': (0, 67, 960, 473), 'red': (0, 77, 960, 463)}
TITLE = {'blue': (0, 0, 844, 67), 'red': (0, 0, 615, 76)}


def q(name):
    prefix, local = name.split(':')
    return '{' + NS[prefix] + '}' + local


def resolve(value):
    if value in ('blue', 'red'):
        return ASSETS / f'group_{value}.pptx'
    return Path(value).resolve(strict=True)


def relationships(part):
    folder, base = posixpath.split(part)
    return posixpath.join(folder, '_rels', base + '.rels')


def links(z, part):
    rels = relationships(part)
    if rels not in z.NameToInfo:
        return {}
    return {r.get('Id'): posixpath.normpath(posixpath.join(posixpath.dirname(part), r.get('Target'))).lstrip('/')
            for r in ET.fromstring(z.read(rels)) if r.get('TargetMode') != 'External'}


def entries(z, part, element):
    targets = links(z, part)
    root = ET.fromstring(z.read(part))
    return [targets[obj.get(q('r:id'))] for obj in root.iter(q('p:' + element)) if obj.get(q('r:id'))]


def geometry(shape):
    transform = shape.find('p:spPr/a:xfrm', NS)
    if transform is None:
        transform = shape.find('p:grpSpPr/a:xfrm', NS)
    if transform is None:
        transform = shape.find('p:xfrm', NS)
    if transform is None:
        return None
    return [round(int(node.get(attr)) / 12700, 2)
            for node, fields in [(transform.find(q('a:off')), ('x', 'y')),
                                 (transform.find(q('a:ext')), ('cx', 'cy'))] for attr in fields]


def details(sh):
    data = {'id': sh[0][0].get('id')}
    para = sh.findall('p:txBody/a:p', NS)
    if para:
        data['paragraphs'] = [dict(style=(dict(p[0].attrib) if len(p) and p[0].tag==q('a:pPr') else {}),
                                   markers=p.xpath('a:pPr/a:buChar/@char',namespaces=NS),
                                   sizes=p.xpath('a:r/a:rPr/@sz', namespaces=NS),
                                   anchors=p.xpath('a:pPr/a:lnSpc/*/@val', namespaces=NS)) for p in para]
    for tag,attr in [('a:srcRect','crop'),('a:stCxn','begin'),('a:endCxn','end')]:
        child=sh.find('.//'+tag,NS)
        if child is not None and sh.tag!=q('p:grpSp'):
            data[attr]=dict(child.attrib)
    if sh.tag==q('p:grpSp'):
        data['transform']={ET.QName(v).localname:dict(v.attrib) for v in sh.findall('p:grpSpPr/a:xfrm/*',NS)}
        data['children']=[dict(name=obj[0][0].get('name'),local_pt=geometry(obj),**details(obj))
                          for obj in list(sh)[2:] if obj.find('./*/p:cNvPr', NS) is not None]
    return data


def describe(z, path, inherited=()):
    root = ET.fromstring(z.read(path))
    layer = root.find(q('p:cSld'))
    objects = []
    for sh in list(layer.find(q('p:spTree')))[2:]:
        meta = sh.find('./*/p:cNvPr', NS)
        if meta is None:
            continue
        ph = sh.find('./*/p:nvPr/p:ph', NS)
        role = ph.get('type', 'obj') if ph is not None else None
        rect = geometry(sh)
        item = dict(name=meta.get('name'), kind=ET.QName(sh).localname, pt=rect)
        if role:
            item.update(placeholder=role, index=int(ph.get('idx', '0')))
            if not rect:
                lookup = {'ctrTitle': 'title', 'obj': 'body', 'subTitle': 'body'}.get(role, role)
                item['master_fallback_pt'] = next((v['pt'] for v in inherited
                                                  if v.get('placeholder') == lookup), None)
        colors = sh.xpath('./p:spPr/a:solidFill/*/@val | ./p:spPr/a:ln/a:solidFill/*/@val', namespaces=NS)
        if colors:
            item['paint'] = colors
        faces = sorted(set(sh.xpath('.//@typeface', namespaces=NS)))
        if faces:
            item['fonts'] = faces
        item.update(details(sh))
        objects.append(item)
    return dict(part=path, name=layer.get('name', ''), objects=objects,
                transitions=[ET.QName(ch).localname for t in root.iter(q('p:transition')) for ch in t],
                animation_targets=root.xpath('.//p:timing//p:spTgt/@spid',namespaces=NS))


def inspect(value):
    with ZipFile(resolve(value)) as z:
        main = 'ppt/presentation.xml'
        size = ET.fromstring(z.read(main)).find(q('p:sldSz'))
        out = {'size_pt': [int(size.get(k))/12700 for k in ('cx', 'cy')], 'masters': [], 'slides': []}
        for part in entries(z, main, 'sldMasterId'):
            master = describe(z, part)
            theme = next(t for t in links(z, part).values() if '/theme/' in t)
            base = ET.fromstring(z.read(theme)).find(q('a:themeElements'))
            master['theme'] = {ET.QName(v).localname: v[0].get('lastClr', v[0].get('val'))
                               for v in base.find(q('a:clrScheme')) if len(v)}
            master['fonts'] = {ET.QName(v).localname: {
                'latin': v.find(q('a:latin')).get('typeface'),
                'Hans': next((n.get('typeface') for n in v if n.get('script') == 'Hans'), None)
            } for v in base.find(q('a:fontScheme')) if v.find(q('a:latin')) is not None}
            master['layouts'] = [dict(index=i, **describe(z, layout, master['objects']))
                                 for i, layout in enumerate(entries(z, part, 'sldLayoutId'), 1)]
            out['masters'].append(master)
        for i, slide in enumerate(entries(z, main, 'sldId'), 1):
            layout = next(v for v in links(z, slide).values() if '/slideLayouts/' in v)
            lay = next(l for m in out['masters'] for l in m['layouts'] if l['part']==layout)
            slide_obj = describe(z, slide)
            for obj in slide_obj['objects']:
                if 'index' in obj and not obj['pt']:
                    source = next((v for v in lay['objects'] if v.get('index')==obj['index']),{})
                    obj['layout_pt'] = source.get('pt') or source.get('master_fallback_pt')
            out['slides'].append(dict(index=i, layout=layout, **slide_obj))
    if value in BODY:
        out['safe_body_pt'], out['safe_title_pt'] = BODY[value], TITLE[value]
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = json.dumps(inspect(args.source), ensure_ascii=False, indent=2)
    if args.out:
        with args.out.open('x', encoding='utf-8') as dest:
            dest.write(result)
    else:
        import sys
        sys.stdout.reconfigure(encoding='utf-8')
        print(result)

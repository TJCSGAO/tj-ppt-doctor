"""Native editable PowerPoint scatter plots. Values are kept in acquisition order.

xy(slide, (left, top, width, height), [dict(name='记录', x=xs, y=ys,
   color='255A9C', width=1.8, dash=False)], (-4,4,2), (-80,80,40),
   '滑移 s / mm', '剪力 Q / kN')

Coordinates and sizes use points. Set width=0 and marker='circle' for points
only. For a shared legend across multiple panels use the same series styles.
"""
from io import BytesIO
from math import isfinite
import re

from lxml import etree as ET
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

_NS = {
    'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'pr': 'http://schemas.openxmlformats.org/package/2006/relationships',
}
_CT = 'application/vnd.openxmlformats-officedocument.drawingml.chart+xml'


def _q(tag):
    prefix, local = tag.split(':')
    return '{' + _NS[prefix] + '}' + local


def _sub(parent, tag, **attrs):
    return ET.SubElement(parent, _q(tag), {k: str(v) for k, v in attrs.items()})


def _value(parent, tag, value):
    return _sub(parent, 'c:' + tag, val=value)


def _xml(tree):
    return ET.tostring(tree, encoding='UTF-8', xml_declaration=True, standalone=True)


def _color(parent, ink):
    _sub(_sub(parent, 'a:solidFill'), 'a:srgbClr', val=ink)


def _line(parent, color=None, width=1, dash=False):
    stroke = _sub(parent, 'a:ln', w=round(width * 12700), cap='rnd')
    if color and width:
        _color(stroke, color)
        _sub(stroke, 'a:prstDash', val='dash' if dash else 'solid')
        _sub(stroke, 'a:round')
    else:
        _sub(stroke, 'a:noFill')


def _text(parent, size, label=None, vertical=False):
    body = _sub(parent, 'c:txPr') if label is None else _sub(_sub(parent, 'c:tx'), 'c:rich')
    _sub(body, 'a:bodyPr', rot=-5400000 if vertical else 0, vert='horz',
         lIns=0, tIns=0, rIns=0, bIns=0)
    _sub(body, 'a:lstStyle')
    p = _sub(body, 'a:p')
    run = _sub(_sub(p, 'a:pPr', algn='ctr'), 'a:defRPr', sz=round(size * 100), b=0)
    _color(run, '1F3243')
    _sub(run, 'a:latin', typeface='Times New Roman')
    _sub(run, 'a:ea', typeface='微软雅黑')
    if label is not None:
        for part in re.findall(r'[A-Za-z](?=\s*/)|[^A-Za-z]+|[A-Za-z]+', label):
            r = _sub(p, 'a:r')
            _sub(r, 'a:rPr', lang='zh-CN', i=int(part in ('s','Q','K','E','F','P','u','t')))
            _sub(r, 'a:t').text = part
    _sub(p, 'a:endParaRPr', lang='zh-CN')


def _axis(plot, label, limits, i, size, grid):
    start, stop, step = map(float, limits)
    if not all(map(isfinite, [start, stop, step])) or start >= stop or step <= 0:
        raise ValueError('Limits must be finite, increasing, with a positive step')
    axis = _sub(plot, 'c:valAx')
    _value(axis, 'axId', 101 + i)
    scaling = _sub(axis, 'c:scaling')
    _value(scaling, 'orientation', 'minMax')
    _value(scaling, 'max', stop)
    _value(scaling, 'min', start)
    _value(axis, 'delete', 0)
    _value(axis, 'axPos', 'l' if i else 'b')
    if grid:
        _line(_sub(_sub(axis, 'c:majorGridlines'), 'c:spPr'), 'DFE6EC', 0.65)
    if label:
        title = _sub(axis, 'c:title')
        _text(title, size, str(label), bool(i))
        _sub(title, 'c:layout')
        _value(title, 'overlay', 0)
    _sub(axis, 'c:numFmt', formatCode='General', sourceLinked=0)
    _value(axis, 'majorTickMark', 'out')
    _value(axis, 'minorTickMark', 'none')
    _value(axis, 'tickLblPos', 'low')
    _line(_sub(axis, 'c:spPr'), '45586B', 0.92)
    _text(axis, max(8.0, size - 1))
    _value(axis, 'crossAx', 102 - i)
    _value(axis, 'crosses', 'min')
    _value(axis, 'crossBetween', 'midCat')
    _value(axis, 'majorUnit', step)


def _series(scatter, sheet, i, spec, xlabel):
    x, y = [list(map(float, spec[k])) for k in ('x', 'y')]
    if not x or len(x) != len(y) or not all(map(isfinite, x)) or not all(map(isfinite, y)):
        raise ValueError('Each XY series needs equally many finite x and y values')
    name = str(spec.get('name', f'Series {i+1}'))
    color = str(spec.get('color', '255A9C')).lstrip('#').upper()
    width, marker = float(spec.get('width', 2)), spec.get('marker') or 'none'
    if not re.fullmatch('[0-9A-F]{6}', color) or not 0 <= width <= 1584:
        raise ValueError('Expected a six-digit sRGB color and a nonnegative line width')
    if marker not in ('none','circle','diamond','square','triangle','star','x','plus','dash','dot'):
        raise ValueError(f'Unknown marker {marker}')
    if not width and marker == 'none':
        raise ValueError('A series needs a visible line or markers')
    ser = _sub(scatter, 'c:ser')
    _value(ser, 'idx', i)
    _value(ser, 'order', i)
    head = _sub(_sub(ser, 'c:tx'), 'c:strRef')
    _sub(head, 'c:f').text = f'Data!${get_column_letter(2*i+2)}$1'
    cache = _sub(head, 'c:strCache')
    _value(cache, 'ptCount', 1)
    _sub(_sub(cache, 'c:pt', idx=0), 'c:v').text = name
    _line(_sub(ser, 'c:spPr'), color, width, spec.get('dash', False))
    mark = _sub(ser, 'c:marker')
    _value(mark, 'symbol', marker)
    if marker != 'none':
        point_size = int(spec.get('marker_size', 4))
        if not 2 <= point_size <= 72:
            raise ValueError('marker_size must be between 2 and 72')
        _value(mark, 'size', point_size)
        sp = _sub(mark, 'c:spPr')
        _color(sp, 'FFFFFF' if spec.get('hollow', False) else color)
        _line(sp, color, 1)
    for k, label, vals, col in [('xVal', xlabel or 'X', x, i*2+1), ('yVal', name, y, i*2+2)]:
        cell = sheet.cell(1, col, str(label))
        cell.data_type = 's'
        letter = get_column_letter(col)
        sheet.column_dimensions[letter].width = max(14, 2 * len(str(label)) + 2)
        ref = _sub(_sub(ser, 'c:' + k), 'c:numRef')
        _sub(ref, 'c:f').text = f'Data!${letter}$2:${letter}${len(vals)+1}'
        cache = _sub(ref, 'c:numCache')
        _sub(cache, 'c:formatCode').text = 'General'
        _value(cache, 'ptCount', len(vals))
        for j, value in enumerate(vals):
            sheet.cell(j+2, col, value)
            _sub(_sub(cache, 'c:pt', idx=j), 'c:v').text = format(value, '.15g')
    _value(ser, 'smooth', 0)


def xy(s, rect, series, xlim, ylim, xlabel, ylabel, *, size=13, name='XY', grid=True):
    """Return the native graphicFrame. Both limits are (min, max, major step)."""
    x, y, w, h = (round(v * 12700) for v in rect)
    if w <= 0 or h <= 0 or not series:
        raise ValueError('Nonempty XY series and positive chart dimensions required')
    book = Workbook()
    sheet = book.active
    sheet.title = 'Data'
    sheet.freeze_panes = 'A2'
    space = ET.Element(_q('c:chartSpace'), nsmap={k: _NS[k] for k in ('c','a','r')})
    _value(space, 'lang', 'zh-CN')
    chart = _sub(space, 'c:chart')
    _value(chart, 'autoTitleDeleted', 1)
    plot = _sub(chart, 'c:plotArea')
    _sub(plot, 'c:layout')
    scatter = _sub(plot, 'c:scatterChart')
    _value(scatter, 'scatterStyle', 'lineMarker')
    _value(scatter, 'varyColors', 0)
    for i, spec in enumerate(series):
        _series(scatter, sheet, i, spec, xlabel)
    for i in (101,102):
        _value(scatter, 'axId', i)
    _axis(plot, xlabel, xlim, 0, size, grid)
    _axis(plot, ylabel, ylim, 1, size, grid)
    _value(chart, 'plotVisOnly', 1)
    _value(chart, 'dispBlanksAs', 'gap')
    sp = _sub(space, 'c:spPr')
    _sub(sp, 'a:noFill')
    _line(sp)
    external = _sub(space, 'c:externalData')
    external.set(_q('r:id'), 'rId1')
    _value(external, 'autoUpdate', 0)
    buf = BytesIO()
    book.save(buf)
    book.close()
    deck = s.deck
    idx = 1
    while (f'ppt/charts/chart{idx}.xml' in deck.extra or f'ppt/charts/chart{idx}.xml' in deck.static
           or f'ppt/embeddings/data{idx}.xlsx' in deck.static):
        idx += 1
    part = f'ppt/charts/chart{idx}.xml'
    rels = ET.Element(_q('pr:Relationships'), nsmap={None:_NS['pr']})
    _sub(rels, 'pr:Relationship', Id='rId1', Type=_NS['r'] + '/package',
         Target=f'../embeddings/data{idx}.xlsx')
    deck.extra[part] = _xml(space)
    deck.extra[f'ppt/charts/_rels/chart{idx}.xml.rels'] = _xml(rels)
    deck.extra[f'ppt/embeddings/data{idx}.xlsx'] = buf.getvalue()
    deck.overrides[part] = _CT
    rid = f'rXY{idx}'
    _sub(s.rels, 'pr:Relationship', Id=rid, Type=_NS['r'] + '/chart',
         Target=f'../charts/chart{idx}.xml')
    frame = s._new('GraphicFrame', 'chart.' + name)
    transform = _sub(frame, 'p:xfrm')
    _sub(transform, 'a:off', x=x, y=y)
    _sub(transform, 'a:ext', cx=w, cy=h)
    gd = _sub(_sub(frame, 'a:graphic'), 'a:graphicData', uri=_NS['c'])
    _sub(gd, 'c:chart').set(_q('r:id'), rid)
    return frame

"""Editable PowerPoint Office Math. Coordinates are in points, including the number.

Construct formulas with var(), upright(), frac(), scripts(), integral(), matrix()
and delimit(). Consecutive terms are supplied as lists. Literal strings stand
for upright operators, digits, descriptive indices or units. No image fallback.
"""
from copy import deepcopy
from lxml import etree as ET

NS = {
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a14': 'http://schemas.microsoft.com/office/drawing/2010/main',
    'm': 'http://schemas.openxmlformats.org/officeDocument/2006/math',
    'mc': 'http://schemas.openxmlformats.org/markup-compatibility/2006',
}
M = '{' + NS['m'] + '}'
A = '{' + NS['a'] + '}'
P = '{' + NS['p'] + '}'
MC = '{' + NS['mc'] + '}'
A14 = '{' + NS['a14'] + '}'


def _property(parent, name, value):
    ET.SubElement(parent, M + name, {M + 'val': str(value)})


def _run(text, style):
    node = ET.Element(M + 'r')
    _property(ET.SubElement(node, M + 'rPr'), 'sty', style)
    value = ET.SubElement(node, M + 't')
    value.text = str(text)
    if value.text != value.text.strip():
        value.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    return node


def var(symbol, *, bold=False):
    """Mathematical variable. Use bold=True for vector or matrix symbols."""
    return _run(symbol, 'bi' if bold else 'i')


def upright(text):
    """Roman numerals, units, operators, differential d or descriptive indices."""
    return _run(text, 'p')


def _append(parent, expression):
    if isinstance(expression, (tuple, list)):
        for item in expression:
            _append(parent, item)
    elif isinstance(expression, ET._Element):
        parent.append(deepcopy(expression))
    elif isinstance(expression, (str, int, float)):
        parent.append(upright(expression))
    else:
        raise TypeError('Use math nodes, variables, upright text, numbers or lists of terms.')


def _arg(parent, name, value):
    child = ET.SubElement(parent, M + name)
    if value is not None:
        _append(child, value)


def _control(properties):
    ET.SubElement(properties, M + 'ctrlPr')


def frac(numerator, denominator):
    node = ET.Element(M + 'f')
    props = ET.SubElement(node, M + 'fPr')
    _property(props, 'type', 'bar')
    _control(props)
    _arg(node, 'num', numerator)
    _arg(node, 'den', denominator)
    return node


def scripts(base, sub=None, sup=None):
    """Attach a subscript, a superscript or both to a single expression."""
    if sub is None and sup is None:
        raise ValueError('Provide at least one index.')
    kind = 'sSubSup' if sub is not None and sup is not None else ('sSub' if sup is None else 'sSup')
    node = ET.Element(M + kind)
    _control(ET.SubElement(node, M + kind + 'Pr'))
    _arg(node, 'e', base)
    if sub is not None:
        _arg(node, 'sub', sub)
    if sup is not None:
        _arg(node, 'sup', sup)
    return node


def integral(expression, lower=None, upper=None, *, symbol='∫'):
    """A native n-ary operator. Supply the differential explicitly in expression."""
    node = ET.Element(M + 'nary')
    props = ET.SubElement(node, M + 'naryPr')
    _property(props, 'chr', symbol)
    _property(props, 'limLoc', 'subSup')
    _property(props, 'grow', 1)
    _property(props, 'subHide', int(lower is None))
    _property(props, 'supHide', int(upper is None))
    _control(props)
    _arg(node, 'sub', lower)
    _arg(node, 'sup', upper)
    _arg(node, 'e', expression)
    return node


def delimit(expression, left='(', right=')'):
    node = ET.Element(M + 'd')
    props = ET.SubElement(node, M + 'dPr')
    _property(props, 'begChr', left)
    _property(props, 'endChr', right)
    _property(props, 'grow', 1)
    _control(props)
    _arg(node, 'e', expression)
    return node


def matrix(rows, left='[', right=']'):
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError('Matrix rows must have the same nonzero length.')
    node = ET.Element(M + 'm')
    props = ET.SubElement(node, M + 'mPr')
    _property(props, 'baseJc', 'center')
    columns = ET.SubElement(props, M + 'mcs')
    column = ET.SubElement(ET.SubElement(columns, M + 'mc'), M + 'mcPr')
    _property(column, 'count', len(rows[0]))
    _property(column, 'mcJc', 'center')
    _control(props)
    for row in rows:
        line = ET.SubElement(node, M + 'mr')
        for term in row:
            _arg(line, 'e', term)
    return delimit(node, left, right)


def _font(size, tag='rPr'):
    props = ET.Element(A + tag, lang='en-US', sz=str(round(size * 100)), b='0')
    ET.SubElement(ET.SubElement(props, A + 'solidFill'), A + 'srgbClr', val='171D23')
    for script in ['latin', 'ea', 'cs']:
        ET.SubElement(props, A + script, typeface='Cambria Math')
    return props


def _math_body(expr, size, align):
    body = ET.Element(P + 'txBody')
    bp = ET.SubElement(body, A + 'bodyPr', wrap='none', anchor='ctr',
                       lIns='0', tIns='0', rIns='0', bIns='0')
    ET.SubElement(bp, A + 'noAutofit')
    ET.SubElement(body, A + 'lstStyle')
    paragraph = ET.SubElement(body, A + 'p')
    pp = ET.SubElement(paragraph, A + 'pPr', algn=align)
    ET.SubElement(pp, A + 'buNone')
    pp.append(_font(size, 'defRPr'))
    wrapper = ET.SubElement(paragraph, A14 + 'm')
    math_para = ET.SubElement(wrapper, M + 'oMathPara')
    control = ET.SubElement(math_para, M + 'oMathParaPr')
    _property(control, 'jc', {'ctr': 'center', 'l': 'left', 'r': 'right'}[align])
    formula = ET.SubElement(math_para, M + 'oMath')
    _append(formula, expr)
    for node in formula.iter(M + 'ctrlPr'):
        # PowerPoint stretches the enclosing bars to the full contour-and-index height.
        # Reduce only the enclosed n-ary glyph; retain native delimiters and full-size operands.
        props = node.getparent()
        symbol = props.find(M + 'chr')
        contour = (props.tag == M + 'naryPr' and symbol is not None
                   and symbol.get(M + 'val') == '∮'
                   and any(d.find(M + 'dPr/' + M + 'begChr') is not None
                           and d.find(M + 'dPr/' + M + 'begChr').get(M + 'val') == '|'
                           for d in node.iterancestors(M + 'd')))
        node.append(_font(size * 13/16 if contour else size))
    for run in formula.iter(M + 'r'):
        run.insert(1, _font(size))
    paragraph.append(_font(size, 'endParaRPr'))
    return body


def equation_row(slide, expr, rect, number, size=16, align='ctr', *, body_size=None, number_size=13.5):
    """Return (native math shape, right-hand number shape or None). No source mutation."""
    x, y, width, height = rect
    if align not in ('ctr', 'l', 'r') or not 0 < size <= height:
        raise ValueError('Check equation alignment, font size and row height.')
    label = '' if number is None else '(' + str(number).strip('()') + ')'
    if not 15 <= size <= 17:
        raise ValueError('Defense equation base size must be 15–17 pt, anchored to nearby text.')
    if body_size is not None and size != body_size and not .5 <= size - body_size <= 1.5:
        raise ValueError('Match adjacent body size or add only 0.5–1.5 pt.')
    if label and not 13 <= number_size <= 14:
        raise ValueError('Use a restrained 13–14 pt equation number.')
    label_size = number_size
    number_width = max(34, len(label) * label_size * .56 + 5) if label else 0
    available = width - number_width - (8 if label else 0)
    if available < size:
        raise ValueError('Leave room for the equation and its number.')
    slide.check(rect)
    body = _math_body(expr, size, align)
    shape = slide._shape('math.equation' + label, (x, y, available, height), '', size)
    shape.append(body)
    alt = ET.Element(MC + 'AlternateContent', nsmap={k: NS[k] for k in ('mc', 'a14', 'm')})
    choice = ET.SubElement(alt, MC + 'Choice', Requires='a14')
    slide.tree.replace(shape, alt)
    choice.append(shape)
    tag = None
    if label:
        box = (x + width - number_width, y, number_width, height)
        tag = slide._shape('math.number' + label, box, label, label_size,
                           ink='171D23', bold=False, align='r', spacing=100)
        # Leave space for the end-of-paragraph mark in PowerPoint's text bounds.
        tag.find(P + 'txBody/' + A + 'bodyPr').set('rIns', '63500')
    return shape, tag


def examples():
    """Secant stiffness, hysteretic energy and two-node interface tangent relation."""
    j = var('j')

    def difference(symbol):
        return [scripts(var(symbol), j, '+'), '−', scripts(var(symbol), j, '−')]

    stiffness = [scripts(var('K'), ['sec,', j]), '=', frac(difference('Q'), difference('s'))]
    cycle = integral([var('Q'), ' d', var('s')], lower=scripts(var('Γ'), j), symbol='∮')
    energy = [scripts(var('E'), j), '=', delimit(cycle, '|', '|')]
    tangent = [
        'Δ', scripts(var('f', bold=True), var('e')), '=',
        scripts(var('k'), ['t,', var('e')]),
        matrix([[1, '−1'], ['−1', 1]]),
        matrix([[['Δ', scripts(var('u'), 's')]], [['Δ', scripts(var('u'), 'c')]]]),
    ]
    return stiffness, energy, tangent

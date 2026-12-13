"""Path-only equation fallback. Uses the Matplotlib 3.10 mathtext box API.

Work at a fixed em to avoid pixel rounding at slide sizes. All public
measurements, including the optical axis, are points at the requested size.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from threading import RLock

from matplotlib import _mathtext as mt
from matplotlib.font_manager import FontProperties
from matplotlib.ft2font import LoadFlags
from matplotlib.path import Path
from matplotlib.transforms import Affine2D, Bbox


_EM = 100.0
_PAD = 0.6
_LOCK = RLock()
_ENV = re.compile(r'\\(begin|end)\s*\{([A-Za-z]+\*?)\}')
_DELIMS = {
    'cases': (r'\{', ''), 'bmatrix': ('[', ']'), 'pmatrix': ('(', ')'),
    'Bmatrix': (r'\{', r'\}'), 'matrix': ('', ''), 'aligned': ('', ''),
    'align': ('', ''), 'gathered': ('', ''), 'vmatrix': ('|', '|'),
    'Vmatrix': (r'\Vert', r'\Vert'),
}


def _clean(source):
    s = source.strip()
    for start, end in (('$$', '$$'), ('$', '$'), (r'\[', r'\]'), (r'\(', r'\)')):
        if s.startswith(start) and s.endswith(end):
            s = s[len(start):-len(end)].strip()
            break
    s = s.replace('，', r',\;').replace('−', '-').replace('：', ':')
    s = re.sub(r'\\(ge|le|ne)(?![A-Za-z])', r'\\\1q', s)
    s = re.sub(r'\\(mathbf|mathit|mathrm|mathcal|mathbb)\s+([A-Za-z0-9])', r'\\\1{\2}', s)
    s = re.sub(r'\\(?:displaystyle|limits)\b', '', s)
    s = re.sub(r'\\([dt]?frac)\s*([0-9A-Za-z])\s*([0-9A-Za-z])', r'\\\1{\2}{\3}', s)
    return s


def _fractions(s):
    """Use display fractions except inside scripts and other fractions."""
    stack, pending, out = [], 0, []
    for token in re.findall(r'\\[A-Za-z]+|\\.|.', s, flags=re.S):
        if token == '{':
            stack.append(pending)
            pending = 0
        elif token == '}' and stack:
            pending = max(0, stack.pop() - 1)
        elif token in (r'\frac', r'\dfrac', r'\tfrac'):
            if token == r'\tfrac' or (token == r'\frac' and any(stack)):
                token = r'\frac'
            else:
                token = r'\dfrac'
            pending = 2
        elif token in ('_', '^'):
            pending = 1
        elif not token.isspace():
            pending = 0
        out.append(token)
    return ''.join(out)


def _rows(body, size):
    # Inner environments are already single atoms at this point.
    rows, gaps, row, start, depth = [], [], [], 0, 0
    for m in re.finditer(r'\\\\(?:\s*\[([-+\d.]+)(em|pt)\])?|\\.|[{}&]', body):
        token = m[0]
        if token == '{':
            depth += 1
        elif token == '}':
            depth -= 1
        elif not depth and (token == '&' or token.startswith(r'\\')):
            row.append(body[start:m.start()].strip())
            start = m.end()
            if token != '&':
                rows.append(row)
                row = []
                gaps.append(float(m[1] or 0) * _EM / (size if m[2] == 'pt' else 1))
    if row or body[start:].strip():
        rows.append(row + [body[start:].strip()])
    if not rows:
        raise ValueError('Empty math environment')
    return rows, gaps


def _axis(fonts):
    eq = fonts.get_metrics('it', 'it', '=', _EM, 72)
    return (eq.ymax + eq.ymin) / 2


def _center_box(vlist, axis):
    vlist.shift_amount = (vlist.height - vlist.depth) / 2 - axis
    return mt.Hlist([vlist])


def _glyph(info):
    font = info.font
    font.set_size(info.fontsize, 72)
    font.load_char(info.num, flags=LoadFlags.NO_HINTING)
    return Path(*font.get_path())


class _Fence(mt.Box):
    """Fit an actual large delimiter outline without scaling its weight by row count."""
    def __init__(self, char, height, depth, fonts):
        state = mt.ParserState(fonts, 'it', 'it', _EM, 72)
        ref = min(220., height + depth)
        if char in ('|', r'\Vert'):
            self.path = Path.unit_rectangle()
            self.double = char != '|'
            width = 18 if self.double else 4
        else:
            self.double = False
            glyph = mt.AutoHeightChar(char, ref / 2 + 25, ref / 2 - 25, state)
            self.path = _glyph(mt.ship(glyph).glyphs[0][2])
            bb = self.path.get_extents()
            width = min(bb.width * ref / bb.height, 47 if char in ('(', ')') else 40)
        super().__init__(width, height, depth)

    def render(self, output, x, bottom, width, height):
        bb = self.path.get_extents()
        paths = output.__dict__.setdefault('fences', [])
        for dx in ([0, width * .77] if self.double else [0]):
            w = width * .23 if self.double else width
            matrix = (Affine2D().translate(-bb.x0, -bb.y0)
                      .scale(w / bb.width, -(self.height + self.depth) / bb.height)
                      .translate(x + dx, bottom))
            paths.append(self.path.transformed(matrix))


def _grid(kind, body, parse, fonts, size):
    rows, gaps = _rows(body, size)
    cells = [[parse(c) if c else mt.Hbox(0) for c in line] for line in rows]
    widths = [max(row[i].width for row in cells if i < len(row))
              for i in range(max(map(len, cells)))]
    aligned = kind in ('aligned', 'align')
    lines = []
    for r, row in enumerate(cells):
        items = []
        for i, c in enumerate(row):
            if i:
                gap = (0 if i % 2 else 160) if aligned else (90 if kind == 'cases' else 78)
                items.append(mt.Hbox(gap))
            extra = widths[i] - c.width
            left = (0 if i % 2 else extra) if aligned else (0 if kind == 'cases' else extra / 2)
            items.extend((mt.Hbox(left), c, mt.Hbox(extra - left)))
        line = mt.Hlist(items)
        if lines:
            # Regular baseline skip, increasing only for tall adjacent cells.
            gap = max(28, 126 - lines[-1].depth - line.height)
            lines.append(mt.Kern(max(8, gap + gaps[r - 1])))
        lines.append(line)
    axis = _axis(fonts)
    grid = _center_box(mt.Vlist(lines), axis)
    h, d = grid.height + 13, grid.depth + 13
    left, right = _DELIMS[kind]
    nodes = [_Fence(left, h, d, fonts), mt.Hbox(17)] if left else []
    nodes.append(grid)
    if right:
        nodes.extend([mt.Hbox(17), _Fence(right, h, d, fonts)])
    return mt.Hlist(nodes)


class _Parser(mt.Parser):
    """Keep mathtext's font selection, accents, operators, radicals and scripts."""
    def _auto_sized_delimiter(self,front,middle,back):
        # STIX and CM may substitute a bold, scaled bar for \left|...\right|.
        # Width remains tied to the em while its height follows the content.
        if front==back=='|' and middle and not any(isinstance(o,str) for o in middle):
            inside=mt.Hlist(middle)
            bar=lambda: _Fence('|',inside.height+4,inside.depth+4,self.get_state().fontset)
            return mt.Hlist([mt.Hbox(8),bar(),mt.Hbox(13),inside,mt.Hbox(13),bar(),mt.Hbox(8)])
        return super()._auto_sized_delimiter(front,middle,back)

    def is_dropsub(self, nucleus):
        # Tall matrix fences need the same top/bottom script placement
        # as a tall integral. Leave ordinary character scripts unchanged.
        return isinstance(nucleus, _Fence) or super().is_dropsub(nucleus)

    def symbol(self, s, loc, toks):
        if toks['sym'] in self.atoms:
            return [mt.Hlist([mt.Hbox(10), self.atoms[toks['sym']],mt.Hbox(10)])]
        return super().symbol(s, loc, toks)

    def _fraction(self, toks, compact):
        num, den = toks['num'], toks['den']
        if compact:
            num.shrink()
            den.shrink()
        state = self.get_state()
        axis = _axis(state.fontset)
        w = max(num.width, den.width) + (10 if compact else 14)
        def centered(c):
            pad = (w - c.width) / 2
            return mt.Hlist([mt.Hbox(pad), c, mt.Hbox(pad)])
        # ship() draws a rule from its lower edge. Compensate by one rule
        # thickness so the bar centre is exactly at the equals sign axis.
        rule = 3.8 if compact else 4.3
        clear = 12 if compact else 18
        v = mt.Vlist([centered(num), mt.Kern(clear - rule),
                      mt.Hrule(state, rule), mt.Kern(clear + rule), centered(den)])
        v.shift_amount = den.height + clear + rule / 2 - axis
        return [mt.Hlist([mt.Hbox(7), v, mt.Hbox(7)])]

    def frac(self, toks):
        return self._fraction(toks, True)

    def dfrac(self, toks):
        return self._fraction(toks, False)

    def equation(self, s, fonts, size):
        self.atoms = {}
        def parse(text):
            return self.parse('$' + _fractions(text) + '$', fonts, _EM, 72)
        stack = []
        pieces = []
        start = 0
        for m in _ENV.finditer(s):
            pieces.append(s[start:m.start()])
            name = m[2].rstrip('*')
            if name not in _DELIMS:
                raise ValueError('Unsupported math environment ' + name)
            if m[1] == 'begin':
                stack.append((name, pieces))
                pieces = []
            else:
                if not stack or stack[-1][0] != name:
                    raise ValueError('Unmatched end of ' + name)
                atom = chr(0xE000 + len(self.atoms))
                self.atoms[atom] = _grid(name, ''.join(pieces), parse, fonts, size)
                _, pieces = stack.pop()
                pieces.append(atom)
            start = m.end()
        pieces.append(s[start:])
        if stack:
            raise ValueError('Unclosed math environment ' + stack[-1][0])
        return parse(''.join(pieces))


@lru_cache(maxsize=1)
def _parser():
    return _Parser()


def _paths(s, style, size):
    family = 'stix' if style == 'mathtype' else 'cm'
    cls = mt.StixFonts if family == 'stix' else mt.BakomaFonts
    fonts = cls(FontProperties(size=_EM, math_fontfamily=family), LoadFlags.NO_HINTING)
    p = _parser()
    try:
        box = p.equation(s, fonts, size)
        output = mt.ship(box)
    finally:
        p.atoms = {}
        p._state_stack = []
        p._in_subscript_or_superscript = False
    paths = list(getattr(output, 'fences', []))
    glyphs = {}
    for x, y, info in output.glyphs:
        # Both STIX and CM use STIX's currency glyph for missing characters.
        if info.num == 0xA4 and info.postscript_name == 'STIXGeneral-Regular' and '¤' not in s:
            raise ValueError('Missing math glyph. Keep unsupported text outside the formula.')
        key = info.postscript_name, info.num, info.fontsize
        if key not in glyphs:
            glyphs[key] = _glyph(info)
        path = glyphs[key]
        if len(path.vertices):
            paths.append(path.transformed(Affine2D().scale(1, -1).translate(x, y - info.offset)))
    for x1, y1, x2, y2 in output.rects:
        paths.append(Path.unit_rectangle().transformed(
            Affine2D().scale(x2 - x1, y2 - y1).translate(x1, y1)))
    return paths, box.height - _axis(fonts)


def _svg_path(path):
    commands = {1: 'M', 2: 'L', 3: 'Q', 4: 'C', 79: 'Z'}
    return ''.join(commands[code] + ' '.join(f'{v:.3f}'.rstrip('0').rstrip('.') for v in xy)
                   if code != Path.CLOSEPOLY else 'Z'
                   for xy, code in path.iter_segments(simplify=False, curves=True))


def layout(source: str, style: str = 'mathtype', size: float = 15.0,
           ink: str = '181C22') -> tuple[bytes, float, float, float]:
    """Return transparent SVG bytes, width, height and axis from the top in pt."""
    style, size, ink = style.lower(), float(size), ink.removeprefix('#')
    if style not in ('mathtype', 'latex') or not math.isfinite(size) or size <= 0:
        raise ValueError('Expected mathtype or latex and a positive point size')
    if not re.fullmatch('[0-9a-fA-F]{6}', ink):
        raise ValueError('Expected a six-digit RGB ink colour')
    with _LOCK:
        paths, axis = _paths(_clean(source), style, size)
    if not paths:
        raise ValueError('No visible math glyphs')
    bounds = Bbox.union([p.get_extents() for p in paths])
    scale = size / _EM
    w, h = bounds.width * scale + 2 * _PAD, bounds.height * scale + 2 * _PAD
    axis = (axis - bounds.y0) * scale + _PAD
    tx = Affine2D().translate(-bounds.x0, -bounds.y0).scale(scale).translate(_PAD, _PAD)
    body = ''.join(f'<path d="{_svg_path(p.transformed(tx))}"/>' for p in paths)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.5f}pt" height="{h:.5f}pt" '
           f'viewBox="0 0 {w:.5f} {h:.5f}"><g fill="#{ink}">{body}</g></svg>')
    return svg.encode('ascii'), float(w), float(h), float(axis)


def agg_png(source,style,size,ink,dpi=600):
    """Use exactly the same paths if neither PyMuPDF nor CairoSVG is installed."""
    from matplotlib.backends.backend_agg import RendererAgg
    from matplotlib.colors import to_rgba
    from PIL import Image
    from io import BytesIO
    with _LOCK:
        paths, _ = _paths(_clean(source), style, size)
    bounds=Bbox.union([p.get_extents() for p in paths])
    scale=size/_EM
    w,h=bounds.width*scale+2*_PAD,bounds.height*scale+2*_PAD
    width,height=round(w*dpi/72),round(h*dpi/72)
    tx=(Affine2D().translate(-bounds.x0,-bounds.y1).scale(scale,-scale)
        .translate(_PAD,_PAD).scale(width/w,height/h))
    canvas=RendererAgg(width,height,dpi)
    canvas.clear()
    gc=canvas.new_gc()
    gc.set_linewidth(0)
    for shape in paths:canvas.draw_path(gc,shape,tx,to_rgba('#'+ink))
    output=BytesIO()
    with Image.frombuffer('RGBA',(width,height),canvas.buffer_rgba(),'raw','RGBA',0,1) as im:
        im.save(output,'PNG',dpi=(dpi,dpi))
    return output.getvalue()

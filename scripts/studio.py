"""Composable DrawingML primitives. Coordinates in PowerPoint points. Names drive selection and QA."""
from copy import deepcopy
import re
from inspect_template import NS, q
from lxml import etree as ET

def palette(theme, **overrides):
    colors = dict(ink='182638', body='263746', muted='536477', rule='BECFE0',
                  blue='105585', royal='285EAF', teal='08766C', amber='A36518', rust='BD452E',
                  violet='665192', focus='C32726', paper='FFFFFF')
    colors.update(dict(title='073E82',brand='154F96',focus='C00000', folio='536880', summary='105585', wash='EDF4FC', hair='C4D6EC', tab='D8E6F7')
                  if theme=='blue' else dict(title='A4272B',brand='A4272B',folio='81605D',summary='512C2C',wash='FDF0EE',hair='E6C3BF',tab='F0D8D6'))
    colors.update(overrides)
    return colors

def partition(rect, weights, gap=12, vertical=False):
    """Arbitrary weighted row/column split. Returns child rectangles with unchanged cross axis."""
    x,y,w,h=rect
    if not weights or min(weights)<=0 or min(w,h)<=0:
        raise ValueError('Positive weights and bounds required')
    unit=((h if vertical else w)-(len(weights)-1)*gap)/sum(weights)
    if unit<=0:
        raise ValueError('Gap exceeds available space')
    result=[]
    for a in weights:
        result.append((x,y,w,a*unit) if vertical else (x,y,a*unit,h))
        if vertical: y+=a*unit+gap
        else: x+=a*unit+gap
    return result

def put(o,tag,**attrs):
    return ET.SubElement(o,q(tag),{k:str(v) for k,v in attrs.items()})

def pt(n): return str(round(12700*n))


def text_properties(parent, tag, size, ink, bold=False, face='微软雅黑', latin='Times New Roman',
                    italic=False, baseline=0, lang='zh-CN'):
    """Use the same explicit font pair on runs, paragraph defaults and paragraph ends."""
    pr=put(parent,tag,sz=round(size*100),lang=lang,altLang='en-US' if lang=='zh-CN' else 'zh-CN',
           b=int(bold),i=int(italic),baseline=baseline)
    put(put(pr,'a:solidFill'),'a:srgbClr',val=ink)
    for script,font in [('latin',latin),('ea',face),('cs',latin)]:
        put(pr,'a:'+script,typeface=font)
    return pr


def _symbol_runs(line):
    """One variable per @...@. Accept both f_cp and f_{cp}."""
    terms=line.split('@')
    if len(terms)%2==0:
        raise ValueError('Unpaired @ in '+line)
    for i,term in enumerate(terms):
        if not i%2:
            if term: yield term,False,0
            continue
        if not re.fullmatch(r'[A-Za-zΑ-Ωα-ωϕϵϑϰϱ](?:[_^](?:\{[^{}@_^]+\}|[A-Za-z0-9Α-Ωα-ω]+))?',term):
            raise ValueError('Expected a single variable with optional subscript or superscript: '+term)
        yield term[0],True,0
        if len(term)>1:
            yield term[2:].strip('{}'),False,-25000 if term[1]=='_' else 30000


def set_symbols(shape,text,size=14.8,ink='192E44',spacing=111):
    """Replace a native legend in place. Retain its geometry, margins, alignment and bullets."""
    body=shape.find('p:txBody',NS)
    if body is None:
        raise ValueError('Expected a native shape with p:txBody')
    old=body.findall('a:p',NS)
    new=[]
    for index,line in enumerate(text.replace('\r\n','\n').replace('\r','\n').split('\n')):
        source=old[min(index,len(old)-1)] if old else None
        pp=source.find('a:pPr',NS) if source is not None else None
        p=ET.Element(q('a:p'))
        if pp is None:
            pp=put(p,'a:pPr',algn='l')
            put(pp,'a:buNone')
        else:
            pp=deepcopy(pp)
            p.append(pp)
        for node in pp.findall('a:lnSpc',NS)+pp.findall('a:defRPr',NS):
            pp.remove(node)
        ln=ET.Element(q('a:lnSpc'))
        pp.insert(0,ln)
        put(ln,'a:spcPct',val=round(spacing*1000))
        first=source.find('a:r/a:rPr',NS) if source is not None else None
        bold=first is not None and first.get('b') in ('1','true')
        default=text_properties(pp,'a:defRPr',size,ink,bold)
        ext=pp.find('a:extLst',NS)
        if ext is not None: ext.addprevious(default)
        for value,italic,shift in _symbol_runs(line):
            run=put(p,'a:r')
            opts=dict(face='Times New Roman',lang='en-US') if italic or shift else {}
            text_properties(run,'a:rPr',size,ink,bold,italic=italic,baseline=shift,**opts)
            put(run,'a:t').text=value
        text_properties(p,'a:endParaRPr',size,ink,bold)
        new.append(p)
    for p in old: body.remove(p)
    body.extend(new)
    return shape

class Components:
    def box(self,rect,fill=None,edge=None,*,stroke=.9,dash=False,radius=0,kind=None,
            name='分区',text='',size=16,ink=None,bold=False,align='ctr',margin=0,spacing=100,face=None):
        self.check(rect)
        node=self._shape(name,rect,text,size,ink or self.colors['ink'],bold,align,fill,edge,dash,margin,spacing)
        geom=node.find('p:spPr/a:prstGeom',NS)
        geom.set('prst',kind or ('roundRect' if radius else 'rect'))
        if radius and min(rect[2:])>0:
            put(geom[0],'a:gd',name='adj',fmla='val '+str(min(50000,round(100000*radius/min(rect[2:])))))
        node.find('p:spPr/a:ln',NS).set('w',pt(stroke))
        if face:
            for f in node.iter(q('a:ea')): f.set('typeface',face)
        return node

    def label(self,text,rect,size=16,ink=None,*,bold=False,align='l',name='文字',face='微软雅黑',
              mark=None,ital=False,spacing=100,bullet=None,indent=19,latin='Times New Roman',bullet_pct=85):
        """**span** marks local focus; bullet=(symbol,color,face) sets a hanging native marker."""
        n=self.box(rect,text=text,size=size,ink=ink,bold=bold,align=align,name='text.'+name,
                   spacing=spacing,face=face)
        for p,raw in zip(n.iter(q('a:p')),text.split('\n')):
            for f in p.iter(q('a:latin')): f.set('typeface',latin)
            runs=p.findall('a:r',NS)
            styled=[k%2 for k,t in enumerate(raw.split('**')) if t]
            for r,emphasis in zip(runs,styled):
                pr=r[0]
                if ital: pr.set('i','1')
                if emphasis: pr.find('a:solidFill/a:srgbClr',NS).set('val',mark or self.colors['focus'])
            if bullet:
                sym,col,font=bullet
                pp=p[0]
                pp.set('marL',pt(indent))
                pp.set('indent',pt(-indent))
                default=pp.find(q('a:defRPr'))
                if default is not None: pp.remove(default)
                pp.remove(pp.find(q('a:buNone')))
                put(put(pp,'a:buClr'),'a:srgbClr',val=col)
                put(pp,'a:buSzPct',val=round(bullet_pct*1000))
                put(pp,'a:buFont',typeface=font)
                put(pp,'a:buChar',char=sym)
                if default is not None: pp.append(default)
        return n

    def symbols(self,text,rect,size=14.8,ink='192E44',spacing=111,**kw):
        """Editable symbol legend, e.g. @σ_c@、@f_{cp}@（MPa） and @w^2@."""
        kw.setdefault('name','符号说明')
        shape=self.label(' ',rect,size,ink,spacing=spacing,**kw)
        return set_symbols(shape,text,size,ink,spacing)

    def report_point(self,text,rect,*,symbol='■',color=None,marker_font='Segoe UI Symbol',
                     name='汇报点',**kwargs):
        """Keep the marker on the paragraph, including for legacy hollow-square calls."""
        if symbol in ('□','▫','◻','▢'): symbol='◆'
        return self.label(text,rect,bullet=(symbol,color or self.colors['brand'],marker_font),
                          name=name,**kwargs)

    def heading(self,text,rect,*,color=None,size=17,bar=True,ink=None,symbol='●',
                indent=None,bullet_pct=72):
        """One movable shape. Legacy bar=False selects plain text, never a separate bar."""
        tint=self.colors['focus'] if self.deck.theme=='blue' else self.colors['brand']
        style=dict(size=size,ink=ink or self.colors['brand'],bold=True,name='分题')
        if not bar:
            return self.label(text,rect,**dict(style,name='无标分题'))
        return self.report_point(text,rect,symbol=symbol,color=color or tint,
                                 indent=size*.93 if indent is None else indent,
                                 bullet_pct=bullet_pct,**style)

    def guide(self,text,rect,*,symbol='◆',color=None,size=17.5,ink=None,indent=None,
              mark=None,bullet_pct=80):
        """Second-level lead with a theme marker and independently coloured emphasis."""
        return self.report_point(text,rect,symbol=symbol,color=color,name='二级导览',
                                 size=size,ink=ink or self.colors['ink'],bold=True,
                                 indent=size*1.14 if indent is None else indent,
                                 mark=mark,bullet_pct=bullet_pct)

    def add_note(self,text):
        """Append to the actual Notes body, preserving existing speaker notes and sources."""
        text=text.strip()
        if text:
            self.note='\n\n'.join(t for t in (self.note,text) if t)

    def references(self,entries,*,start=1,left=33,right=43,bottom=10,size=11,inline=False):
        """Number once, align short citations with the folio, stack longer entries upward."""
        if isinstance(entries,str): entries=[entries]
        rows=[]
        for raw in entries:
            clean=re.sub(r'^(?:\[\d+\]\s*|(?:参考文献|文献依据|资料来源|图源|原图)[\s:：]*)+',
                         '',raw.strip())
            if not clean or '\n' in clean or '\r' in clean:
                raise ValueError('Supply one non-empty citation per entry')
            rows.append(f'[{start+len(rows)}] {clean}')
        if not rows:return []
        if start<1 or bottom<0 or right<38 or not 9<=size<=12:
            raise ValueError('Check reference number, 9–12 pt size and page-number clearance')
        if inline: rows=['\u3000\u3000'.join(rows)]
        pitch=size*1.56
        x,y,w,h=self.safe
        rects=[(x+left,y+h-bottom-pitch*(len(rows)-i),w-left-right,pitch)
               for i in range(len(rows))]
        return [self.label(t,box,size,'111111',name='参考文献',face='微软雅黑',
                           latin='Times New Roman') for t,box in zip(rows,rects)]

    def panel(self,rect,*,title=None,edge=None,fill='FFFFFF',dash=False,radius=6,
              band=None,head_h=29,ink=None,size=16,stroke=.85,align='ctr',name='模块'):
        x,y,w,h=rect
        frame=self.box(rect,fill,edge or self.colors['hair'],stroke=stroke,dash=dash,
                       radius=radius,name='panel.'+name)
        if title:
            self.box((x+.6,y+.6,w-1.2,head_h),band or self.colors['wash'],name='band.'+name,
                     text=title,size=size,ink=ink or self.colors['brand'],bold=True,align=align,
                     margin=8 if align=='l' else 0)
        return frame

    def tab(self,text,rect,*,badge='',color=None,ink=None,size=18,background=None,pad=5,solid=None):
        """Edge label. Measure the actual run; only the white panel's hairline is masked."""
        from inspect_template import geometry
        import os
        from PIL import ImageFont
        x,y,w,h=rect
        color=color or self.colors['brand']
        for item in reversed(list(self.tree)[2:]):
            if not item[0][0].get('name','').startswith('panel.'): continue
            area=geometry(item)
            if not area:continue
            u,v,bw,bh=area
            if u-1<=x<=u+bw and abs(v-y-h/2)<=max(4,h*.4):
                panel_fill=item.find('p:spPr/a:solidFill/a:srgbClr',NS)
                if panel_fill is not None:background=panel_fill.get('val')
                break
        light=(background or 'FFFFFF').upper()=='FFFFFF'
        try:
            font=ImageFont.truetype(os.path.join(os.environ.get('WINDIR','C:/Windows'),'Fonts','msyhbd.ttc'),round(size*10))
            extent=font.getlength(text)/10
        except OSError:
            from unicodedata import east_asian_width
            extent=size*sum(1 if east_asian_width(c) in 'WFA' else .615 for c in text)
        inset=pad+(h+8 if badge else 0)
        needed=inset+extent+pad+1.2
        if x+needed>self.safe[0]+self.safe[2]:raise ValueError('Allow room for the measured tab text.')
        if solid or not light:
            return self.box((x,y,needed,h),color,text=(badge+'  ' if badge else '')+text,
                            bold=True,ink='FFFFFF',size=size,radius=3,name='tag.实底题签')
        self.box((x,y+h/2-1.6,needed,3.2),'FFFFFF',name='mark.题签底')
        if badge:
            self.box((x+pad,y,h,h),color,text=badge,size=size-1,ink='FFFFFF',
                     bold=True,name='tag.题号',radius=2)
        return self.label(text,(x+inset,y,max(w-inset,extent+3),h),size,ink or color,bold=True,name='压边题签')

    def chapters(self,items,active,rect=None,*,size=12.5,gap=3):
        """Compact running chapter index in the blue header; active is zero-based."""
        if self.deck.theme!='blue' or self.role not in ('body','gallery'):
            raise ValueError('Use stage_nav in the body for other templates.')
        if active not in range(len(items)):raise IndexError(active)
        x,y,w,h=rect or (457,18,373,30)
        if not (0<=x<x+w<=843 and 0<=y<y+h<=63):raise ValueError('Keep the header clear of the crest and rule.')
        title=next(o for o in list(self.tree)[2:] if o[0][0].get('name')=='tpl.title')
        tr=title.find('p:spPr/a:xfrm',NS)
        tr[1].set('cx',pt(x-int(tr[0].get('x'))/12700-7))
        out=[]
        for i,(text,r) in enumerate(zip(items,partition((x,y,w,h),[1]*len(items),gap))):
            on=i==active
            obj=self._shape('nav.chapter.'+text,r,text,size,self.colors['title'] if on else '667A90',
                            on,'ctr',self.colors['wash'] if on else None,spacing=100)
            out.append(obj)
            if on:
                a,b,c,f=r
                self._shape('mark.章位',(a,b+f-2,c,2),'',size,fill=self.colors['brand'])
        return out

    def focus(self,picture,region=None,*,point=None,text='',label=None,leader=None,
              color=None,fill='FFFFFF',ink=None,size=13,dash=True,stroke=1.25,
              kind='rect',tag='聚焦',anchor=None):
        """Use 0..1 coordinates on the actual placed image. label/leader use slide points.
        region=(x,y,w,h). point is the target of a short leader, or a small open circle.
        Manual leader=[(x,y), ...] may have elbows. Never paint over data with a tag."""
        from inspect_template import geometry
        u,v,w,h=geometry(picture)
        key=picture[0][0].get('id')
        name='focus.'+str(key)+'.'+tag
        c=color or self.colors['focus']
        objects=[]
        def xy(a,b):
            if not (0<=a<=1 and 0<=b<=1):raise ValueError('Use normalized figure coordinates.')
            return u+a*w,v+b*h
        if region is not None:
            a,b,f,g=region
            if min(f,g)<=0:raise ValueError('Empty region')
            x,y=xy(a,b);xx,yy=xy(a+f,b+g)
            objects.append(self.box((x,y,xx-x,yy-y),edge=c,stroke=stroke,dash=dash,kind=kind,
                                    name='mark.'+name))
        if point is not None:
            tx,ty=xy(*point)
            if not text and not leader:
                objects.append(self.box((tx-4,ty-4,8,8),edge=c,stroke=stroke,kind='ellipse',name='mark.'+name))
        if text:
            if not label:raise ValueError('Place the caption clear of axes and the data region.')
            a,b,f,g=label
            if point is not None and not leader:
                sx,sy=anchor or (max(a,min(tx,a+f)),max(b,min(ty,b+g)))
                leader=[(sx,sy),(tx,ty)]
        if leader:
            for j,(p1,p2) in enumerate(zip(leader,leader[1:])):
                if p1==p2:continue
                objects.append(self.line(p1,p2,ink=c,width=stroke,arrow=j==len(leader)-2,name=name))
        if text:
            objects.append(self.box(label,fill,c,stroke=.85,radius=3,name='guide.'+name,
                                    text=text,ink=ink or c,bold=True,size=size,spacing=100))
        return objects

    def stage_nav(self,items,active,rect,*,weights=None,active_fill='FFFFFF',
                  quiet=None,active_ink=None,size=15,gap=2):
        """Zero-based index. Keep the geometry across slides to signal phase changes."""
        if active not in range(len(items)): raise IndexError(active)
        out=[]
        cells=partition(rect,weights or [1]*len(items),gap)
        if len(cells)!=len(items): raise ValueError('One width per label')
        for i,(text,cell) in enumerate(zip(items,cells)):
            on=i==active
            out.append(self.box(cell,active_fill if on else quiet or self.colors['wash'],
                         text=text,bold=on,size=size,ink=active_ink or self.colors['brand'] if on else '536377',
                         name='nav.'+text))
            if on:
                x,y,w,h=cell
                self.box((x,y+h-2,w,2),active_ink or self.colors['brand'],name='mark.当前阶段')
        return out

    def finding(self,text,rect,*,fill=None,edge=None,ink=None,mark=None,size=17,bar=False,align='ctr'):
        x,y,w,h=rect
        self.box(rect,fill or self.colors['wash'],edge,name='panel.结论带')
        if bar:
            self.box((x,y,4,h),self.colors['brand'],name='mark.结论')
        return self.label(text,(x+10,y,w-20,h),size,ink or self.colors['summary'],bold=True,
                          mark=mark,align=align,name='研究判断')

    def path(self,points,*,fill=None,ink=None,width=1.2,dash=False,closed=False,name='示意'):
        """Layout and guide marks only. Scientific curves and mechanics go through scientific()."""
        xs,ys=zip(*points)
        x,y=min(xs),min(ys)
        w,h=max(max(xs)-x,.001),max(max(ys)-y,.001)
        obj=self.box((x,y,w,h),fill,ink,dash=dash,stroke=width,name='art.'+name)
        g=obj.find('p:spPr/a:prstGeom',NS)
        g.tag=q('a:custGeom')
        for typ in ['gdLst','ahLst','cxnLst']:put(g,'a:'+typ)
        put(g,'a:rect',l='l',t='t',r='r',b='b')
        path=put(put(g,'a:pathLst'),'a:path',w=pt(w),h=pt(h),fill='norm' if fill else 'none',
                 stroke=1 if ink else 0)
        for i,(u,v) in enumerate(points):
            put(put(path,'a:lnTo' if i else 'a:moveTo'),'a:pt',x=pt(u-x),y=pt(v-y))
        if closed: put(path,'a:close')
        return obj

    def group(self,parts,name='图组'):
        """Group direct siblings without flattening. Use separate top-level nodes for routes."""
        from inspect_template import geometry
        if not parts or any(o.getparent() is not self.tree for o in parts):
            raise ValueError('Group direct siblings only')
        bounds=list(map(geometry,parts))
        x,y=min(t[0] for t in bounds),min(t[1] for t in bounds)
        w,h=max(t[0]+t[2] for t in bounds)-x,max(t[1]+t[3] for t in bounds)-y
        g=self._new('GrpSp','group.'+name)
        p=put(put(g,'p:grpSpPr'),'a:xfrm')
        for off,ext in [('off','ext'),('chOff','chExt')]:
            put(p,'a:'+off,x=pt(x),y=pt(y))
            put(p,'a:'+ext,cx=pt(w),cy=pt(h))
        for node in parts:g.append(node)
        return g

    def group_from(self,start,name):
        return self.group(list(self.tree)[start:],name)

    def route(self,**options):
        from route_diagram import Route
        return Route(self,**options)

    def equation(self,*args,native=False,**kwargs):
        """LaTeX string by default. Explicit native=True selects office_math's OMML API."""
        if native:
            from office_math import equation_row
        else:
            from latex_math import equation_row
        return equation_row(self,*args,**kwargs)

    def scientific(self,asset,rect,alt):
        """Path-only SVG plus transparent 600 dpi PNG. Render at the final slot size."""
        from sci_figure import insert
        return insert(self,asset,rect,alt)

    def xy(self,*args,**kwargs):
        """Existing editable Office data charts only. For scientific figures use scientific()."""
        from xy_chart import xy
        return xy(self,*args,**kwargs)

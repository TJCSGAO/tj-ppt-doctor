"""Directional graph made of real, movable PowerPoint nodes and native bound connectors."""
from inspect_template import q, NS
from studio import pt, put

SCHEMES={
 'amber':('FFF3DD','A16A18','D6AE68','FFFAEF'),
 'jade': ('DEF1EB','146858','83B4A6','F2FAF7'),
 'iris': ('ECE9F9','5F5091','A8A0CD','F7F6FD'),
 'rose': ('FBE7E5','A5383C','CD9899','FEF5F3'),
 'azure':('E1EDFC','1E568E','8CAED1','F3F8FD')}

class Route:
    def __init__(self,slide,schemes=None,flow='455A70',feedback='B55D1A',width=1.35):
        self.s=slide
        self.schemes={**SCHEMES,**(schemes or {})}
        self.flow,self.feedback,self.width=flow,feedback,width
        self.nodes={}
        self.edges=[]

    def lane(self,title,rect,tone,*,side=0,head_h=30,size=16,dash=True,radius=0,fill='FFFFFF',**kwargs):
        band,ink,line,pale=self.schemes[tone]
        if side:
            x,y,w,h=rect
            self.s.panel(rect,fill=fill,edge=line,stroke=.8,dash=dash,radius=radius,name=title)
            return self.s.box((x+1,y+1,side,h-2),band,name='band.'+title,ink=ink,text=title,
                              size=size,bold=True,**kwargs)
        return self.s.panel(rect,title=title,fill=fill,edge=line,dash=dash,band=band,
                            ink=ink,head_h=head_h,size=size,radius=radius,stroke=.8,name=title,**kwargs)

    def node(self,key,text,rect,tone='azure',kind='input',size=15,**style):
        if key in self.nodes: raise KeyError(key)
        band,ink,line,pale=self.schemes[tone]
        output_style=(dict(fill='F1F6FD',edge='8BAACC',ink='114F82') if self.s.deck.theme=='blue'
                      else dict(fill='FCF3F0',edge='C99491',ink='882E30'))
        attrs={
          'input':dict(fill='FFFFFF',edge='99ABBD',radius=3),
          'method':dict(fill=pale,edge=line,bold=True,radius=6),
          'output':dict(**output_style,bold=True,radius=4),
          'focus':dict(fill=ink,ink='FFFFFF',bold=True,radius=6),
          'feedback':dict(fill='FFF7EA',edge='D49351',ink='A45512',radius=9,stroke=.8)
        }[kind]
        obj=self.s.box(rect,text=text,size=size,name='node.'+key,**{**attrs,**style})
        self.nodes[key]=(obj,rect)
        return obj

    @staticmethod
    def _port(rect,side):
        x,y,w,h=rect
        return {'T':(x+w/2,y),'L':(x,y+h/2),'B':(x+w/2,y+h),'R':(x+w,y+h/2)}[side]

    def wire(self,src,dst,ports='RL',*,feedback=False,ink=None,width=None,arrow=True,bend=.5):
        """Ports T,L,B,R match Office's rectangle connection sites. Use real decision nodes on feedback paths."""
        a,ra=self.nodes[src]
        b,rb=self.nodes[dst]
        s,e=ports
        begin=self._port(ra,s)
        end=self._port(rb,e)
        vertical=s in 'TB'
        orthogonal=vertical!=(e in 'TB')
        x,y=begin
        u,v=end
        dx,dy=u-x,v-y
        if abs(dx)+abs(dy)<.01: raise ValueError('No clearance for connector')
        obj=self.s.line(begin,end,ink=ink or (self.feedback if feedback else self.flow),
                        width=width or self.width,arrow=arrow,dash=feedback,name=src+'-'+dst,
                        bind=[(a,'TLBR'.index(s)),(b,'TLBR'.index(e))])
        obj[0][0].set('name',('return.' if feedback else 'flow.')+src+'-'+dst)
        sp=obj.find('p:spPr',NS)
        geom=sp.find(q('a:prstGeom'))
        geom.set('prst','straightConnector1')
        if abs(dx)>.01 and abs(dy)>.01:
            geom.set('prst','bentConnector2' if orthogonal else 'bentConnector3')
            if not orthogonal:
                put(geom[0],'a:gd',name='adj1',fmla='val '+str(round(bend*100000)))
            if vertical:
                xf=sp.find(q('a:xfrm'))
                xf.attrib.clear()
                xf.set('rot','5400000')
                if dy<0: xf.set('flipH','1')
                if dx>0: xf.set('flipV','1')
                xf[0].set('x',pt((x+u-abs(dy))/2))
                xf[0].set('y',pt((y+v-abs(dx))/2))
                xf[1].set('cx',pt(abs(dy)))
                xf[1].set('cy',pt(abs(dx)))
        self.edges.append((src,dst,ports,feedback))
        return obj

    def across_rows(self,src,dst,channel_y,*,left_gutter=None,**style):
        """Bound orthogonal hand-off. Turn in the inter-row whitespace, then enter
        via the left gutter for titled panels or from above for side-labelled lanes.
        The native four-segment connector keeps a single pair of bound endpoints.
        """
        x,y=self._port(self.nodes[src][1],'B')
        u,v=self._port(self.nodes[dst][1],'L' if left_gutter is not None else 'T')
        if not y<channel_y<v or u>=x:
            raise ValueError('Choose clear whitespace between successive rows')
        ratio=(channel_y-y)/(v-y)
        if left_gutter is None:
            return self.wire(src,dst,'BT',bend=ratio,**style)
        if left_gutter >= u:
            raise ValueError('Last elbow must be left of the recipient')
        link=self.wire(src,dst,'BL',**style)
        geom=link.find('p:spPr/a:prstGeom',NS)
        geom.set('prst','bentConnector4')
        for i,part in enumerate((ratio,(left_gutter-x)/(u-x)),1):
            put(geom[0],'a:gd',name='adj'+str(i),fmla='val '+str(round(part*100000)))
        return link

    def chain(self,*keys,**style):
        return [self.wire(u,v,**style) for u,v in zip(keys,keys[1:])]

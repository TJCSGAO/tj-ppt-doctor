"""Scientific figure assets for ppt-doctor. Physical units are PowerPoint points.
Draw on a Matplotlib Figure, keep a Python recipe, publish a standalone outline
SVG and a transparent 600 dpi PNG. No raster marks are allowed in the SVG.
"""
from __future__ import annotations
import argparse,io,json,math,posixpath
from copy import deepcopy
from contextlib import contextmanager
from dataclasses import asdict,dataclass
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
from PIL import Image
from inspect_template import NS,q,links,relationships,entries,geometry
from latex_math import ASVG,EXT,SVG,_write,_streams,_rid,_xml

DPI=600
S='{'+SVG+'}'
PALETTES={
 'blue':dict(primary='#104F87',accent='#B84927',tint='#DEEFFB',area='#579EDA',
             frame='#94BADA',soft='#EEF6FD',warm='#FEF1E9'),
 'red':dict(primary='#962934',accent='#13736C',tint='#FAE8E1',area='#D58776',
            frame='#D5A699',soft='#FDF1EC',warm='#E6F5F0')}
INK='#32373C'
GREY='#69717A'
AXIS='#444B51'
@dataclass(frozen=True)
class Asset:
    svg:bytes
    png:bytes
    width:float
    height:float
    recipe:str

@contextmanager
def canvas(width,height,theme):
    """Use inside a with block; no process-wide font changes or pyplot registry."""
    import matplotlib as m
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.font_manager import findfont
    for face in ('Microsoft YaHei','Times New Roman','STIXGeneral'):
        findfont(face,fallback_to_default=False)
    options={'font.family':['Microsoft YaHei','Times New Roman','STIXGeneral'],
        'mathtext.fontset':'stix','axes.unicode_minus':True,'text.color':INK,
        'axes.edgecolor':AXIS,'axes.linewidth':.88,'axes.spines.right':False,
        'axes.spines.top':False,'xtick.direction':'out','ytick.direction':'out',
        'xtick.color':AXIS,'ytick.color':AXIS,'xtick.major.width':.74,'ytick.major.width':.74,
        'xtick.major.size':3,'ytick.major.size':3,'axes.labelsize':13,
        'font.size':12.5,'legend.frameon':False,'lines.linewidth':1.85,
        'lines.antialiased':True,'lines.solid_joinstyle':'round','lines.solid_capstyle':'round',
        'svg.fonttype':'path','svg.hashsalt':'ppt-doctor-sci','path.simplify':False,
        'savefig.bbox':None,'savefig.transparent':True,'figure.facecolor':'none','axes.facecolor':'none'}
    if min(width,height)<=0 or width*height>1_000_000:
        raise ValueError('Choose a finite positive slide-scale canvas')
    with m.rc_context(options):
        fig=Figure(figsize=(width/72,height/72),dpi=144)
        FigureCanvasAgg(fig)
        fig._science_fills=[]
        try:yield fig,dict(PALETTES[theme])
        finally:fig.clear()

def wash(ax,x,y,top,bottom,*,base=0,zorder=.2):
    """Tint to a scalar baseline, or exactly between sampled upper and lower curves.
    For ordered bands use matching x arrays. Split crossings before filling.
    """
    from matplotlib.patches import Polygon
    import numpy as np
    x,y=np.asarray(x,float),np.asarray(y,float)
    if x.ndim!=1 or x.size<2 or x.shape!=y.shape:
        raise ValueError('Expected paired, one-dimensional samples')
    lo=np.broadcast_to(np.asarray(base,float),x.shape)
    if not all(np.isfinite(a).all() for a in (x,y,lo)):
        raise ValueError('Split missing data into separate bands')
    if np.ndim(base) and (np.any(lo>y) or np.any(np.diff(x)<=0)):
        raise ValueError('Band requires increasing x and a lower boundary at or below y')
    pts=np.column_stack((np.r_[x,x[::-1]],np.r_[y,lo[::-1]]))
    extent=(x.min(),x.max(),min(y.min(),lo.min()),max(y.max(),lo.max()))
    if extent[1]<=extent[0] or extent[3]<=extent[2]:
        return None  # A zero-width/height region has no area.
    art=Polygon(pts,closed=True,facecolor=top,edgecolor='none',lw=0,zorder=zorder)
    art.set_gid('tone%d'%len(ax.figure._science_fills))
    ax.add_patch(art)
    ax.figure._science_fills.append((art,top,bottom,extent))
    return art

def journal_axes(ax,*,minor=(2,2),guides=(),ink='#2D3B48',size=11.6):
    """Open frame for a slide-size linear plot. Call after setting the major ticks."""
    from matplotlib.ticker import AutoMinorLocator
    ax.grid(False,which='both')
    for key,sp in ax.spines.items():
        sp.set_visible(key in ('bottom','left'))
        sp.set(color=ink,linewidth=.94,capstyle='butt',zorder=9)
    ax.tick_params(which='both',direction='out',top=False,right=False,colors=ink)
    ax.tick_params(which='major',width=.84,length=3.6,pad=3.6,labelsize=size)
    ax.tick_params(which='minor',width=.54,length=2.0,color='#506272')
    for axis,n in zip((ax.xaxis,ax.yaxis),minor):
        if n and axis.get_scale()=='linear':
            axis.set_minor_locator(AutoMinorLocator(n))
        for tick in axis.get_ticklabels():
            tick.set_fontfamily('Times New Roman')
        axis.label.set_fontsize(size*1.29)
        axis.labelpad=4.2
    for y in guides:
        ax.axhline(y,color='#E4EBF1',lw=.50,solid_capstyle='butt',zorder=.1)

def stroke(ax,x,y,color,*,role='main',width=None,dashes=None,halo=0,zorder=4):
    """Paper/screen pen hierarchy. Dash lengths are physical pt, independent of width."""
    import matplotlib as mpl
    pen,pattern={'main':(2.14,None),'compare':(1.92,(8.15,4.98)),
                 'guide':(.67,(3.1,2.55))}[role]
    pen=pen if width is None else width
    pattern=pattern if dashes is None else dashes
    if halo:
        ax.plot(x,y,color='white',lw=pen+2*halo,solid_capstyle='round',zorder=zorder-.1)
    with mpl.rc_context({'lines.scale_dashes':False}):
        line,=ax.plot(x,y,color=color,lw=pen,ls=(0,pattern) if pattern else '-',
                      solid_joinstyle='round',solid_capstyle='round',
                      dash_joinstyle='round',dash_capstyle='butt' if role=='guide' else 'round',
                      zorder=zorder)
    return line

def curve_tag(ax,point,knee,edge,text,color,tint,*,side='left',size=11.6,
              marker='dot',pad=(5.6,3.3),bar=2.55):
    """Data anchor + elbow + edge midpoint. Measure the tag in pt, not data units.
    Finish setting axis limits first. Returns the patch for clearance checks.
    """
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.transforms import Affine2D
    if side not in ('left','right') or marker not in ('dot','peak',None):
        raise ValueError('Unknown tag side or marker')
    fig=ax.figure
    units=Affine2D().scale(1/72)+fig.dpi_scale_trans
    ex,ey=units.inverted().transform(ax.transData.transform(edge))
    t=ax.text(ex,ey,text,ha='center',va='center',fontsize=size,fontweight='bold',
              linespacing=1.08,color=color,transform=units,zorder=7.6)
    bb=t.get_window_extent(fig.canvas.get_renderer()).transformed(units.inverted())
    w,h=bb.width+2*pad[0]+bar,bb.height+2*pad[1]
    sign=1 if side=='left' else -1
    t.set_position((ex+sign*(w+bar)/2,ey))
    def patch(x,y,width,height,radius,fc,z):
        obj=FancyBboxPatch((x,y),width,height,transform=units,facecolor=fc,edgecolor='none',
             boxstyle='round,pad=0,rounding_size=%g'%radius,linewidth=0,zorder=z)
        ax.add_patch(obj)
        return obj
    ax.plot(*zip(point,knee,edge),color=color,lw=.89,solid_capstyle='round',
            solid_joinstyle='round',zorder=6.1)
    tag=patch(ex if sign==1 else ex-w,ey-h/2,w,h,3.0,tint,7)
    patch(ex if sign==1 else ex-bar,ey-h/2+1,bar,h-2,bar/2,color,7.2)
    if marker=='peak':
        for area,alpha in ((275,.078),(149,.135)):
            ax.scatter(*point,s=area,c=color,alpha=alpha,edgecolors='none',zorder=6.2)
    if marker:
        ax.scatter(*point,s=64 if marker=='peak' else 36,c=color,edgecolors='white',
                   linewidths=1.36 if marker=='peak' else 1.12,zorder=6.6)
    return tag



def _outline(raw,ramps):
    from matplotlib.colors import to_hex,to_rgba
    root=E.fromstring(raw,E.XMLParser(no_network=True,resolve_entities=False,remove_comments=True))
    refs={e.get('id'):e for e in root.iter() if e.get('id')}
    for e in root.xpath('//*[local-name()="metadata" or local-name()="style"]'):
        e.getparent().remove(e)
    # Resolve Matplotlib glyph and marker references so Office needs no font files.
    for u in list(root.iter(S+'use')):
        ref=u.get('{http://www.w3.org/1999/xlink}href','')
        if not ref.startswith('#'):raise ValueError('Nonlocal object')
        original=refs[ref[1:]]
        if original.tag!=S+'path':raise ValueError('Use plain path markers')
        g=E.Element(S+'g')
        g.set('transform',(u.get('transform','')+' translate(%s %s)'%(u.get('x','0'),u.get('y','0'))).strip())
        for k in ['style','clip-path','fill','stroke','opacity']:
            if u.get(k) is not None:g.set(k,u.get(k))
        p=deepcopy(original);p.attrib.pop('id',None);g.append(p)
        u.getparent().replace(u,g)
    for e in list(root.iter(S+'defs')):
        for p in list(e):
            if p.tag==S+'path':e.remove(p)
        if not len(e):e.getparent().remove(e)
    gr=E.Element(S+'defs');root.insert(0,gr)
    for patch,top,bottom,_ in ramps:
        key=patch.get_gid()
        node=refs[key]
        shape=node if node.tag==S+'path' else node.find('.//'+S+'path')
        gradient=E.SubElement(gr,S+'linearGradient',id='r'+key,x1='0%',y1='0%',x2='0%',y2='100%')
        for offset,value in [('0%',top),('100%',bottom)]:
            stop=E.SubElement(gradient,S+'stop',offset=offset,attrib={'stop-color':to_hex(value)})
            alpha=to_rgba(value)[3]
            if alpha<1:stop.set('stop-opacity',format(alpha,'.6g'))
        shape.attrib.pop('style',None);shape.set('fill','url(#r'+key+')');shape.set('stroke','none')
    # Presentation attributes work on Office versions ignoring CSS style sheets.
    for el in root.iter():
        style=el.attrib.pop('style','')
        for pair in style.split(';'):
            if ':' in pair:
                key,val=map(str.strip,pair.split(':',1));el.set(key,val)
    root.set('stroke-linejoin','round');root.set('stroke-linecap','butt')
    E.cleanup_namespaces(root)
    return E.tostring(root,encoding='utf-8',xml_declaration=True)

def export(fig,recipe):
    """Export at the exact canvas size. Keep transparent margins and axis alignment."""
    import numpy as np
    from matplotlib.colors import to_rgba
    w,h=fig.get_size_inches()*72
    for axis in fig.axes:
        for label in (*axis.get_xticklabels(),*axis.get_yticklabels()):
            if label.get_text().isascii():label.set_fontfamily('Times New Roman')
    dest=io.BytesIO()
    fig.savefig(dest,format='svg',transparent=True,metadata={'Date':None})
    svg=_outline(dest.getvalue(),fig._science_fills)
    dest=io.BytesIO()
    imgs=[]
    try:
        for art,top,bot,extent in fig._science_fills:
            ax=art.axes;art.set_visible(False)
            arr=np.linspace(to_rgba(bot),to_rgba(top),512).reshape(512,1,4)
            im=ax.imshow(arr,extent=extent,origin='lower',aspect='auto',interpolation='bilinear',
                         zorder=art.get_zorder(),clip_on=True)
            im.set_clip_path(art);imgs.append(im)
        fig.savefig(dest,format='png',dpi=DPI,transparent=True,pil_kwargs={'compress_level':5})
    finally:
        for im in imgs:im.remove()
        for art,*_ in fig._science_fills:art.set_visible(True)
    asset=Asset(svg,dest.getvalue(),float(w),float(h),recipe)
    validate(asset)
    return asset

def validate(asset):
    """Shared authoring and PowerPoint QA. Reject embedded bitmaps and unresolved type."""
    root=E.fromstring(asset.svg,E.XMLParser(no_network=True,resolve_entities=False))
    if root.tag!=S+'svg' or not root.findall('.//'+S+'path'):raise ValueError('Missing vector paths')
    if root.xpath('//*[local-name()="image" or local-name()="text" or local-name()="use" or local-name()="script" or local-name()="foreignObject"]'):
        raise ValueError('Raster, live text or external object in SVG')
    if any(k.endswith('href') for el in root.iter() for k in el.attrib):raise ValueError('SVG link')
    box=list(map(float,root.get('viewBox').replace(',',' ').split()))
    if max(abs(a-b) for a,b in zip(box[2:],(asset.width,asset.height)))>.03:raise ValueError('Wrong physical SVG size')
    if not asset.recipe:raise ValueError('Missing source recipe')
    with Image.open(io.BytesIO(asset.png)) as im:
        if im.format!='PNG' or 'A' not in im.getbands() or im.getchannel('A').getextrema()!=(0,255):
            raise ValueError('Transparent PNG required')
        if min(im.info.get('dpi',(0,)))<599 or max(abs(v-u*DPI/72) for v,u in zip(im.size,box[2:]))>1.05:
            raise ValueError('600 dpi fallback does not match the figure')


@dataclass(frozen=True)
class LockIn:
    """Dimensionless drawing coordinates. No measured values or calibrated law."""
    critical:float=.505
    band:tuple=(.296,.764)
    narrow:tuple=(.427,.664)
    transition:float=.159
    height_ratio:float=.423
    mode:float=.361
    mode_high:float=.433
    def curves(self):
        import numpy as np
        a,b=self.band; c,d=self.narrow; t=self.transition
        if not (0<a-t<a<c<self.critical<d<b<b+t<1 and 0<self.height_ratio<1
                and 0<self.mode<.5 and 0<self.mode_high<.5):raise ValueError('Inconsistent schematic parameters')
        def smooth(v):
            z=np.clip(v,0,1)
            return z*z*z*(10+z*(-15+6*z))
        p=a+(b-a)*self.mode; r=c+(d-c)*self.mode_high
        x=np.unique(np.r_[np.linspace(0,1,1001),a,b,c,d,p,r,self.critical])
        ref=.93*x
        fn=.93*self.critical
        weight=smooth((x-a+t)/t)*smooth((b+t-x)/t)
        freq=(1-weight)*ref+weight*fn
        def envelope(lo,hi,peak):
            u=np.clip((x-lo)/(hi-lo),0,1)
            # Compact, asymmetric C2 beta bump with peak at u=peak. No sampled vertices.
            return (u/peak)**2.35*((1-u)/(1-peak))**(2.35*(1-peak)/peak)
        low=.87*envelope(a,b,self.mode)
        high=.87*self.height_ratio*envelope(c,d,self.mode_high)
        return x,ref,fn,freq,low,high

def lock_in(theme,width=None,height=None,params=LockIn()):
    """Frequency plateau and two amplitude envelopes on a common wind-speed axis."""
    import numpy as np
    from matplotlib.lines import Line2D
    w,h=width or (462 if theme=='blue' else 527),height or (341 if theme=='blue' else 228)
    wide=h/w<.57
    if w<415 or h<213:raise ValueError('Choose a larger two-panel slot or shorten annotations')
    x,ref,fn,freq,low,high=params.curves()
    a,b=params.band; c,d=params.narrow; cr=params.critical
    font=12.15 if wide else 12.7
    with canvas(w,h,theme) as (fig,p):
        main,alt=p['primary'],p['accent']
        l,r=46,10
        top,bottom,gap=(18,26,22) if wide else (24,30,29)
        span=(h-top-bottom-gap)/2
        dims=lambda y:[l/w,y/h,(w-l-r)/w,span/h]
        upper=fig.add_axes(dims(bottom+span+gap))
        lower=fig.add_axes(dims(bottom),sharex=upper)
        def text(ax,u,v,s,color=INK,sz=font,**kwargs):
            opts=dict(ha='center',va='center',fontsize=sz,color=color,zorder=11,clip_on=False)
            return ax.text(u,v,s,**{**opts,**kwargs})
        def label(ax,xy,at,title,ink,fill):
            ax.annotate(title,xy=xy,xytext=at,ha='center',va='center',color=ink,
                fontsize=font+.2,annotation_clip=False,zorder=8,
                bbox=dict(boxstyle='round,pad=.22,rounding_size=.27',fc=fill,lw=.54,ec=ink+'78'),
                arrowprops=dict(arrowstyle='-',connectionstyle='arc3,rad=0',color=ink,lw=.84,shrinkA=1,shrinkB=2.4))
        def bracket(ax,x1,x2,v,title,color,below=False):
            mid=(x1+x2)/2; half=(69 if not below else 40)/(w-l-r)
            h0=(3.6 if below else -3.6)/span
            for edge,stop in [(x1,mid-half),(x2,mid+half)]:
                ax.plot([edge,edge,stop],[v+h0,v,v],clip_on=False,lw=.87,color=color,zorder=11)
            text(ax,mid,v,title,color,font+.3)
        def dot(ax,x,y,col,size=6.1):
            ax.plot(x,y,ls='none',marker='o',ms=size,mfc=col,mec='white',mew=1.05,zorder=10)
        def guide(ax,xstart,xend,y,color,ls,width):
            ax.plot([xstart,xend],[y,y],lw=width,color=color,ls=ls,clip_on=False)
        for ax,vertical in ((upper,r'脱涡频率  $f_{\mathrm{s}}$'),(lower,r'竖向振幅  $A$')):
            ax.set(xlim=(0,1),ylim=(0,1),xticks=[.2,.4,.6,.8],yticks=[.235,fn,.705,.94])
            journal_axes(ax,minor=(0,0))
            ax.tick_params(axis='both',labelbottom=False,labelleft=False,pad=2)
            ax.spines['bottom'].set_zorder(7)
            ax.spines['left'].set_zorder(7)
            ax.set_ylabel(vertical,rotation=90,fontsize=font+.9,labelpad=0)
            ax.yaxis.set_label_coords((-l+20)/(w-l-r),.5)
            wash(ax,[a,b],[1,1],p['tint'] if ax==upper else p['soft'],p['soft'] if ax==upper else p['tint'],zorder=.1)
            for z in (.235,.705):
                ax.axhline(z,lw=.47,ls=(0,(2.6,3.6)),color='#D3D9DF',zorder=.46)
            for z in (a,b):ax.axvline(z,lw=.82,ls=(0,(3.6,2.5)),color=p['frame'],zorder=1.3)
        # The two axes align physically; guides project the same critical speed.
        for z in [a,b,cr]:
            fig.add_artist(Line2D([(l+z*(w-l-r))/w]*2,[(bottom+span)/h,(bottom+span+gap)/h],
                transform=fig.transFigure,ls=(0,(3,2.45)),lw=.77,color=p['frame'] if z!=cr else '#8C929B',zorder=-.1))
        upper.axhline(fn,color='#899098',ls=(0,(3,2.7)),lw=.86,zorder=1.4)
        upper.plot(x,ref,lw=1.16,color='#707B88',ls=(0,(4,2.8)),zorder=2)
        stroke(upper,x,freq,main,zorder=3)
        upper.vlines(cr,0,fn,colors='#78828C',linestyles=(0,(3.25,2.5)),lw=.89)
        dot(upper,cr,fn,main,6.8)
        for z in (a,b):dot(upper,z,fn,main,5.2)
        text(upper,-9/(w-l-r),fn,r'$f_{\mathrm{n}}$',INK,font+2,ha='right')
        bracket(upper,a,b,1+9.2/span,r'低 $\mathrm{Sc}$ 锁定区  $\mathrm{Lock}$-$\mathrm{in}$',main)
        guide(upper,.018,.066,.871,main,'solid',2)
        text(upper,.08,.871,'可振断面',main,font-.38,ha='left')
        guide(upper,.018,.066,.615,'#707B88',(0,(4,2.8)),1.15)
        text(upper,.08,.615,'静止断面',GREY,font-.38,ha='left')
        text(upper,.974,.352,r'$f_{\mathrm{s},0}=\mathrm{St}\,U/D$',GREY,font+1.6,ha='right')
        text(upper,cr,-gap/(2*span),r'$U_{\mathrm{cr}}$',INK,font+1.9,
             bbox=dict(boxstyle='square,pad=.03',facecolor='white',edgecolor='none'))
        # A lower peak and a narrower band are a qualitative case, not a bridge limit.
        wash(lower,x,low,p['area'],p['soft'],zorder=1)
        lower.axvline(cr,color='#8B939B',lw=.83,ls=(0,(3.25,2.5)),zorder=1.9)
        for z in (c,d):lower.vlines(z,0,.135,color=alt,lw=.8,ls=(0,(1.8,1)),zorder=2)
        stroke(lower,x,low,main,zorder=3)
        mask=(x>=c)&(x<=d)
        stroke(lower,x[mask],high[mask],alt,role='compare',zorder=4)
        for y,ink,fill,title,loc in [
            (low,main,p['soft'],r'低 $\mathrm{Sc}$',(.184,.833)),
            (high,alt,p['warm'],r'高 $\mathrm{Sc}$',(.841,.37))]:
            k=np.argmax(y); point=(x[k],y[k])
            label(lower,point,loc,title,ink,fill)
            dot(lower,*point,ink,7 if not wide else 6.4)
        bracket(lower,c,d,-13.3/span,r'高 $\mathrm{Sc}$ 锁定区',alt,True)
        text(lower,1,-13.3/span,r'风速  $U$',INK,font+.73,ha='right')
        if not np.allclose(upper.get_position().intervalx,lower.get_position().intervalx,rtol=0,atol=1e-9):
            raise ValueError('Panels have different horizontal extents')
        for u in (a,cr,b,c,d):
            if abs(upper.transData.transform((u,0))[0]-lower.transData.transform((u,0))[0])>.01:
                raise ValueError('Misaligned shared speed coordinate')
        source=json.dumps(dict(engine='sci_figure.lock_in',version=1,theme=theme,params=asdict(params)),separators=(',',':'))
        return export(fig,source)


def _picture(pic,asset,rect,alt,key,rels):
    """Populate a p:pic without making it a latex_math refresh target."""
    from build_deck_base import add,relationship,transform
    if not alt.strip() or not asset.recipe:raise ValueError('Supply alt text and the figure recipe')
    if max(abs(asset.width-rect[2]),abs(asset.height-rect[3]))>.03:
        raise ValueError('Render at the requested width and height. Do not stretch.')
    nv=pic[0]
    nv[0].set('descr',alt)
    nv[0].set('title','sci-figure|'+asset.recipe)
    add(nv[1],'a:picLocks',noChangeAspect=1)
    ids={}
    for ext in ['png','svg']:
        ids[ext]=_rid(rels,'rScience')
        relationship(rels,ids[ext],'image','../media/'+key+'.'+ext)
    fill=add(pic,'p:blipFill')
    blip=add(fill,'a:blip');blip.set(q('r:embed'),ids['png'])
    slot=add(add(blip,'a:extLst'),'a:ext',uri=EXT)
    svg=E.SubElement(slot,'{'+ASVG+'}svgBlip',nsmap={'asvg':ASVG})
    svg.set(q('r:embed'),ids['svg'])
    add(add(fill,'a:stretch'),'a:fillRect')
    sp=add(pic,'p:spPr');transform(sp,rect)
    add(add(sp,'a:prstGeom',prst='rect'),'a:avLst')
    return pic

def insert(slide,asset,rect,alt):
    """Insert a new scientific panel in a ppt-doctor Deck, headed by a paired PNG/SVG."""
    slide.check(rect)
    deck=slide.deck
    i=1
    while any(f'ppt/media/science{i}.{ext}' in p for ext in ['png','svg'] for p in [deck.static,deck.extra]):i+=1
    key=f'science{i}'
    pic=slide._new('Pic','sci.figure.'+key)
    _picture(pic,asset,rect,alt,key,slide.rels)
    for ext,data in [('png',asset.png),('svg',asset.svg)]:
        path='ppt/media/'+key+'.'+ext
        deck.extra[path]=data
        if ext=='svg':deck.overrides[path]='image/svg+xml'
    return pic

def check_embedded(z,part,picture):
    vector,fallback=_streams(z,part,picture)
    meta=picture[0][0]
    if not meta.get('descr','').strip():raise ValueError('Missing scientific figure alt text')
    prefix,recipe=meta.get('title','').split('|',1)
    if prefix!='sci-figure' or not picture.xpath('p:nvPicPr/p:cNvPicPr/a:picLocks[@noChangeAspect="1"]',namespaces=NS):
        raise ValueError('Missing scientific source or aspect lock')
    validate(Asset(z.read(vector),z.read(fallback),*geometry(picture)[2:],recipe))

def replace(src,dest,page,object_name,asset,alt,*,edit=None):
    """Replace one named top-level drawing or refresh a self-contained pair.
    Optional edit(slide, notes) is for explicitly requested local text corrections.
    Always writes a new file; no code or command from a slide is ever executed.
    """
    from build_deck_base import element,add
    if page<1:raise ValueError('Page indexing starts at 1')
    with ZipFile(src) as z:
        part=entries(z,'ppt/presentation.xml','sldId')[page-1]
        xml=E.fromstring(z.read(part))
        tree=xml.find('p:cSld/p:spTree',NS)
        hits=[n for n in list(tree)[2:] if len(n) and len(n[0]) and n[0][0].get('name')==object_name]
        if len(hits)!=1:raise ValueError(f'Expected one target {object_name}, found {len(hits)}')
        old=hits[0]
        rect=geometry(old)
        changes={}
        name='sci.figure.'+object_name.removeprefix('group.').removeprefix('sci.figure.')
        if old.tag==q('p:pic') and object_name.startswith('sci.figure.'):
            ids=_streams(z,part,old)
            if max(abs(asset.width-rect[2]),abs(asset.height-rect[3]))>.03:raise ValueError('Redraw for the original slot')
            # Refuse shared targets, including multiple pictures within this slide.
            rel=links(z,part)
            for media in ids:
                target=posixpath.basename(media).encode()
                if sum(z.read(n).count(target) for n in z.namelist() if n.endswith('.rels'))!=1:
                    raise ValueError('Shared figure media. Insert a new private pair.')
                rid=next(r for r,t in rel.items() if t==media)
                if sum(1 for el in xml.iter() if el.get(q('r:embed'))==rid)!=1:raise ValueError('Shared slide image')
            changes.update(zip(ids,[asset.svg,asset.png]))
            old[0][0].set('title','sci-figure|'+asset.recipe)
            old[0][0].set('descr',alt)
        elif old.tag==q('p:grpSp'):
            children={n.get('id') for n in old.iter(q('p:cNvPr'))}-{old[0][0].get('id')}
            if any(o.get('spid') in children or o.tag in (q('a:stCxn'),q('a:endCxn')) and o.get('id') in children for o in xml.iter()):
                raise ValueError('Animation or connector refers to a group member')
            if old.findall('.//p:pic',NS):raise ValueError('Expected a drawing group without media')
            rels=E.fromstring(z.read(relationships(part)))
            pic=element('p:pic');nv=add(pic,'p:nvPicPr')
            add(nv,'p:cNvPr',id=old[0][0].get('id'),name=name)
            add(nv,'p:cNvPicPr');add(nv,'p:nvPr')
            key='science_p%d_%s'%(page,old[0][0].get('id'))
            _picture(pic,asset,rect,alt,key,rels)
            tree.replace(old,pic)
            ct=E.fromstring(z.read('[Content_Types].xml'))
            for ext,data in [('svg',asset.svg),('png',asset.png)]:
                path=f'ppt/media/{key}.{ext}'
                if path in z.namelist():raise ValueError('Existing media name')
                changes[path]=data
                if not ct.xpath('ct:Default[@Extension=$ext]',namespaces=NS,ext=ext):
                    add(ct,'ct:Override',PartName='/'+path,ContentType='image/svg+xml' if ext=='svg' else 'image/png')
            changes['[Content_Types].xml']=_xml(ct)
            changes[relationships(part)]=_xml(rels)
        else:raise ValueError('Target a named drawing group or existing science picture')
        if edit:
            note=next(p for p in links(z,part).values() if '/notesSlides/' in p)
            nt=E.fromstring(z.read(note));edit(xml,nt)
            changes[note]=_xml(nt)
        changes[part]=_xml(xml)
        _write(z,changes,dest)

def main():
    parser=argparse.ArgumentParser(description='Build a paired lock-in illustration or refresh an existing named drawing on a copy.')
    parser.add_argument('theme',choices=tuple(PALETTES));parser.add_argument('out',type=Path)
    parser.add_argument('--source',type=Path);parser.add_argument('--object');parser.add_argument('--page',type=int,default=5)
    parser.add_argument('--params',type=Path,help='Trusted JSON dictionary of LockIn parameters')
    parser.add_argument('--slot',type=float,nargs=2,metavar=('WIDTH','HEIGHT'))
    args=parser.parse_args()
    opts=LockIn(**json.loads(args.params.read_text('utf-8-sig'))) if args.params else LockIn()
    dims=args.slot or (None,None)
    if args.source:
        if not args.object or args.page<1:parser.error('Use --object and a positive page')
        with ZipFile(args.source) as z:
            part=entries(z,'ppt/presentation.xml','sldId')[args.page-1]
            art=E.fromstring(z.read(part)).find('p:cSld/p:spTree',NS)
            node,=[o for o in list(art)[2:] if len(o) and len(o[0]) and o[0][0].get('name')==args.object]
            dims=geometry(node)[2:]
    asset=lock_in(args.theme,*dims,params=opts)
    if args.source:
        replace(args.source,args.out,args.page,args.object,asset,
                '单模态脱涡频率与振幅随风速的变化。高 Sc 的示意峰值较低，锁定区较窄。')
    else:
        args.out.mkdir(exist_ok=True,parents=True)
        for ext,data in [('svg',asset.svg),('png',asset.png),('json',json.dumps(asdict(opts),indent=2).encode())]:
            with (args.out/f'lock_in_{args.theme}.{ext}').open('xb') as fp:fp.write(data)
if __name__=='__main__':main()

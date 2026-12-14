"""Generate the paired eight-page acceptance specimens. No experimental data are bundled."""
from pathlib import Path
import argparse
from build_deck_base import Deck
from latex_math import examples
from studio import partition

INK='182C42'
BLU='1B579B'
RED='BD3A2A'
TEAL='097F70'
ORANGE='C7671C'
GRAY='4A6178'
PALE='BDCFE1'
LABEL='演示示意数据'
SOURCES=('Shear Strength of Stud Connectors in Lightweight and Normal-Weight Concrete. Engineering Journal, 1971.',
         'Behavior of headed shear stud connectors subjected to cyclic loading. Steel and Composite Structures, 2017, 25(6), 705–716.',
         'Hysteretic Behaviour of Shear Stud Connectors in Composite Steel Moment-Resisting Frames. ce/papers, 2021.')
LINKS=['https://preserve.lehigh.edu/_flysystem/fedora/2024-01/320480.pdf','https://doi.org/10.12989/scs.2017.25.6.705','https://doi.org/10.1002/cepa.1333']
# Illustrative equivalent loop family. b weights linear force. Points are in loading order.
SPECS=[('参考环',INK,0.38),('固定参数',ORANGE,0.57),('逐圈更新',TEAL,0.42)]
def cycle(b,peak=72,amplitude=3,n=120):
    x=[1-2*i/n for i in range(n+1)]
    y=[b*t+(1-b)*(2*((1+t)/2)**3.6-1) for t in x]
    return [amplitude*t for t in x+[-t for t in x[1:]]],[peak*t for t in y+[-t for t in y[1:]]]

def stats(b,peak=72):
    x,y=cycle(b,peak)
    e=abs(sum((r-l)*(a+c)/2 for l,r,a,c in zip(x,x[1:],y,y[1:])))
    i=next(i for i,v in enumerate(y) if v<0)
    z=x[i-1]-y[i-1]*(x[i]-x[i-1])/(y[i]-y[i-1])
    return z,e

def dot(s,x,y,c,r=3,edge=None):
    return s.box((x-r,y-r,r*2,r*2),c,edge,kind='ellipse',name='mark.位置',stroke=.75)

def caption(s,txt,x,y,w,*,color=INK,size=14):
    if s.deck.theme=='red' and color==INK: color='322D2C'
    return s.label(txt,(x,y,w,24),size,color,bold=True,align='ctr',name='图名')

def note_label(s,x,y,w=140):
    return s.label(LABEL,(x+w-99,y,96,20),12,'975020',align='ctr',name='数据属性')

def response_plot(s,rect,kind):
    """Analytical teaching curves only. No geometry or experimental readings."""
    from sci_figure import canvas,export,wash
    import numpy as np
    w,h=rect[2:]
    with canvas(w,h,s.deck.theme) as (fig,p):
        a=fig.add_axes([38/w,28/h,1-51/w,1-39/h])
        a.tick_params(labelsize=10,length=2.4,pad=2)
        a.grid(axis='y',color='#D3DCE1',ls=(0,(2,3)),lw=.65,zorder=.1)
        def label(x,y,msg,col='primary'):
            a.text(x,y,msg,ha='center',va='center',color=p[col],fontsize=11.3)
        def point(x,y):
            a.scatter([x],[y],s=37,color=p['accent'],edgecolor='white',lw=.9,zorder=5)
        if kind=='peak':
            # Smooth reference envelope with a unit maximum at unit slip.
            x=np.linspace(0,3,301)
            y=x*np.exp(1-x)
            a.set(xlim=(0,3),ylim=(0,1.22),xticks=[0,1,2,3],yticks=[0,.5,1])
            wash(a,x,y,p['tint'],'#FFFFFF')
            a.plot(x,y,c=p['primary'])
            a.vlines(1,0,1,color=p['accent'],ls='--',lw=.85)
            point(1,1)
            label(1.6,1.1,'峰值','accent')
            xl,yl=r'$s/s_{\mathrm{p}}$',r'$Q/Q_{\mathrm{p}}$'
            desc='单调加载下的归一化剪力峰值'
        elif kind=='slip':
            # Under this assumed in-phase motion, us - uc has amplitude 3 mm.
            x=np.linspace(0,1,401)
            u=np.sin(2*np.pi*x)
            a.set(xlim=(0,1),ylim=(-5.2,5.2),xticks=[0,.5,1],yticks=[-4,0,4])
            a.fill_between(x,4*u,u,fc=p['tint'])
            a.plot(x,4*u,c=p['primary'])
            a.plot(x,u,c=p['accent'],ls='--',lw=1.45)
            a.vlines(.25,1,4,color='#536875',lw=1.1)
            a.scatter([.25,.25],[1,4],s=18,color=[p['accent'],p['primary']],edgecolor='white',lw=.6,zorder=5)
            label(.30,2.4,'$s$')
            for text,xy,at,col in [('钢侧',(.67,4*np.sin(1.34*np.pi)),(.34,-2.5),'primary'),
                                  ('混凝土侧',(.73,np.sin(1.46*np.pi)),(.76,2.1),'accent')]:
                a.annotate(text,xy,at,ha='center',va='center',color=p[col],fontsize=11.3,
                           arrowprops=dict(arrowstyle='-',color=p[col],lw=.7))
            xl,yl='$t/T$',r'$u\;(\mathrm{mm})$'
            desc='钢侧与混凝土侧位移之差为界面滑移'
        elif kind=='tangent':
            # Evaluate the same polynomial branch and its analytic derivative as in cycle().
            x,y=cycle(.38,n=600)
            a.set(xlim=(0,3.1),ylim=(-45,84),xticks=[0,1,2,3],yticks=[-36,0,36,72])
            a.axhline(0,c='#8595A1',lw=.8)
            a.plot(x[:301],y[:301],color=p['primary'])
            x0,y0=x[80],y[80]
            slope=24*(.38+.62*3.6*((1+x0/3)/2)**2.6)
            u=np.array([1.04,3.04])
            a.plot(u,y0+slope*(u-x0),color=p['accent'],ls='--',lw=1.45)
            point(x0,y0)
            a.annotate('当前卸载点',(x0,y0),(1.43,55),ha='center',va='center',color=p['primary'],
                       fontsize=11.3,arrowprops=dict(arrowstyle='-',color='#6B737A',lw=.8,shrinkB=5))
            a.annotate(r'切线斜率 $k_{\mathrm{t},e}$',(1.2,y0+slope*(1.2-x0)),(2.15,-18),
                       ha='center',va='center',color=p['accent'],fontsize=11.3,
                       arrowprops=dict(arrowstyle='-',color=p['accent'],lw=.7))
            xl,yl=r'$s\;(\mathrm{mm})$',r'$Q\;(\mathrm{kN})$'
            desc='正向卸载分支的当前点及切线刚度'
        else:
            raise ValueError(kind)
        a.set_xlabel(xl,fontsize=12,labelpad=0)
        a.set_ylabel(yl,fontsize=12,labelpad=1)
        art=export(fig,'smoke_example.response_plot '+kind)
    s.scientific(art,rect,'机理示意，'+desc)


def loop_figure(s,rect,explain=False):
    from sci_figure import canvas,export
    with canvas(*rect[2:],s.deck.theme) as (fig,p):
        ax=fig.add_axes([.055,.07,.88,.83],xlim=(-4.3,4.3),ylim=(-98,98))
        ax.spines[['left','bottom']].set_position('zero')
        ax.set(xticks=[],yticks=[])
        ax.text(.12,85,'$Q$',fontsize=13);ax.text(4.36,-6,'$s$',fontsize=13)
        u,v=cycle(.38,n=401)
        ax.fill(u,v,fc=p['tint'])
        ax.plot([-3,3],[-72,72],color='#767D84',ls='--',lw=1)
        for z in ([1] if explain else [.42,.71,1]):
            ax.plot(*cycle(.38,72*z,3*z,n=401),lw=1.7 if z==1 else 1.05,
                    color=p['primary'] if z==1 else p['accent'])
        ax.scatter([-3,3],[-72,72],s=32,color=p['primary'],edgecolor='white',zorder=4)
        if explain:
            x=stats(.38)[0]
            ax.scatter([x],[0],s=36,c=p['accent'],edgecolor='white',zorder=5)
            for label,pos,at in [('零力残余滑移',(x,0),(1.36,-60)),('反转点',(3,72),(2.08,92)),('割线',(-1.27,-30.48),(-3.58,35))]:
                ax.annotate(label,pos,at,ha='center',va='center',fontsize=11.6,color='#'+INK,
                     arrowprops=dict(arrowstyle='-',color='#6C7278',lw=.78))
        art=export(fig,'smoke_example.loop_figure detail='+str(explain))
    s.scientific(art,rect,'演示算例中的循环剪力与相对滑移滞回环')

def sample_plot(s,rect,series,xlim,ylim,xlabel,ylabel,size,name):
    import numpy as np
    from sci_figure import canvas,export
    w,h=rect[2:]
    with canvas(w,h,s.deck.theme) as (fig,p):
        ax=fig.add_axes([57/w,37/h,1-77/w,1-51/h])
        for direction,(lo,hi,step) in zip((ax.xaxis,ax.yaxis),(xlim,ylim)):
            direction.set_ticks(np.arange(lo,hi+.1*step,step))
        ax.set_xlim(*((.85,8.15) if name=='残余滑移演化' else xlim[:2]));ax.set_ylim(*ylim[:2])
        ax.tick_params(labelsize=size*.83)
        ax.set_xlabel(xlabel.replace(' s ',' $s$ '),fontsize=size)
        ax.set_ylabel(ylabel.replace(' Q ',' $Q$ '),fontsize=size)
        for row in series:
            color='#'+row['color']
            marker={'circle':'o','square':'s','diamond':'D'}.get(row.get('marker'))
            ax.plot(row['x'],row['y'],color=color,ls='--' if row.get('dash') else '-',
                    marker=marker,ms=row.get('marker_size',4),mew=1,mfc='white' if row.get('hollow') else color,
                    lw=row['width'],clip_on=True)
        art=export(fig,'smoke_example.sample_plot '+name)
    return s.scientific(art,rect,'演示示意数据，'+name)


def status(s,blue):
    y=96 if blue else 106
    m=26 if blue else 35
    s.panel((m,y,960-2*m,466-y),edge=s.colors['hair'],radius=11,name='研究现状')
    s.tab('栓钉连接的剪力与滑移关系',(m+14,y-16,310,31),badge='1.1',size=18)
    s.report_point('推出试验给出了连接件的**抗剪承载力和荷载–滑移关系**，循环试验进一步揭示了刚度退化和耗能变化 [1–2]。',
                   (m+19,y+20,894-2*m,24),size=15.2,symbol='▶')
    s.report_point('将试件规律用于组合梁分析，还要检验**卸载路径**能否反映钢梁与混凝土板之间的相对滑移 [3]。',
                   (m+19,y+49,894-2*m,24),size=15.2,symbol='▶')
    top=y+86
    cells=partition((m+15,top,930-2*m,420-top),[.95,1.28,1] if blue else [.94,1.18,1],14)
    for j,((x,yy,w,h),head,cap,tail,c) in enumerate(zip(cells,
        ['静力推出试验','循环加载试验','组合结构分析'],
        ['归一化荷载–滑移曲线示意','不同滑移幅下的滞回环示意','梁板相对滑移示意'],
        ['按峰值剪力与对应滑移归一化','从卸载支和环面积读取循环特征','两侧纵向位移之差为界面滑移'],
        [BLU,TEAL,'72529D'] if blue else [s.colors['brand']]*3)):
        s.panel((x,yy,w,h),edge='A6B9CE',fill='FBFCFE',dash=True,radius=0,name=head)
        s.heading(head,(x+12,yy+6,w-24,24),color=c,size=15.5,ink=INK if blue else '372B2A')
        rect=(x+8,yy+31,w-16,h-89)
        if j==1:loop_figure(s,rect)
        else:response_plot(s,rect,'peak' if j==0 else 'slip')
        caption(s,cap,x+1,420-53,w-2,size=13.2,color=INK if blue else '302A28')
        s.label(tail,(x+3,420-29,w-6,22),13.2,GRAY if blue else '534E4D',align='ctr',name='方法注解')
    s.label('仅凭**峰值和骨架线**，难以判定循环卸载后的残余滑移与单圈耗能。',
            (m+10,425,940-2*m,32),17,BLU if blue else s.colors['summary'],bold=True,align='ctr',name='科学问题')
    for i,text in enumerate(SOURCES):
        s.label('['+str(i+1)+']  '+text,(m+1,474+i*17,953-m*2,16),10.3,'495B6C',name='文献')

def roadmap(s,blue):
    g=s.route(width=1.3,flow='455A70' if blue else '615757')
    s.heading('相同峰值下，检验卸载路径对残余滑移和耗能的影响',
              (31 if blue else 40,85 if blue else 91,639,32),size=18,ink=s.colors['brand'])
    for x,c,label,dash in [(698,g.flow,'主流程',False),(803,g.feedback,'标定反馈',True)]:
        s.line((x,105),(x+32,105),arrow=True,ink=c,width=1.45,dash=dash)
        s.label(label,(x+38,92,90,24),14,c,name='线型图例')
    if blue:
        # Read down each column. Main paths inside every task go left to right.
        g.lane('任务一    试件信息与历程分组',(29,135,409,164),'amber')
        g.lane('任务二    本构参数识别',(29,335,409,173),'jade')
        g.lane('任务三    留出试件的响应计算',(487,135,443,164),'iris')
        g.lane('任务四    分支与整圈联合检验',(487,335,443,173),'rose')
        n=g.node
        n('构造','栓钉构造',(41,182,105,39))
        n('历程','加载制度',(41,241,105,39))
        n('分组','按试件\n划分样本',(178,203,113,56),'amber','method')
        n('留出','留出组',(323,182,103,39),'amber','output')
        n('标定','标定组',(323,241,103,39),'amber','output')
        for v in ['构造','历程']: g.wire(v,'分组')
        for v in ['留出','标定']: g.wire('分组',v)
        n('骨架','拟合骨架线',(41,384,108,43),'jade','method')
        n('卸载','识别卸载参数',(174,384,124,43),'jade','method')
        n('残差','检查残差',(323,384,103,43),'jade','output')
        n('调整','超出容差时调整参数',(137,454,198,33),'amber','feedback',13.3)
        g.across_rows('标定','骨架',317,left_gutter=15)
        g.chain('骨架','卸载','残差')
        g.wire('残差','调整','BR',feedback=True)
        g.wire('调整','卸载','TB',feedback=True)
        n('输入','滑移历程',(500,182,105,39))
        n('参数','标定参数',(500,241,105,39))
        n('模型','固定参数与\n逐圈更新对照',(634,203,137,56),'iris','method')
        n('预测','两组剪力\n预测历程',(798,203,119,56),'iris','output')
        g.wire('留出','输入')
        g.wire('残差','参数',bend=.36)
        for v in ['输入','参数']: g.wire(v,'模型')
        g.wire('模型','预测')
        n('联合','与试验值\n逐圈对照',(500,410,108,52),'rose','method')
        n('过零','过零点偏差',(636,384,123,39))
        n('面积','环面积偏差',(636,449,123,39))
        n('判定','定位偏差\n主导区段',(793,410,124,52),'azure','focus')
        g.across_rows('预测','联合',317,left_gutter=472)
        for v in ['过零','面积']:
            g.wire('联合',v)
            g.wire(v,'判定')
    else:
        n=g.node
        g.lane('试验记录\n与分组',(37,134,887,96),'amber',side=122)
        g.lane('循环参数\n识别',(37,255,887,117),'jade',side=122)
        g.lane('独立试件\n检验',(37,397,887,112),'rose',side=122)
        n('试件','栓钉构造',(181,143,130,33),size=14)
        n('历程','剪力与滑移',(181,187,130,33),size=14)
        n('校验','核对方向及量纲',(352,162,169,39),'amber','method')
        n('分组','按试件分组',(565,162,139,39),'amber','method')
        n('样本','标定组与留出组',(742,162,161,39),'amber','output')
        for v in ['试件','历程']: g.wire(v,'校验')
        g.chain('校验','分组','样本')
        n('标定','标定组曲线',(181,269,130,40))
        n('拟合','拟合骨架线',(352,269,169,40),'jade','method')
        n('识别','识别循环参数',(565,269,139,40),'jade','method')
        n('误差','检验残差',(742,269,161,40),'jade','output')
        n('修正','残差超限时重估',(555,327,159,31),'amber','feedback',13.4)
        g.across_rows('样本','标定',242.5)
        g.chain('标定','拟合','识别','误差')
        g.wire('误差','修正','BR',feedback=True)
        g.wire('修正','识别','TB',feedback=True)
        n('留出','留出组历程',(181,432,130,42))
        n('固定','固定参数',(351,411,170,34),'rose','method')
        n('更新','逐圈更新',(351,461,170,34),'rose','method')
        n('对照','与参考环对照',(565,432,139,42),'rose','output')
        n('差异','残余滑移偏差',(742,411,161,34),'rose','method')
        n('耗能','单圈耗能偏差',(742,461,161,34),'rose','method')
        g.across_rows('误差','留出',384.5)
        s.label('通过检验',(831,340,81,23),12,TEAL,name='通过条件')
        for v in ['固定','更新']:
            g.wire('留出',v)
            g.wire(v,'对照')
        g.wire('对照','差异')
        g.wire('对照','耗能')

def theory(s,blue):
    # Each row keeps the number column fixed across all equations.
    a,b=(26,495) if blue else (504,34)
    w=435 if blue else 422
    s.heading('循环指标的几何含义',(a+5,89,405,29),size=18)
    s.heading('从单圈响应到界面单元',(b+5,89,418,29),size=18)
    s.line((479,96),(479,463),ink='B6C6D8',width=1,dash=True)
    loop_figure(s,(a+17,123,w-31,177),True)
    caption(s,'图 1　剪力–滑移滞回环及特征点（示意）',a,299,w)
    response_plot(s,(a+17,326,w-31,126),'tangent')
    caption(s,'图 2　卸载分支与当前点的切线（示意）',a,453,w)
    for j,(formula,y,h,sub,c) in enumerate(zip(examples(),[156,267,384],[78,80,69],
            ['两反转点的连线斜率表示循环割线刚度','沿闭合路径积分得到单圈耗能','当前分支的切线刚度用于更新界面内力'],
            [s.colors['brand']]*3)):
        s.report_point(sub,(b+7,y-26,w-3,24),size=15.5,symbol='■',color=c)
        s.equation(formula,(b+12,y-3,w-19,h),j+1,body_size=15.5)
        if j<2:s.line((b+8,y+h+2),(b+w-3,y+h+2),ink='D4E1EB',width=.8)
    s.label('式（3）中，向量上、下两行分别为钢侧和混凝土侧位移增量。',(b+7,446,w-8,30),12.5,GRAY if blue else '544B48',name='符号说明')
    s.finding('割线刚度描述整圈的变形特征，切线刚度描述**当前加载点**的增量关系。',
              (31,483,898,40),size=16.5)

def legend(s,x,y,step=116):
    for i,(name,c,b) in enumerate(SPECS):
        u=x+i*step
        s.line((u,y),(u+30,y),ink=c,width=2.2,dash=i==1)
        if i==0:dot(s,u+15,y,c,2.4)
        s.label(name,(u+36,y-12,75,24),13.8,c,bold=True,name='图例')

def figures(s,blue):
    left,right=(32,560) if blue else (420,35)
    w=500
    s.stage_nav(['试件分组','参数识别','循环响应对照','指标判读'],2,
                (32,84 if blue else 90,896,32),weights=[1,1,1.2,1],size=15.5)
    s.heading('滑移幅 3 mm，取第 8 圈对照',(left+3,131,w,26),size=16.5)
    legend(s,left+58,180,129)
    s.heading('虚线框局部放大  ·  卸载过零点',(right+4,131,377,26),size=16.2,color='6C7EA8')
    full=[]
    zoom=[]
    metrics=[]
    for i,(name,c,b) in enumerate(SPECS):
        x,y=cycle(b)
        params=dict(name=name,color=c,dash=i==1,width=[2.25,2.1,2.15][i])
        full.append(dict(**params,x=x,y=y))
        zoom.append(dict(**params,x=x[:121],y=y[:121]))
        metrics.append(stats(b))
    # Exact sampled points and the selected zero intercepts, no smoothing.
    def markers(xx,yy,color):
        return dict(name='特征点',x=xx,y=yy,marker='circle',color=color,width=0,marker_size=5)
    full.append(dict(name='局部放大区',x=[.5,2.5,2.5,.5,.5],y=[-30,-30,30,30,-30],
                     color='6C7EA8',width=1.15,dash=True))
    full.append(markers([-3,3],[-72,72],INK))
    zoom.insert(0,dict(name='零剪力',x=[.5,2.5],y=[0,0],color='8E9CAE',width=1.1))
    for item,(z,e) in zip(SPECS,metrics):
        zoom.append(markers([z],[0],item[1]))
    sample_plot(s,(left,198,w,237),full,(-4,4,1),(-90,90,30),'滑移 s / mm','剪力 Q / kN',size=14,name='整圈滞回响应')
    sample_plot(s,(right,166,365,151),zoom,(.5,2.5,.5),(-30,30,15),'滑移 s / mm','剪力 Q / kN',size=12.2,name='过零点邻域')
    grid=s.table([['对照量','参考环','固定参数','逐圈更新'],
             ['残余滑移 / mm',*[f'{z:.2f}' for z,e in metrics]],
             ['耗能 / J',*[f'{e:.1f}' for z,e in metrics]]],
             right+4,354,[119,72,85,87],[26,26,26],size=13)
    from inspect_template import q
    for row in grid.iter(q('a:tr')):
        for cell,(_,col,_) in zip(row.findall(q('a:tc'))[1:],SPECS):
            for paint in cell.iter(q('a:rPr')):
                paint.find(q('a:solidFill'))[0].set('val',col)
    caption(s,'表 1　卸载过零点与单圈耗能',right+2,324,365,size=13.7)
    caption(s,'图 3　相同峰值下的剪力–滑移响应',left,439,w,size=14)
    note_label(s,right+191,440,174)
    z,e=metrics[0]
    d1,d2=[abs(m[0]-z) for m in metrics[1:]]
    s.report_point(f'峰值均为 72 kN，固定参数曲线的残余滑移偏小 **{d1:.2f} mm**，逐圈更新后偏小 **{d2:.2f} mm**。',
                   (46,475,868,43),size=16.2,symbol='◆',color=s.colors['brand'])
    return metrics

def conclusions(s,blue):
    s.stage_nav(['试件分组','参数识别','循环响应对照','指标判读'],3,
                (32,84 if blue else 90,896,32),weights=[1,1,1.2,1],size=15.5)
    x,u=(31,495) if blue else (495,37)
    cycles=list(range(1,9))
    traces=[]
    for i,(name,c,b) in enumerate(SPECS):
        residuals=[]
        for j in cycles:
            weight=[.57-.19*(j-1)/7,.57,.57-.15*(j-1)/7][i]
            residuals.append(stats(weight)[0])
        traces.append(dict(name=name,x=cycles,y=residuals,color=c,width=2,dash=i==1,
                           marker=['circle','diamond','square'][i],hollow=i!=0,marker_size=6))
    s.heading('等幅循环下的残余滑移演化',(x+5,133,408,29),size=18,ink=s.colors['brand'])
    legend(s,x+26,186,127)
    sample_plot(s,(x,204,427,202),traces,(1,8,1),(.9,1.6,.1),'循环次数','残余滑移 / mm',size=13.5,name='残余滑移演化')
    caption(s,'图 4　各圈正向卸载的零力残余滑移',x,405,427,size=14)
    note_label(s,x+256,433,155)
    a,b,c=[stats(z[2]) for z in SPECS]
    er1,er2=[100*abs(v[1]/a[1]-1) for v in (b,c)]
    findings=[
        ('峰值与割线刚度','三条曲线的峰值均为 **72 kN**，循环割线刚度均为 **24 kN/mm**，两项指标无法区分卸载路径。'),
        ('残余滑移与环面积',f'第 8 圈的参考残余滑移为 {a[0]:.2f} mm。逐圈更新后，耗能相对偏差由 **{er1:.1f}% 降至 {er2:.1f}%**。'),
        ('从试件到组合梁','将卸载规律用于界面单元时，需保留**加载历史**，并通过独立试件复核参数的适用范围。')]
    for j,(title,body) in enumerate(findings):
        y=134+j*111
        c0=s.colors['brand']
        s.box((u,y+2,27,26),c0,text=str(j+1),ink='FFFFFF',size=16,bold=True,radius=2,name='tag.分项')
        s.label(title,(u+39,y,365,30),18,c0,bold=True,name='结论分题')
        s.label(body,(u+2,y+30,413,62),15.5,INK if blue else '312E2D',mark=(c0 if j!=1 else ('A45012' if blue else '9F5115')),spacing=122,name='结论说明')
        if j<2:s.line((u,y+99),(u+413,y+99),ink='BECCDA',width=.8,dash=True)
    s.finding('判别循环传力特性，应同时比较**反转点、卸载过零点和闭合环面积**。',
              (32,473,896,44),size=17,mark=s.colors['brand'])

def build(theme,out):
    blue=theme=='blue'
    d=Deck(theme,manual=True)
    title='组合梁栓钉连接的循环滑移与传力退化'
    byline=('研究对象：栓钉连接\n研究方法：循环推出分析\n汇报专题：界面传力\n汇报时间：2026 年 12 月'
            if blue else '同济大学  桥梁工程系\n2026. 12')
    d.page(title,'cover',byline=byline,note='请先想象钢梁和混凝土板之间的一排栓钉。相同的最大剪力，能否说明它们卸载后的变形也一样？本次用演示示意数据说明怎样判读。')
    d.outline(['研究现状与科学问题','研究方案与理论方法','循环响应对比','研究结论'] if blue else
              ['研究现状与科学问题','总体技术路线','循环滑移与界面传力','循环响应对比','研究结论'],
              note='先看试验能观察哪些现象，再讲如何把试件响应转成界面单元的关系，最后对照整圈和局部曲线。')
    titles=(['1. 研究现状与科学问题','2.1 研究方案与技术路线','2.2 循环滑移与界面传力','3. 循环响应对比','4. 研究结论'] if blue
            else ['1  研究现状与科学问题','2  总体技术路线','3  循环滑移与界面传力','4  循环响应对比','5  研究结论'])
    notes=[
        '三图均为机理示意，未使用论文测值。左图令 x 为滑移与峰值对应滑移之比，以 x exp(1−x) 演示归一化剪力。中图比较不同滑移幅下的滞回环。右图设钢侧和混凝土侧按同一周期 T 同相正弦运动，振幅分别为 4 和 1 mm，两者之差的幅值为 3 mm。文献分别支持推出试验、循环响应及组合结构建模。具体问题是当峰值已给定，如何区分卸载后剩下多少滑移。'+'\n'+'\n'.join(LINKS),
        '这是拟采用的研究路线。标定试件用来确定模型参数，虚线只允许在标定组内返回。留出组提供共同的滑移输入，用实测剪力检验预测。后面的示意曲线只演示判读方法，未实施材料标定。',
        '反转点为各圈正负位移端点，Q 为界面剪力，s 为相对滑移，j 为圈次。闭合路径 Γ 对应耗能，1 kN·mm 等于 1 J。钢侧与混凝土侧位移增量的差引起等大反向内力。式（3）表示界面局部增量关系，图 2 取图 1 正向卸载分支在滑移 2.2 mm 处的解析切线。两图均为演示示意数据。',
        '演示示意数据。先找左右反转点，再看相同颜色的卸载支与零剪力线的交点。三条曲线采用相同幅值和峰值。残余滑移按卸载支线性插值，耗能按有向梯形积分绝对值计算。差值按未舍入量计算。未用真实试件或实桥数据。',
        '演示示意数据。第 1 至第 8 圈滑移幅均为 3 mm。参考、固定、更新三组卸载曲线的线性权重从 0.57 分别线性演化到 0.38、0.57、0.42。相对偏差以参考环为分母。图中差异为设定的教学算例，不能解释为模型验证或实桥退化速率。']
    for title,fn,note in zip(titles,[status,roadmap,theory,figures,conclusions],notes):
        fn(d.page(title,note=note),blue)
    d.page(role='closing',note='感谢各位老师。可围绕选取哪一段卸载曲线、怎样安排独立试件交流。')
    d.save(out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('theme',choices=['blue','red'])
    p.add_argument('output',type=Path)
    args=p.parse_args()
    build(args.theme,args.output)

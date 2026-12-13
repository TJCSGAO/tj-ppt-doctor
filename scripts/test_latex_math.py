"""Create a separate two-style acceptance slide, never insert it into a source paper."""
from pathlib import Path
import sys
from io import BytesIO
from PIL import Image
from lxml import etree as ET
from latex_math import render, SVG, examples, refresh
from build_deck_base import Deck
cases=[
r'\tau(s)=\begin{cases}K_0 s,&0\leq s\leq s_0\\\tau_0\,\dfrac{s_{\mathrm{f}}-s}{s_{\mathrm{f}}-s_0},&s_0<s<s_{\mathrm{f}}\\0,&s\geq s_{\mathrm{f}}\end{cases}',
r'\Delta\mathbf{f}=K_{\mathrm{t}}\begin{bmatrix}1&-1\\-1&1\end{bmatrix}\begin{bmatrix}\Delta u_{\mathrm{s}}\\\Delta u_{\mathrm{c}}\end{bmatrix}',
r'E_j=\left|\oint_{\Gamma_j} Q\,\mathrm{d}s\right|',
r'\begin{aligned}F&=K_0\,s\\W&=\int_0^s F(\xi)\,\mathrm{d}\xi=\frac{1}{2}K_0\,s^2\end{aligned}']

def demo(dest):
    d=Deck('blue',manual=True)
    s=d.page('分段关系、矩阵与积分',note='公式排版单元测试，与论文试件及数据无关。')
    for idx,(style,heading) in enumerate([('mathtype','Times 风格'),('latex','Computer Modern 风格')]):
        left=28+460*idx
        s.heading(heading,(left,84,422,29),size=17)
        for j,(formula,y,h) in enumerate(zip(cases,[123,228,309,390],[87,69,69,94])):
            obj,number=s.equation(formula,(left,y,426,h),j+1,size=15.5,style=style)
            assert obj[0][0].get('descr')==formula
            if j<3:s.line((left,y+h+5),(left+426,y+h+5),ink='BECFDE',width=.55)
        for src in cases+list(examples()):
            f=render(src,style=style)
            vec=ET.fromstring(f.svg)
            assert 0<f.axis<f.height and len(vec.findall('.//{'+SVG+'}path'))>2
            assert not vec.xpath('.//*[local-name()="text" or local-name()="image"]')
            with Image.open(BytesIO(f.png)) as png:
                assert png.mode=='RGBA' and png.info['dpi'][0]>599
                l,t,r,b=png.getbbox()
                assert l>0 and t>0 and r<png.width and b<png.height
    s.line((475,87),(475,484),ink='B8CADD',width=.7)
    d.save(dest)
    print('PASS',dest)
if __name__=='__main__':
    demo(Path(sys.argv[1]))

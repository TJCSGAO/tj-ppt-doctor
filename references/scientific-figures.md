# 科研曲线与机理图

**绘图边界**　技术路线、逻辑框图、分区和原图导览用 PowerPoint 原生对象。函数曲线、滞回路径、机理图及坐标系统一由 Matplotlib 或 TikZ/PGFPlots 生成。禁止用原生线段、自由曲线和矩形堆出科研图。保留已有真实原图及用户指定的原生数据图表。

**先定义证据。** 每幅图回答一个问题。示意图用有物理含义的连续函数，保留参数、假设和适用边界，图题明写“机理示意”。实测数据保留原采样顺序、缺测和突变，禁止为了圆滑篡改趋势。静止断面名义共振风速、实测锁定端点、响应峰位分开标识。阻尼对比须明确其余固定条件。

**按投影尺寸排。** 多联图按最终 pt 图幅重排，共用物理轴、范围与参考点。深灰左下轴 0.8–1.0 pt，细短等距刻度，必要处加极浅虚网格。主曲线连续且清晰，参考线细灰虚线，对照曲线用色相和线型双重区分。STIX 数学体与 Times 数字，变量斜体，算子、说明下标和单位正体，中文微软雅黑。图中公式与正文逐项对应。

**淡底托深线。** 蓝版用深蓝、冰蓝和砖红，红版用暗红、暖米和墨绿。区间用浅染，曲线下用纵向微渐变。峰点用白边实心圆，细引线和浅底小圆角短签落在净空处。检查指引不压曲线、文字、刻度与图例。紧凑图位先移近标注或缩减次要文字。

**双轨交付。** 在技能根目录运行，示例为以梁高作特征长度的单模态机理图。脚本只创建新输出，保留 Python 配方。PNG 供旧版 Office 使用。已转曲的 SVG 在幻灯片上按整体编辑，改参后由源码重出。

~~~powershell
python -B scripts/sci_figure.py blue export
python -B scripts/sci_figure.py red export
python -B scripts/sci_figure.py blue new.pptx --source current.pptx --object "sci.figure.锁频与振幅的对应关系（单模态机理示意）" --page 5 --params export/lock_in_blue.json
~~~

新页面由脚本直接嵌入。自定义图用同一引擎的 canvas、wash、export 和 insert，保留调用脚本与数据。不要把演示参数解释为实测幅值或工程限值。

~~~python
from sci_figure import lock_in
x, y, w, h = rect
asset = lock_in(s.deck.theme, w, h)
s.scientific(asset, rect, '单模态锁定区及两组阻尼的振幅响应示意')
~~~

**验收**　用 render_and_qa.py 定向渲染，核对路径 SVG、600 dpi 透明 PNG、比例锁、图源配方及共轴位置。放大查看两轨中文字、峰点和投影线，复核说明与曲线是否相符。

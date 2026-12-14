# 科研曲线与机理图

**绘图边界**　技术路线、逻辑框图、分区和原图导览用 PowerPoint 原生对象。Matplotlib 或 TikZ/PGFPlots 限科学数据与函数关系绘图。工程实体和有限元模型用高清原图加中文指引，缺图改为可检验的关系或方法架构。禁止用原生线段、自由曲线和矩形堆出科研图。保留已有真实原图及用户指定的原生数据图表。

**先定义证据。** 每幅图回答一个问题。示意图用有物理含义的连续函数，保留参数、假设和适用边界，图题明写“机理示意”。实测数据保留原采样顺序、缺测和突变，禁止为了圆滑篡改趋势。静止断面名义共振风速、实测锁定端点、响应峰位分开标识。阻尼对比须明确其余固定条件。

**线与字。** 先定最终图位。线性曲线图设好主刻度后调用 `journal_axes(ax,minor=(2,2),guides=(0.5,0.75))`，按需传水平参照值。默认左下深灰平端轴 0.94 pt，主次刻度向外、长 3.6 / 2.0 pt，数字 Times，数学体 STIX，轴题约为刻度字的 1.3 倍。中文微软雅黑、变量斜体、说明下标与单位正体。禁铺满点网格。

**线型分工。** `stroke` 按主线、对照、参考三层设置（`role` 取 `main`、`compare` 或 `guide`）。按放映尺寸起配 2.14 / 1.92 / 0.67 pt。对照用圆端长虚线，参照用短虚线，虚实步长按物理磅指定。线宽不改变虚线节奏。实测点、拟合和边界按证据区分，保留真实突变。

**分区填色。** 低饱和渐变托深线。蓝版雾蓝与青绿，红版暖米与墨绿。先用 `wash(ax,x,low,top,bottom,base=floor)`，再由 `base=low` 填至上包络。共用横坐标，交叉处插值分段，禁止两块从零起涂。残余平台以下另用极浅中性灰。上下端颜色均可带透明度。

**聚焦标注。** `curve_tag(ax,点,折点,签边中点,文字,主色,浅底)` 用数据坐标定位，按字宽排无框签。窄色条接两段引线，特征点加白边，`marker='peak'` 只给核心峰点。小空间用双行或换边，平台用短箭头。检查文字、曲线和投影线净距，再看实机放映图。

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

# 组件速查

`s` 为正文页，`rect` 是左、上、宽、高（pt）。组件接受自定义范围、色彩与字号。先看 `scripts/smoke_example.py` 中与任务最接近的一个函数。

| 需要 | 调用与取舍 |
|---|---|
| 非等宽组 | `studio.partition(rect, weights, gap)` 按权重列表拆任意组数。`s.panel(rect, title=..., band=..., dash=True)` 以浅色头或虚线界定一组 |
| 题签、小题、条目 | 边框上层放 `s.tab(text,rect,badge='1.1')`。`s.heading('试验分组',rect)` 默认红 ●，`s.guide('关注**零力交点**',rect)` 默认主题色 ◆，`s.report_point` 默认 ■。用 `symbol`、`color` 控制原生段落符号，悬挂缩进随文字一起移动 |
| 连续阶段 | `s.stage_nav(items,active,rect,weights=...)` 当前下标从 0 起。连续页沿用字序及宽度，只切换状态。`s.finding` 收跨图结论 |
| 图与表 | `s.image(path,rect,alt)` 等比。`s.path` 仅用于版面及导览轮廓，`s.group_from(start,name)` 将起点之后的对象编组，起点取 `len(s.tree)`。`s.table` 接行数据、列宽、行高 |
| 工程实体 | 桥梁、车辆、试件、加载布置和有限元模型优先取高清无水印 OA 学术原图或公开工程图，等比插入并加原生中文引导。严禁用代码几何图元拼工程简笔画。缺图改用方法架构或科学对照图 |
| 科学数据图 | [科研绘图](scientific-figures.md)中 `sci_figure.py` 只画统计柱线、热力图、多路径函数曲线、精度–耗时帕累托图、误差分布等。用 `s.scientific(asset,rect,alt)` 植入双轨。假设曲线显式标示意，真实前沿须有非支配样本依据。`s.xy` 仅供指定 Office 数据图表 |
| 配色 | 蓝版正文 `**关键词**` 默认正红 `#C00000`，主标题深蓝。曲线用序列名维护颜色、线型与符号。分区色与曲线色分别管理。同级方块与编号统一用模板主色，辅色只点明关键对照。红版题头和结论带选暗红或暖灰 |

**页脚和备注**　`s.references(['作者. 期刊, 年, 卷: 页码.', '机构. 公报名.'],inline=True)` 自动编为 [1]、[2]。短引同排，长引默认分行向上排，底边留 10 pt、右侧让页码。中文微软雅黑、英文数字 Times New Roman，11 pt、`#111111`。`s.add_note('试验条件、口径或待核事项')` 追加到演讲者备注，保留原讲稿。页脚只留编号文献和页码，公式必需的变量单位与图内证据标签就近放。

**路线**　先定义真实的逻辑端点，再连线。位置按数据流安排，可用多个泳道、并行或串联。各模块内部主线从左向右。跨行用 `g.across_rows(src,dst,channel_y,left_gutter=...)`，在行间留白处折转，沿色头外侧进入下一模块。侧标题泳道可省略 `left_gutter` 从上方进节点。保持节点独立。

```python
g = s.route(width=1.4)
g.lane('记录核验',(32,135,460,120),'jade')
g.node('history','滑移历程',(48,184,128,43))
g.node('align','核对方向和量纲',(228,184,190,43),'jade','method')
g.wire('history','align','RL')
```

T、L、B、R 对应上、左、下、右。`feedback=True` 生成暖色虚箭头，回路可经写明条件的 `feedback` 节点。自定义 `schemes` 用浅色头、主题字、边线、微染底四个色值。流程形状的端口要与走向一致。

## 公式与符号说明

默认 `scripts/latex_math.py`，`style='mathtype'` 用 Times 风格，`'latex'` 用 Computer Modern。按周边正文选 14–16 pt，默认 15.5 pt。**禁止大字号公式**。宽度不够就拆行或扩大栏宽，严禁撑满容器。独立编号用 Times New Roman 13–14 pt，右对齐且中心对准数学轴。

```python
s.equation(r'\sigma_{\mathrm{c}}=\frac{k\eta-\eta^2}{1+(k-2)\eta}\,f_{\mathrm{c}}',
           (434,111,492,53),1,size=15.5,body_size=14.6)
s.symbols('@σ_c@、@f_c@ 分别为压应力和抗压强度（MPa）。',(434,170,492,28))
```

支持 `cases`、`bmatrix`、`aligned`、`\oint`。列以 `&` 对齐，行用 `\\`。长式内部的小分式可选 `\tfrac`。公式外中文锁定微软雅黑，`@δ_m@`、`@ε_{cp}@`、`@w^2@` 按 Times New Roman 排，变量斜体，说明性下标、数字与单位正体。符号释义紧随对应公式。

优先本地 pdfLaTeX 或 XeLaTeX 与 newtx 或 lmodern，再查匹配字型的 MathJax SVG 环境，最后用 Matplotlib MathText 的 STIX 或 CM 轮廓。用 PyMuPDF 同源生成透明 600 dpi PNG。双轨入包，保留锁定比例、纯路径 SVG 和 `descr` 中的 LaTeX。仅当明确要求 PowerPoint 原生公式编辑时，用 `s.equation(expr,rect,1,native=True)` 调用 `office_math.py` 的结构表达式。

改式时编辑图片的替代文字，保留对象及其标题，保存后双击 Windows 下的 `scripts/rerender_math.cmd` 选择稿件，或直接拖放到该入口。命令行可限定页码。输出新稿，原稿保留。只有可信的本人公式才交给本地 TeX 编译。

```text
python -B scripts/latex_math.py --probe
python -B scripts/latex_math.py input.pptx revised.pptx --pages 10 11
python -B scripts/test_latex_math.py formula_test.pptx
```

## 原图导览与章节节奏

蓝版正文用同济深蓝短章题，详细判断移到二级题。长稿可用 `s.chapters(['背景','试验','机理','预测','结论'],2)`，下标从零开始。白底压边签按实际字宽仅遮边线，浅底面板用实色签或内嵌标题带。

```python
pic = s.image(path,(35,135,420,258),'原图号与工况')
s.focus(pic,(.62,.18,.18,.13),point=(.70,.20),text='第二峰',
        label=(458,143,78,24),color='C00000',tag='第二峰')
```

区域与锚点取**等比放置后图幅**的相对坐标。标签和折线用幻灯片 pt。用原轴刻度核准落点，指引线止于特征边缘，短签放净空。多图可共用短签，各图保留对应细框或落点。标题说明比较对象，颜色标同一系列或同一阶段。外文稿渲染加 `--paper` 查漏标，再目检文字与图例、数据、色标的关系。

## 图组与说明的轻重

主题色实心菱形引出导览句，红色实心圆点引出分题，阶段编号只对应可识别的图中位置。用 `partition` 留出宽窄不同的图位，`image` 等比放置，再按实际图幅用 `focus` 标同一构件或拐点。照片下沿的短题带避开数据、比例尺与文字；没有净空时改为紧贴图外。影像本身足以分组时，省去外层框。

## 无现成论文图时的外部配图

- 先写本页要证明的关系，再找能辨认部位、工况或响应的原图。实景交代对象，机理要有流场、试验或实测佐证。异源算例与事件照片分别标明身份。
- 从机构、作者或开放期刊追到原图。记录作者、原图号、网址、许可与像素。水印、网页边框、来源不清或只有缩略图就换源，不涂抹、遮盖水印。
- 按投影尺寸检查裁后像素。优先用 Office 原生等比裁剪保留原图，同组照片统一取景、视线和下沿。保留色标、单位及图例，靠题签与衬底协调色调，不改科学色义。
- 实机放大看图边残字、焦点、坐标和引线落点。注释放净空，示意曲线写明性质。图源进本页备注，多来源稿附页码与图片清单。

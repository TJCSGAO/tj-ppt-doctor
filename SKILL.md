---
name: tj-ppt-doctor
description: 按研究题目、论文或已有演示策划分镜，使用同济红蓝模板或指定母版制作、增补和检查可编辑中文科研 PPTX。适用于工科国自然上会、博士答辩、开题、项目论证、学术交流与施工讲座，尤其适合含技术路线、出版级矢量公式、试验及数值对照的页面。
---

# TJ PPT Doctor

1. **先做[分镜策划](references/storyboard-director.md)。** 一句话需求也要自主选场景、排页序、查原始公报和权威文献，逐页定问题、证据状态、主图工具和构图。新稿制图前用 `scripts/storyboard.py` 的 `check([(页码, 构图族, 通栏样式或空串), ...])` 检查正文。相邻不撞版，每 8 页至少 5 种。局部修改只查相关页。
2. **认场合，先看实页。** 明确听众、时间、交付段、最新手改页及图表来源。续页沿用邻页母版和专题栏，新稿按委托与参考页选择红或蓝。两色都能做答辩。见[叙事取舍](references/nsfc-phd-blueprint.md)与[协作建议](references/advisor-preferences.md)。
3. **先把研究讲通。** 文献汇报以作者原框架为唯一主线，先按节、图表、公式和核心发现核对覆盖，再定页数。每页记下章题、小题、主图及出处、希望听众看出的关系。顺读目的、内容、方法、结果、结论，拆开不同阶段和工况。区分拟做、已测、已算和示意。申请人实绩缺据留待填槽。原稿只借构图，不带旧署名、项目图和数据。公开示例只用授权公开素材或明确标注的通用演示数据。未发表研究、私人截图、内部图表及项目路径不得进入公开文件、备注或元数据。
4. **以证据决定版面。** 保留标识、题带和起笔。蓝版用深蓝短章题。长稿用章页或页眉进度导航。正文按[图文关系](references/engineering-slide-patterns.md)选[可组合组件](references/visual-components.md)。原图配可编辑中文指引，图题跟图。重点机制占主位，收口依证据变换，同式通栏最多连续两页。需要多色就让颜色标明对象、条件或反馈。参考[构图实例](references/group-style-dna.md)。
5. **制作与编辑。** 按[模板及调用](references/template-spec.md)克隆原型或指定源页。路线与方法架构用 `route_diagram.py`，原生形状限逻辑、容器和导览。工程实体优先用可溯源原图，禁用代码拼简笔画。科学数据图遵循[科研绘图规范](references/scientific-figures.md)，用 scripts/sci_figure.py 或 TikZ/PGFPlots 输出路径 SVG 与 600 dpi 透明 PNG，保留源码。默认用 `scripts/latex_math.py` 的 `mathtype` 风格，公式为路径 SVG 与透明 PNG 双轨，源码在替代文本。只有明确要求 PowerPoint 原生公式编辑才用 `office_math.py`。保留既有 MathType 对象。只替换工作稿内容，不覆盖原件。
6. **实际放映，定向修复。** 用 `scripts/render_and_qa.py` 渲染，外文论文稿追加 `--paper`。先看总览读序，再看逐页实图。按[验收反例](references/anti-patterns.md)检查图例、文字、几何与证据，对改动页重绘。交付可编辑稿和约定预览，注明数据或验证限制。只补几页时单独交付。

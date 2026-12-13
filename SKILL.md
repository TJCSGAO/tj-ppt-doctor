---
name: ppt-doctor-tj
description: 用同济土木课题组的红蓝原型或指定手改稿制作、增补和审查可编辑科研 PPTX。适用于工科国自然上会、博士答辩、开题、项目论证、学术交流与施工讲座，尤其适合含技术路线、出版级矢量公式、试验及数值对照的页面。
---

# PPT Doctor TJ

1. **认场合，先看实页。** 明确听众、时间、交付段、最新手改页及图表来源。续页沿用邻页母版和专题栏，新稿按委托与参考页选择红或蓝。两色都能做答辩。见[叙事取舍](references/nsfc-phd-blueprint.md)与[协作建议](references/advisor-preferences.md)。
2. **先把研究讲通。** 文献汇报以作者原框架为唯一主线，先按节、图表、公式和核心发现核对覆盖，再定页数。 每页记下章题、小题、主图及出处、希望听众看出的关系。顺读目的、内容、方法、结果、结论，拆开不同阶段和工况。区分拟做、已测、已算和示意。原稿只借构图，不带旧署名、项目图和数据。
3. **以证据决定版面。** 保留标识、题带和起笔。蓝版用深蓝短章题。长稿用章页或页眉进度导航。正文按[图文关系](references/engineering-slide-patterns.md)选[可组合组件](references/visual-components.md)。原图配可编辑中文指引，图题跟图。重点机制占主位，收口依证据变换，同式通栏最多连续两页。需要多色就让颜色标明对象、条件或反馈。参考[图文组织](references/group-style-dna.md)。
4. **制作与编辑。** 按[模板及调用](references/template-spec.md)克隆原型或指定源页。原生形状限技术路线、逻辑框图、容器和导览。自绘科研函数与机理图遵循[科研绘图规范](references/scientific-figures.md)，用 scripts/sci_figure.py 或 TikZ/PGFPlots 输出路径 SVG 与 600 dpi 透明 PNG，保留源码。默认用 `scripts/latex_math.py` 的 `mathtype` 风格，公式为路径 SVG 与透明 PNG 双轨，源码在替代文本。只有明确要求 PowerPoint 原生公式编辑才用 `office_math.py`。保留既有 MathType 对象。只替换工作稿内容，不覆盖原件。
5. **实际放映，定向修复。** 用 `scripts/render_and_qa.py` 渲染，外文论文稿追加 `--paper`。先看总览读序，再看逐页实图。按[验收反例](references/anti-patterns.md)检查图例、文字、几何与证据，对改动页重绘。交付可编辑稿和约定预览，注明数据或验证限制。只补几页时单独交付。

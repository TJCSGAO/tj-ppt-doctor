# ppt-doctor-tj · 中文科研 PPT 与论文答辩

**让评委一眼看懂，哪条曲线支撑了哪项结论。**

PPT Doctor TJ 是一款面向工科研究生和科研团队的 **Codex Skill**。把论文、试验数据和汇报时长交给 Codex，它会沿用课题组旧稿的版式，或选用同济红蓝模板，制作可编辑的 PowerPoint。适合国自然（NSFC）上会、开题报告、硕士与博士答辩、组会文献汇报。

*A Codex skill for academic PowerPoint slides, from journal clubs to PhD defenses. Pair LaTeX equations with scientific figures, then check each slide in PowerPoint.*

| 红版 · 看清曲线差异 | 蓝版 · 讲清公式含义 |
| --- | --- |
| [![红版示例，放大卸载过零点并对照残余滑移](docs/red.png)](docs/red.png) | [![蓝版示例，滞回环上的割线和阴影面积对应刚度与耗能公式](docs/blue.png)](docs/blue.png) |

**三条曲线的峰值都是 72 kN，差别藏在卸载到零的那一刻。** 红版保留整圈曲线，单独放大过零点，读出三组残余滑移。蓝版把割线、阴影面积和公式排在一起，讲清刚度和耗能分别从哪里来。

两张图均由示例脚本生成，经桌面版 PowerPoint 导出。点击可看原图。数据仅用于演示排版和读图。

## 从一篇论文到一场答辩

- **读论文**　按原文章节核对关键图表和公式，在原图旁加中文标注，保留图号、出处与试验条件。
- **改路线图**　节点、连接线和表格可以在 PowerPoint 里编辑。移动任务框时，绑定的箭头跟着走。
- **排公式与科研图**　LaTeX 公式保留源码，Matplotlib 曲线可改参数重绘。矢量 SVG 配高清透明 PNG，减少换电脑放映时的字体问题。
- **上台前检查**　用桌面版 PowerPoint 逐页导出，检查文字越界、标点换行和图像比例。临时改两页，就只复查那两页。

[安装并试用](#从这里开始) · [查看八页示例的设计思路](STYLE_DIAGNOSIS.md) · [按任务选组件](#选择组件) · [非商业许可](#使用许可)

## 从这里开始

**作为 Skill 使用**　在 Windows 上准备好 Python 3.10+ 和 Git。以 Codex 为例，在 PowerShell 中运行

```powershell
git clone https://github.com/TJCSGAO/ppt-doctor-tj.git "$HOME\.agents\skills\ppt-doctor-tj"
Set-Location "$HOME\.agents\skills\ppt-doctor-tj"
python -m pip install -r requirements.txt
```

重新加载技能后，可以这样提问

> 用 `$ppt-doctor-tj` 把这篇论文做成一份 12 分钟的中文组会报告，采用蓝版。先列出各节和关键图表对应的页码。保留原图和出处，给曲线的关键位置加中文标注，每页写一段讲者备注。

> 用 `$ppt-doctor-tj` 参照我上传的答辩稿，只补两页。第一页对照试验和模拟结果，第二页放大偏差最大的区间。沿用原母版和页码，单独交付这两页。

原仓库名为 `ppt-doctor`。旧安装可继续用原调用名，新安装使用 `$ppt-doctor-tj`。如果你在旧目录中更新到新版，请一并将技能文件夹改名为 `ppt-doctor-tj`。

**直接运行示例**　在仓库根目录安装依赖后执行。每个生成命令使用新的文件名，红蓝各生成一份八页演示。

```powershell
python -B scripts/smoke_example.py blue example-blue.pptx
python -B scripts/smoke_example.py red example-red.pptx
python -B scripts/render_and_qa.py example-blue.pptx review-blue --theme blue --width 1920 --overview
python -B scripts/render_and_qa.py example-red.pptx review-red --theme red --width 1920 --overview
```

查看输出目录中的 `overview.png`、逐页 PNG 和 `qa.json`。只复核改动页时可加 `--pages 3 5`。脚本负责生成示例、绘图与检查，具体研究内容由使用者或调用技能的助手组织。

## 运行条件

- 推荐 Windows、Python 3.10+ 和桌面版 Microsoft PowerPoint。实机渲染需要 PowerPoint 与 pywin32。
- 准备微软雅黑、Times New Roman 以及模板用到的黑体、楷体和华文新魏。STIX 随 Matplotlib 提供。仓库不分发字体。
- 公式支持本地 TeX、MathJax 与 Matplotlib MathText。可用 `python -B scripts/latex_math.py --probe` 检查可用后端。TeX 路线需另装 PyMuPDF、TeX 发行版及相应数学字体包。示例可直接用 MathText 运行。
- 本地脚本无需配置在线模型密钥。调用助手时，请自行确认材料的使用权限与保密要求。

## 选择组件

| 工作 | 入口 |
| --- | --- |
| 沿用母版、封面、动态目录与章节页 | [模板和调用示例](references/template-spec.md) |
| 组织研究证据、规划讲述顺序 | [场合与结构](references/nsfc-phd-blueprint.md) · [版式组合](references/engineering-slide-patterns.md) |
| 编辑文字、表格和带绑定连接线的技术路线 | [组件用法](references/visual-components.md) · [完整示例](scripts/smoke_example.py) |
| 绘制连续曲线与机理图 | [绘图规范](references/scientific-figures.md) · [Matplotlib 引擎](scripts/sci_figure.py) |
| 复核投影效果、标点、图片比例与公式 | [检查清单](references/anti-patterns.md) · [渲染脚本](scripts/render_and_qa.py) |

默认公式和科研图采用转曲 SVG 与高清透明 PNG。它们在 PPT 中以整体对象显示，公式源保留在替代文本，科研图可由源码重新生成。需要逐项编辑公式时，可选用 Office Math。

## 使用许可

本项目以 [PolyForm Noncommercial 1.0.0](LICENSE) 公开源码。允许在许可范围内使用、修改和再分发。转发时请附许可证全文或[官方链接](https://polyformproject.org/licenses/noncommercial/1.0.0)，并保留适用的声明。教育机构和公共科研机构的使用按许可中的专门条款处理。超出许可范围的商业用途须另获授权。

这是个人维护的项目。同济大学及学院名称、校徽等标识的权利归相应权利人所有，项目许可不授予商标使用权，也不表示学校或学院对本项目背书。第三方依赖遵循各自许可。

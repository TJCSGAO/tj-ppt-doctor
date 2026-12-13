# ppt-doctor

用同济大学土木工程红、蓝两套 PowerPoint 模板制作中文科研演示。适用于国自然上会、博士答辩、开题、工程讲座与论文精读。

| 蓝版 · 机理图与公式 | 红版 · 局部放大与结果对照 |
| --- | --- |
| [![蓝版公式页](docs/blue.png)](docs/blue.png) | [![红版曲线页](docs/red.png)](docs/red.png) |

上图由本仓库示例脚本生成，经桌面版 PowerPoint 导出。循环响应曲线及表格使用教学示意数据，不能作为试验结果引用。

## 从这里开始

**作为 Skill 使用**　把仓库根目录放在支持 `SKILL.md` 的客户端技能目录下，保留文件夹名 `ppt-doctor`。以 Codex 为例，可在 PowerShell 中运行

```powershell
git clone https://github.com/TJCSGAO/ppt-doctor.git "$HOME\.agents\skills\ppt-doctor"
Set-Location "$HOME\.agents\skills\ppt-doctor"
python -m pip install -r requirements.txt
```

重新加载技能后，可以这样提问

> 用 $ppt-doctor 把我提供的论文整理成一份 12 分钟的中文博士生组会报告，采用蓝版。先列出各节和关键图表对应的页码，再制作 PPT。实验数据只用原文，保留出处，给每页写讲者备注。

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

# TJ PPT Doctor · 中文科研 PPT 与工科答辩

**从一句选题到一套可编辑的 PowerPoint。** 给 Codex 一个题目、一篇论文，或几页你已经改好的 PPT，`$tj-ppt-doctor` 会先规划每页要讲的问题、证据和配图，再按同济红蓝模板或你的原稿制作。适用于国家自然科学基金（NSFC）上会、博士答辩、开题、组会文献精读和工程技术讲座。

*A Codex skill for academic PowerPoint presentations. Plan the talk, connect evidence to claims, and review the rendered slides. For NSFC proposals, PhD defenses and journal clubs.*

[安装](#安装) · [一句话试用](#一句话试用) · [运行示例](#运行示例) · [组件索引](#组件索引) · [非商业许可](#使用许可)

> 用 `$tj-ppt-doctor` 蓝版做一份《光伏组件积尘引起的发电损失与清洁策略》的 10 页国自然申请 PPT，图文并茂。

## 一张图能让评委看出什么

**三条曲线都达到 72 kN，卸载后还差多少？** 在左图沿零剪力线读数，参考环的残余滑移是 1.48 mm，固定参数模型为 1.11 mm，逐圈更新模型为 1.41 mm。再看右图，割线、环面积和局部切线分别对应三种不同的力学量。

| 红版 · 从整圈滞回曲线放大到过零点 | 蓝版 · 把图中位置对应到公式 |
| --- | --- |
| [![红版全环、局部放大与残余滑移对照](docs/red.png)](docs/red.png) | [![蓝版割线刚度、单圈耗能与卸载切线](docs/blue.png)](docs/blue.png) |

两页均由[同一份示例脚本](scripts/smoke_example.py)生成，经桌面版 PowerPoint 导出。**数值来自演示函数，仅用于讲解读图方法。** 点击图片可看大图。

<details>
<summary>再看一页 · 试验分组、参数标定与独立验证如何连起来</summary>

[![技术路线图。标定组识别参数，留出组提供独立验证，反馈仅返回标定环节](docs/route.png)](docs/route.png)

蓝版第 4 页。实线表示试验信息的传递方向，虚线表示标定组内部的调整过程。节点和连接器是 PowerPoint 原生对象，拖动节点时连线跟随端点。

</details>

## 在 PowerPoint 里继续改稿

- **移动小标题**　蓝版用红色圆点引出分题，蓝色菱形引出导览句，重点词用正红。符号属于文字段落，拖动文本框或换行时会跟随文字。
- **核对出处**　短引按 `[1]`、`[2]` 编号，靠底排成黑色小字，给右下页码留出空位。
- **准备口头说明**　试验条件、适用范围、公式口径和待补材料写入演讲者备注。图表中的单位和“机理示意”等必要标识仍保留在画面上。

## 一句话试用

| 手头的材料 | 直接发给 Codex |
| --- | --- |
| 一个题目 | 用 `$tj-ppt-doctor` 围绕《城市热岛效应与绿地降温》做 10 页红版专题讲座，用公开图表解释成因、观测方法和适用条件。 |
| 一篇论文 | 用 `$tj-ppt-doctor` 把附件论文做成 12 分钟蓝版组会精读。保留原图和图号，用中文指出关键拐点，另给章节与页码对照。 |
| 一份手改稿 | 用 `$tj-ppt-doctor` 沿用附件母版，只补两页。第一页对照试验与模拟，第二页放大偏差最大的区间，单独交付。 |

**只有题目时**，先分配每页的论点、依据、主图和版式。需要公开数据时由助手检索原始出处。拟研究曲线标注“机理示意”，申请人尚未提供的论文、项目和实绩留待补充。

**已经有论文或母版时**，按原作者章节逐项核对图表、公式和结论。已有演示优先看最新手改页。原图按比例放置，中文标注单独可编辑，出处可放在图题或备注里。

## 安装

在 Windows 上准备 Git 和 Python 3.10+。首次安装，在 PowerShell 中运行

```powershell
$skill = Join-Path $HOME '.agents\skills\tj-ppt-doctor'
git clone https://github.com/TJCSGAO/tj-ppt-doctor.git "$skill"
python -m pip install -r "$skill\requirements.txt"
```

在 Codex 中输入 `$tj-ppt-doctor` 选用技能。如果列表尚未刷新，重启 Codex。安装后可在仓库目录用 `git pull --ff-only` 更新。

<details>
<summary>从旧版升级，或用 Windows 目录联接维护一份源码</summary>

旧仓库 `ppt-doctor-tj` 的用户可先在原克隆目录执行 `git status`，确认本地修改已保存，再更新远端并拉取。

```powershell
git remote set-url origin https://github.com/TJCSGAO/tj-ppt-doctor.git
git pull --ff-only
```

若直接克隆在技能目录内，将旧文件夹改名为 `tj-ppt-doctor`，与新版 `SKILL.md` 的名称一致。已有单独维护的克隆时，也可以进入仓库根目录，向空闲的技能路径创建目录联接。

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.agents\skills" | Out-Null
New-Item -ItemType Junction -Path "$HOME\.agents\skills\tj-ppt-doctor" -Target (Get-Location).Path
```

直接克隆和目录联接二选一。联接指向源码，更新源码后无需再次复制。

</details>

## 运行示例

在仓库根目录执行。前两条命令生成两份八页演示，请使用尚未占用的输出文件名。后两条通过 Windows 桌面版 PowerPoint 渲染。

```powershell
python -B scripts/smoke_example.py blue example-blue.pptx
python -B scripts/smoke_example.py red example-red.pptx
python -B scripts/render_and_qa.py example-blue.pptx review-blue --theme blue --width 1920 --overview
python -B scripts/render_and_qa.py example-red.pptx review-red --theme red --width 1920 --overview
```

查看输出目录中的 `overview.png`、逐页 PNG 和 `qa.json`。局部修改时加 `--pages 3 5`，只重绘指定页。自动检查会提示部分越界、标点和图像比例问题，也会检查本项目生成的分题符号、文献字体与页脚位置。图文对应、公式可读性和数据含义仍需看实际放映画面。

- **排版环境**　建议准备微软雅黑、Times New Roman、黑体、楷体及华文新魏。STIX 随 Matplotlib 提供。仓库不分发字体。
- **数学排版**　用 `python -B scripts/latex_math.py --probe` 检查本地后端。示例可用 Matplotlib MathText，另支持 MathJax 和 TeX。TeX 路线需 PyMuPDF、TeX 发行版与数学字体包。
- **使用边界**　分镜、资料检索和内容组织由调用技能的助手完成。脚本负责绘图、组装与检查。运行本地示例无需模型密钥。未发表研究、内部报告和个人资料请留在独立工作目录。公开演示或提交代码前，另查图源许可、讲者备注、替代文本及文件元数据。

## 组件索引

| 任务 | 实现与入口 |
| --- | --- |
| 规划页序、证据与版面节奏 | [分镜策划](references/storyboard-director.md) · [版式重复检查](scripts/storyboard.py) · [场景选择](references/nsfc-phd-blueprint.md) |
| 沿用封面、动态目录与章节页 | [模板调用](references/template-spec.md) · [示例页设计](STYLE_DIAGNOSIS.md) |
| 编排中文标注、三线表与技术路线 | [视觉组件](references/visual-components.md) · [原生绑定连接器](scripts/route_diagram.py) |
| 设置主次刻度、曲线分层填色与引线标注 | [科研绘图规范](references/scientific-figures.md) · [绘图脚本](scripts/sci_figure.py) |
| 排版分式、积分、矩阵与分段函数 | [LaTeX 公式](scripts/latex_math.py) · [原生 Office Math](scripts/office_math.py) |
| 出片前检查 | [检查清单](references/anti-patterns.md) · [实机渲染脚本](scripts/render_and_qa.py) |

正文、表格和技术路线可以直接在 PowerPoint 中编辑。默认公式和自绘科研图以转曲 SVG 嵌入，并附 600 dpi 透明 PNG 备用。两者按整图编辑，公式的 LaTeX 源码保存在替代文本中，科研图由脚本改参重绘。若需在 PowerPoint 中逐项修改公式，请明确指定原生 Office Math。

## 使用许可

本项目以 [PolyForm Noncommercial 1.0.0](LICENSE) 公开源码。允许在许可范围内使用、修改和再分发。转发时请附许可证全文或[官方链接](https://polyformproject.org/licenses/noncommercial/1.0.0)，并保留适用的声明。教育机构和公共科研机构的使用按许可中的专门条款处理。超出许可范围的商业用途须另获授权。

这是个人维护的项目。同济大学及学院名称、校徽等标识的权利归相应权利人所有，项目许可不授予商标使用权，也不表示学校或学院对本项目背书。第三方依赖遵循各自许可。

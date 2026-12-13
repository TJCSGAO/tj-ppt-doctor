# 原型与制作入口

在技能根目录运行。Python 3.10+，lxml、Pillow。矢量公式默认用 PyMuPDF，TeX 不可用时可用 Matplotlib 3.10.x（已测 3.10.3，内部排版接口升级须重跑双风格样张）。原生图表另需 openpyxl，实机渲染需 Windows、PowerPoint 和 pywin32。脚本路径加入 `sys.path` 后使用下列接口。输出路径须为新文件。

```python
from build_deck_base import Deck
d = Deck('blue', manual=True)
d.page('组合梁的界面传力','cover',byline='研究对象  组合梁\n研究方法  推出试验\n汇报专题  界面传力\n汇报时间  2026 年')
d.outline(['研究问题','试验方法','结果分析','研究结论'])
s = d.page('1. 研究问题', note='先定位钢梁与混凝土板，再说明相对滑移。')
s.heading('钢梁与混凝土板的相对滑移',(36,92,560,32))
# 用 visual-components.md 中的组件补充证据
d.page(role='closing')
d.save('preview.pptx')
```

| 原型 | 蓝版 | 红版 |
|---|---|---|
| `cover` | S1，身份区按四段填 | S1，单位、日期分行 |
| `outline(items, active=None)` | S2，3–6 项。按原横线间距删减，保留圆号尺寸和横向起点，余行纵向居中 | S2，4–5 项。指定从 1 起算的当前项时恢复 S3、S6、S7 的目录明暗 |
| `section` | S3 短题或 S5 `section_long`，传 `number` | 使用带当前项的 `outline` 保持全目录 |
| `body` | S4，L12 继承校徽和线 | S4 分项或 S5 `gallery` 图带。红版 L1 还需要页级标识与红线 |
| `closing` | S6 两段白字 | S8 华文新魏 |

**正文有两种起点。** 默认保留页眉系统，自由组合正文。传 `keep_body=True` 可填原型如 `s.fill_slot('subtitle1',text)`、`s.fill_image('fig1',path,alt)`。单个图位按原比例放置。原图带数量或图名长度变化时，整带调用 `s.figure_band([(path1,caption1),(path2,caption2)],weights=[3,2])`，按内容重排并清除未用图位。也可传任意 `rect` 自定范围。使用前以 `inspect_template.py blue` 或 `red` 核对 slot 名及原段落。旧稿续页先取指定文件的页、版式、主题和关联图。两套内置原型只服务新稿。

画布 960 × 540 pt。题名在原起笔和基线上向右扩展，蓝校徽从约 853 pt、红联合标识从约 609 pt 开始。正文避开蓝线约 67 pt 和红线约 77 pt。遇过长标题检查实际换行。正文右下默认显示原生页码，封面、目录、章页和封底不显示。`first` 设置整份演示的起始页号，默认 1。已有页码的续稿可传 `None` 避免重复。`manual=True` 在工作稿关闭原稿录制的自动翻页，保留视觉切换。

```text
python -B scripts/smoke_example.py blue example.pptx
python -B scripts/render_and_qa.py example.pptx review --theme blue --width 1920 --overview
```

替换配色名可测试红版。每份稿独用渲染目录。修改后追加 `--pages 4 5` 重绘指定页，页序变化时重验受影响范围。图片与报告分开看。

V3 保留母版及题栏基线，蓝版正文默认深蓝 28.6 pt，`colors['title']` 可随指定稿调整。使用 `chapters` 时标题自动为导航让位。外文稿渲染增加 `--paper`，检查每个原图对象的引导标记。部分重绘合并后复查 `qa.json` 的实际行首、行尾与连续通栏告警。

# Architecture Design Workflow

调用 `$architecture-design-workflow`，提供项目目录和眼下要解决的设计或图面问题。有任务书、场地图或已有方案时一并提供。从 [SKILL.md](SKILL.md) 接续，影响当前设计的条件记在已有简报里，需要时用[简短项目记录](assets/PROJECT.template.md)。

## 第一次试用

在本 Skill 目录运行这条命令。离线检索使用 Python 3.10+。

    python -X utf8 scripts/resources.py design --mode lexical --limit 3 --query "博物馆入口与湖岸高差"

打开结果里的来源，找到能回答问题的完整图纸。把读到的做法试进手头方案，再看图决定是否采用。

| 手头的工作 | 可以先试什么 |
| --- | --- |
| 推方案 | 对照案例总图和平剖，画一段从城市道路经入口到湖岸的连续剖面，比较两种入口落位的高差、路径和视线。 |
| 画图 | 找同阶段的完整平剖，观察剖切、投影和标高的层级。用自己的模型出一张代表剖面，核对楼梯、洞口和上下层关系。 |
| 排版 | 打开一套作品集或展板的完整图页，看图组顺序和主图尺寸。用自己项目的真实图件在实际纸幅试排一页，导出后看整页与最密的局部。 |

留原图出处、采用的做法及实际试作结果即可。检索与本地排版案例的接入见[资源接入](references/resources.md)。项目需要维护修订谱系或记录暂停时，再读[阶段与版本](references/stages.md)。

## 按需试算或建模

想了解几何与面积工具，可以用随附的小办公楼样例跑一次。几何计算另需 Shapely 2.1+。将报告路径改为自己的工作目录，正式使用时换成项目实际数据。

    python -X utf8 scripts/design_check.py shell assets/office-study.json --report office-shell.json
    python -X utf8 scripts/design_check.py layout assets/office-study.json --mode accept --report office-area.json

布局迭代可用 `--mode explore`。涉及地形或到达路径时，可另试 `site`。

    python -X utf8 scripts/design_check.py site assets/site-study.json --report site-study-report.json

需要把样例转为可编辑草模时，可以在 Blender 中生成网格集合。

    blender --background --python-exit-code 2 --python scripts/blender_shell.py -- office-shell.json office.blend

用实际模型比对视点和自然光，见[视觉实验](references/visual-studies.md)。

## 验证与维护

    python -m unittest discover -s scripts -p "test_*.py"
    blender --background --python-exit-code 2 --python scripts/smoke_blender.py

几何测试需要 Shapely 2.1+，可选的 PDF 和接触图检查需要 PyMuPDF 与 Pillow。Blender 命令验证后台能否生成样例。设计与出图复核仍需查看实际模型和完整图页，见[图纸、模型与交付复核](references/verification.md)。

[真实项目使用回顾](references/practice-audit.md) · [变更记录](CHANGELOG.md)

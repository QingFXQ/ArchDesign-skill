# 查找与使用设计资源

从当前设计问题出发，先看用户已提供的参考、项目资料和已有案例。需要补充时，优先找建筑师、馆方、学校、档案馆或正式出版物发布的完整图纸与作品集。打开命中案例的原页，核图名、比例、页序和出处。先挑能回答当前问题的一张总图、平剖或作品集全页，读出具体做法。

## 本机资源

Skill 自带案例索引和方法资料；外部案例库、工程资料、Revit 资源库及排版案例目录按需在本机登记。默认配置文件为 `$CODEX_HOME/architecture-resources.json`；未设置 `CODEX_HOME` 时为 `~/.codex/architecture-resources.json`。可选字段为 `workflow_repo`、`design_case_root`、`layout_catalog`、`engineering_catalog`、`revit_database`。路径可以是绝对路径；相对路径按配置文件所在目录解析。不要把凭据、浏览器令牌或私人工程放进公共 Skill。

需要确认资源位置时，可运行 `python -X utf8 scripts/resources.py status`。它检查配置路径是否存在。实际能否使用，打开所需图纸或查询一次即可验证。

## 按问题检索

以下命令从 Skill 根目录运行。查询词和示例中的 Revit 年份按项目替换。

| 问题 | 示例 | 检索后 |
| --- | --- | --- |
| 场地高差、中庭、楼梯、体量或功能关系 | `python -X utf8 scripts/resources.py design --query "博物馆入口与湖岸高差" --mode lexical --limit 3` | 根据结果打开原案例图纸，确认空间和场地关系；选一个做法试入当前平剖或草模。 |
| Revit 或 CAD 操作方法 | `python -X utf8 scripts/resources.py engineering --query "门切不开墙" --software revit` | 阅读实际命中的操作卡与例子，再在当前项目用代表对象验证。未配置外部工程库时，入口检索 Skill 内的参考文档。 |
| Revit 族或项目资源 | `python -X utf8 scripts/resources.py revit --query "窗" --asset-kind family --revit 2021` | 使用当前宿主的实际年份；选中后再查看类型信息，并在宿主里验证。RFT 是族样板，不是可直接载入的族。 |
| 展板构图与图面关系 | `python -X utf8 scripts/cases.py --query "竖向 景观 爆炸"` | 查看案例目录可用的整页图像，用当前项目的真实图件按实际纸幅试排。 |

排版目录依次取 `--catalog`、环境变量 `ARCH_LAYOUT_CATALOG`、本机配置的 `layout_catalog` 和[随附排版案例索引](../assets/knowledge/layout-cases/README.md)。随附索引返回来源入口和构图笔记。配置本地图像目录后，可加 `--contact layout-review.jpg` 保存整图对照。先看主图位置和图组对应，再打开原图核比例、标注、细节与展板完整性。

`design` 的 `auto` 优先用语义检索，语义后端运行失败时尝试词检索。默认模式返回空结果时，换一组关键词或手动查类型、场地与策略标签。无需语义服务时直接用 `lexical`。更多用法见[案例检索](RAG.md)。

工程和 Revit 查询复用配置指向的现有工具。选中构件后，按原工具提供的参数查看类型、复制工作副本，再核对宿主、尺寸及图纸显示。外部资源暂时用不了时，可以用原项目图纸和随附参考继续做设计。

## 核对与保存图面

可取得的整页图放进已有本地库或项目参考目录，保留原清晰度、比例、页序和出处。暂缺文件时留下原始页面链接及页码。每个案例记下哪张图、什么做法、在什么条件下有用。仅有实景照片时，按画面可见信息读；未标注的尺寸和隐藏构造回图纸核对。公开库可留出处和原创解读，分享原图按原发布方授权。

本地库缺相关原图时再找公开出处或用户可访问的原件。扩充案例库的写法见[案例库说明](../assets/knowledge/architecture-case-rag/README.md)。

公共 Skill 只承载原创方法、脚本、合成样例及带出处的案例说明和图纸链接。私有图像、账号资料、RVT/RFA 和本机数据库留在本地资源目录。跨机器使用时按实际位置配置，并重新确认当前环境能读取与检索。

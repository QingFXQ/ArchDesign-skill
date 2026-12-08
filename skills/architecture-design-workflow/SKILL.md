---
name: architecture-design-workflow
description: 从优秀建筑案例的完整图纸和作品集出发，提取可用于当前项目的设计、制图和排版做法。在可编辑模型、平立剖、效果表现和展板中试用、对比和深化，交付 PDF 与源文件。
---

# 建筑设计、制图与排版

从用户当前要解决的设计或图面问题开始。有现成方案就接着做。优先查用户参考和本地案例库，缺合适图面再找建筑师、馆方、档案或其他可靠的公开来源。

## 从原图到当前项目

1. 找能回答问题的完整总图、平剖、图纸原页或作品集。打开原图，读比例、高差、空间和图页层级。图片和文字能支持什么判断，就用到什么程度。
2. 在现有案例库或项目参考目录留下原图或原始链接、作品与出处、值得学习的做法及其适用条件。图纸与文字放在能一起找到的地方。参考资料的获取和保存见[资源接入](references/resources.md)。
3. 在当前项目真正试一次。由执行者自主选用建模、雕刻与联动脚本生成可编辑草模和代表图，不要求用户手动起草体量；看图决定采用、调整或舍弃，已确认的设计决定保持受控。

| 当前工作 | 看什么、试什么 |
| --- | --- |
| 找灵感、推方案与自主造型 | 用案例的总图与平剖读清空间、结构、光线和路线。按形态需要组合非正交挤出、多截面放样、扫掠、覆土壳体、自由屋面与建筑级雕刻，比较同条件白模和人眼视图。见[建筑创作](references/methods/concept-design/design-studio.md)、[案例转译](references/methods/concept-design/precedent-transfer.md)、[方案评审](references/spatial-review.md)和[自由形态与雕刻](references/freeform-geometry.md)。 |
| 参考图建模与局部改形 | 放置正交/透视参考平面或直接由前/侧剪影生成基础体量，用 2D 草图反投影与冻结掩码执行局部修改，并以固定机位剪影与双基线复核。见[参考图驱动与局部编辑](references/reference-driven-modeling.md)。 |
| 画总平、平立剖、构件联动与出效果 | 找同阶段、同类图纸，先做代表图再扩展整套。屋面肋架、网格壳、随屋面自动伸缩支承柱与幕墙分格优先用 Geometry Nodes 联动；批量应用轻量化程序材质、配景实例与 AI 辅助通道。见[原生制作](references/production.md)、[真实模型表现](references/visual-studies.md)和[建筑表现自动化](references/arch-viz-automation.md)。 |
| 排图册、展板和作品集 | 看整页和整套，读主图占位、图组关系、视线顺序、字线层级与留白。用本项目的真实图件按实际纸幅试排，导出后逐页看。见[排版](references/presentation.md)和[可编辑交付](references/editable-delivery.md)。 |

## 几句现行条件

任务书、场地、用户或教师要求读一遍。沿用项目已有记录，只写影响当前设计或出图的内容。新要求按日期覆盖同一事项；适用规范按项目所在地和现行条文独立核对。层数、层高、总高、基底、空间数量、柱网和比例等按方案推敲，约束来自现行任务要求、已确认的冻结项和适用规范。面积按项目区间含端点核查，分清总建面、功能区建面、净面积、楼板、挑空、基底与室外面积。

收到根本性反馈，先回看旧条件是否限制了建筑，接着试新方案。记录更新后同步实际用到该条件的模型、参数、校验与出图。测量、面积口径和关键假设写到足以接续。多项连续 Blender 操作优先合并为单次 JSON 批处理脚本执行，大块几何与清单保存在文件中，对话仅保留关键摘要与变更路径。用户让先收集意见时先整理；工作获授权后连续推进。见[阶段与项目条件](references/stages.md)。

## 需要时打开

- [Blender 自由形态、雕刻与构件联动](references/freeform-geometry.md)与[参考图驱动与局部编辑](references/reference-driven-modeling.md)。
- [建筑表现自动化与 AI 控制通道](references/arch-viz-automation.md)与[构造与几何质量检查](references/structural-construction-qa.md)。
- [几何与面积](references/geometry-area.md)、[场地专项](references/site-terrain.md)、[规范自查](references/methods/building-code-check/guide.md)和[专业资料](references/library.md)。
- [工作流程](references/process/PIPELINE_WORKFLOW.md)、[工具入口](references/TOOLS.md)和[检查方法](references/verification.md)。项目采用版本、产物或故障记录工具时，从[项目状态](references/project-state.md)和[反馈](references/process/FEEDBACK_WORKFLOW.md)接续。
- 评图成果按读者需要组织图面和短说明。技术依据、计算和待核事项按需要留在工作资料中。交付看整页、打印局部和平剖与模型的对应关系。案例用法与已验证经验可写回[知识库](references/knowledge/README.md)。

# 项目条件、设计阶段与版本

## 更新现行条件

沿用已有项目记录。只写会改变设计、模型或图纸的要求，每项留下当前结论、日期和必要依据。同一事项收到新要求时更新原条目。容易误读的数字附任务书页、条文、原图或确认来源。项目意见按意思概括。需要时用[简短模板](../assets/PROJECT.template.md)。

例如新批注改变总建面区间，就更新现行条目，并核对还会调用旧值的建模参数、检查配置和出图。任务书原文与历史方案各自保留。上一版的层数、层高、柱网和空间数量随本轮设计推敲，适用规范和已明确冻结的事项以实际依据为准。

## 连续推进设计

从当前图纸或模型接着做。课程一草常用实尺草模和关键平剖讨论体量、空间、场地与容量。二草重点落实使用净尺度、结构、开口、竖向和材料。后续按项目实际需求深化构造与交付。

已授权的草模、试深化、制图、排版和调整可以连续推进。需要用户决定主要取舍时，用同尺度平剖、同机位模型或实际图页把差异讲清，只在现有记录更新决定。用户明确暂停时记录原因。对仍有价值的历史方案，保留能恢复对照的模型、关键图纸和面积口径。评图见[建筑创作与评审](spatial-review.md)。

## 按需使用版本索引

项目已有或确需独立索引时，可以用 `project_state.py` 记录改动和版本来源。以下命令从 Skill 目录运行，示例中的索引与图纸路径按项目替换。

    python scripts/project_state.py design-state.json init concept develop detail
    python scripts/project_state.py design-state.json record concept --note "首轮剖面方案" --artifact concept/V1/section.pdf
    python scripts/project_state.py design-state.json record develop --note "试排主入口与上层平台"
    python scripts/project_state.py design-state.json check

普通 `record` 可以跨阶段，也可用 `--source concept/V1` 从历史版本试改。索引分别记当前时间线的 `parent` 和实际采用的 `source`。项目明确要求跨阶段或采用较早版本前有签认时，再使用 `record --require-approval`，并按实际决定填写 `--approved-by`、`--basis`。

明确暂停的项目用 `pause --note ...` 记录原因。收到恢复指示后用 `resume --note ... --approved-by ... --basis ...`，写明谁决定及依据。脚本只记录索引。单独保存需要复查的模型和图纸，`--artifact` 用于各版本独有的输出，共用底图写在现有项目记录里。

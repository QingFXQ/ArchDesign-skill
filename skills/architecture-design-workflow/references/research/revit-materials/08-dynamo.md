# Dynamo：把明确规则交给脚本

## 适用场景

Dynamo 适合重复、规则明确且结果能在 Revit 中核对的工作，例如批量填写 Mark 或其他参数、统一图纸名称、按当前视图查找未标注对象，以及汇总已选线段长度。Autodesk 随 Revit 提供的示例图形包含这些图纸与模型检查工作流，可先运行或研究示例，再判断是否适合当前项目。[S1][S2]

脚本负责执行已确定的规则；空间布局、材料选择、剖面表达和图面构图仍由设计者判断。

## 快速判断

- 规则与作用范围说得清楚吗？
- 输入和预期结果能在当前模型中检查吗？
- 发现误改时，有可用的恢复方式吗？

如果规则或范围还没确定，先整理模型和参数；如果任务只涉及少量对象，直接在 Revit 中操作通常更省事。这是工作选择建议，不是固定次数门槛。

## 适合尝试的图纸与模型工作

- 批量填写已经定义好的编号、前缀或备注。
- 统一图纸名称或筛出当前视图中未标注、未设关键字的对象。
- 统计选中线段长度、房间使用人数等已定义数据。
- 按清楚的输入规则创建重复视图或图纸的初始内容；生成后仍需检查视图范围、图纸关系和标注表现。

Autodesk 的示例图形展示了图纸名称统一、未标注对象筛选、线段长度统计和房间人数计算等用法。[S1][S2] 这些例子是可供学习和改编的起点，能否直接用于某个项目取决于模型、规则与所需依赖。

## 不适合交给脚本的工作

- 需要设计判断的空间组织、材料审美、剖面叙事和图面构图。
- 参数含义、类别或作用范围还没整理清楚的批量修改。
- 结果难以核验的几何生成或删除操作。
- 尚未了解来源与依赖的网上脚本或 package。

## 在 Dynamo Player 中运行

1. 打开目标 Revit 模型和适当视图，在 Player 中选择图形。
2. 如图形要求输入或选择对象，先确认输入值与对象范围，再运行。[S3]
3. 核对运行状态、结果数据和受影响对象；对几何或图纸工作，查看相关平面、立面、三维视图或图纸。
4. 若模型改动不对，可按 Autodesk 说明在 Revit 中使用 Undo。图形另行写出的文件应按各自的输出和恢复方式处理。图形开始运行后，Player 本身没有取消按钮；Autodesk 文档说明可切回 Revit 按 Esc 尝试中止。[S3]

首次使用或规则改动时，先在项目副本或少量对象上试跑。确认输入、实际影响范围和输出后，再用于完整模型。Player 的运行完成状态不代表设计或图纸已通过检查。

## 版本与依赖

Dynamo Player 使用当前 Revit 安装所带的 Dynamo 版本；不能假定它会自动切换到另行安装的较新版本。图形也可能依赖 Dynamo package、自定义节点、本地定义或外部文件。Player 的 Graph Dependencies 可查看缺失项与版本不匹配；安装依赖前应确认来源可信，并保持图形所需版本。[S3][S4]

## 来源

- [S1 Autodesk Help：About Creating Dynamo Graphs for Revit](https://help.autodesk.com/cloudhelp/2025/ENU/RevitDynamo/files/RevitDynamo_About_Creating_Dynamo_Graphs_for_Revit_html.html)（Revit 与 Player 示例图形）
- [S2 Autodesk Help：Dynamo Player](https://help.autodesk.com/cloudhelp/2026/ENU/RevitDynamo/files/RevitDynamo_Dynamo_Player_html.html)（Player 功能与示例图形）
- [S3 Autodesk Help：Play a Graph in Dynamo Player](https://help.autodesk.com/cloudhelp/2026/ENU/RevitDynamo/files/Dynamo_Player/RevitDynamo_Dynamo_Player_Play_a_Graph_in_Dynamo_Player_html.html)（运行版本、取消和 Undo）
- [S4 Autodesk Help：Graph Dependencies](https://help.autodesk.com/cloudhelp/2026/ENU/RevitDynamo/files/Dynamo_Player/RevitDynamo_Dynamo_Player_Graph_Dependencies_html.html)（package、本地定义、外部文件与版本状态）

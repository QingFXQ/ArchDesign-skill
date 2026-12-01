# Schedule：面积、门窗表、图例与数据驱动标注

## 适用场景

- 适用于房间面积表、门窗表、家具/洁具表、材料表、图例与课程项目的交付核查。
- 明细表应是模型数据的读视图，不是最后一天复制粘贴的文字表。
- 先用表找模型错误，再将表作为图纸上的正式信息。

## 核心原则

1. 先确认对象类别与参数，才开始建表。
2. 一张表只回答一个问题：数量、面积、编号、规格或 QA。
3. 门窗表依赖正确 Door/Window 类别与实例；不能由普通模型替代。[S1]
4. 表中的计算结果必须回到模型抽查，不把显示结果当成事实。
5. 当多个视图和图纸共享表时，保持字段和格式简单稳定。

## 房间面积表

- 房间面积表的前提是房间边界闭合、标高正确、Room 已放置。
- 墙、楼板开口、分隔线与 Room Bounding 设置会影响面积；先解决边界再修表。
- 常用字段有 Number、Name、Level 和 Area，按本次交付需要取舍。
- 用 Sorting/Grouping 按楼层或功能分组；合计只在需要汇总时显示。
- 面积单位、舍入和显示格式应在表内或项目单位中明确，避免不同图纸不一致。
- 用房间明细表查找未放置、未封闭或冗余的房间，回到有房间位置的相关平面检查边界。

## 门窗表

- Door Schedule 常用字段：Mark、Type Mark、Family and Type、Width、Height、Level、From Room、To Room、Comments。
- Window Schedule 常用字段：Mark、Type Mark、Family and Type、Width、Height、Sill Height、Level、Comments。
- 用实例 Mark 作为每樘编号，用 Type Mark/Family and Type 表示型号；不要把二者混为一谈。
- 窗宽高是类型还是实例取决于族设计；表格字段应反映真实参数归属。[S2]
- 同一门型多樘时，按需要选择逐实例列出或按类型汇总；不要为了好看牺牲编号可追踪性。
- 明细表和 Tag 都读取模型对象的参数，先建表还是先放 Tag 没有先后要求。若两者引用同一参数，修改模型参数后都反映该值；用它们互相抽查编号与规格。[S10]
- Tag 只标识视图中被标注的对象，不代表对象已纳入明细表；仍要核对明细表类别、筛选条件和模型实例。

## 计算字段和条件格式

- Calculated Value 用公式或百分比从字段计算报告值；字段属于该明细表，不会自动成为可在别处复用的类别参数。[S6]
- Combine Parameters 只把多个参数拼成一个只读显示字段，适合呈现“宽 × 高”等组合信息；不能用于筛选或排序/分组，也不会成为可复用参数。[S7]
- 需要数值计算、统计或后续筛选排序时，保留原始数值字段；只需合并显示时再用 Combine Parameters。计算前确认单位、公式和空值行为。
- Conditional Formatting 可按条件给明细表单元格加背景色，适合提示异常值。若要在图纸上打印这些颜色，需启用相应的“在图纸上显示条件格式”选项。[S8]
- 条件格式应服务于审核，而非做彩色装饰；为异常设置清楚且可解释的规则。

## 房间配色与视图过滤

- Room Color Scheme 按房间参数或数值范围为平面图、剖面图中的房间着色，可配色彩填充图例；它是空间分类/表达工具。[S9]
- View Filter 是视图级的元素显示控制，可按所选对象或类别/参数规则控制元素可见性与图形覆盖。两者用途不同：按房间用途或面积表达空间关系时用 Color Scheme；按元素条件控制可见性或图形覆盖时考虑 View Filter。[S11]
- Color Scheme 仅适用于已定义的房间、面积、空间、区域、管道或风管等相应类别；先核对视图类型、对象类别和可用参数。[S9]

## 明细表与标注

- 模型参数是数据源；Tag Label 与明细表字段分别读取适用的对象参数，不存在“先建标签才能建表”或相反的顺序依赖。要让二者一致，应配置为读取同一参数。[S10]
- 门窗标签可读取类别可用参数或适用的共享参数；确认族、标签和表字段引用的是同一个参数定义。[S2]
- 不要在标签里手打规格；那会在改族或改编号时与表脱节。
- 图例可放置代表类型，配合类型名称、尺寸或说明；它不是实时数量统计表。
- 某类对象若需要独立计数，必须以正确类别、共享设置和实例放置方式建模。[S3]

## 方法步骤

1. 先在模型选中典型对象，核对类别、类型/实例参数和宿主。
2. 新建最小字段表，只显示身份和尺寸。
3. 将表按楼层、房间或类型排序，观察是否有异常空值、重复编号或漏项。
4. 修模型/参数，而不是用表格文字掩盖问题。
5. 增加需要的计算、筛选、分组和格式。
6. 按图纸需要放置 Tag；检查图面编号与表格是否引用同一参数且显示一致。
7. 在图纸上放置正式表，预览 PDF 检查列宽、换行和分页。

## 优点

- 表能反向暴露对象类别错误、未编号实例和房间边界问题。
- 正确参数化后，改模型会同步更新数量、尺寸和标签。
- 门窗表可快速检查数量、规格与编号；对应墙洞和立面仍需看图。

## 风险与坑

- 已加载但未放置的族不一定出现在常规明细表；明细通常统计项目中的实例。[S4]
- 族内 Array 的视觉数量可能不能直接作为内部子件数量出表，须实测共享/类别行为。[S3]
- 同一字段在类型和实例上各有一个时，容易出现看似相同但不一致的数据。
- 用普通文字替换 Tag、用 Generic Model 替换门窗，都会切断数据链。
- 合并单元格、过多隐藏字段和手工改表格式会降低后续维护性。

## 不适用情况

- 仅表现概念且无编号/数量要求的单张图，不必先投入完整表格体系。
- 无法保证模型边界和类别正确时，面积表和工程量表不应被用作正式依据。

## 课程作业建议

- 按任务书与图纸表达需要选择房间、门窗或材料等明细表，不预设每个项目都必须交付相同的表格组合。
- 对需要编号的对象尽早建立一致的编号规则，减少交付前补录和冲突。
- 抽查有代表性的记录，回到平面/立面核对实体、楼层、参数和标签；对空值、重复编号或异常面积按项目规则处理。
- 最终 PDF 中检查明细表是否完整，标题、单位、列宽与分页是否可读。

## 来源

- [S1 Autodesk Help：Load Families](https://help.autodesk.com/view/RVT/2025/ENU/?guid=GUID-2A6C26DE-63D7-48E8-A986-CAB6C362049A)
- [S2 Autodesk Help：Family Editor Tools（Label、类型与参数）](https://help.autodesk.com/view/RVT/2026/ENU?guid=GUID-253B2300-35C2-4024-AB70-43E576CEA49C)
- [S3 Autodesk Help：About Scheduling Shared Components](https://help.autodesk.com/cloudhelp/2022/ENU/Revit-Model/files/GUID-47B43A68-AA39-4D6D-A833-613C1A29915B.htm)
- [S4 Autodesk Community：Create a schedule from families loaded into the project（高赞已解决讨论）](https://forums.autodesk.com/t5/revit-architecture-forum/create-a-schedule-from-families-loaded-into-the-project-but/td-p/12258803)
- [S6 Autodesk Help：Calculated Values](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-Model/files/GUID-44EC6734-D36B-4083-8FCD-833B166D6C0A.htm)
- [S7 Autodesk Help：Combine Parameters in a Schedule](https://help.autodesk.com/cloudhelp/2024/ENU/RevitLT-DocumentPresent/files/GUID-FB1AD8E6-86C1-422D-98F2-869A989C8EA2.htm)
- [S8 Autodesk Help：Specify Conditional Formatting for a Schedule](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-DocumentPresent/files/GUID-AA4D5759-AF09-466C-85A1-F0D1F8299584.htm)
- [S9 Autodesk Help：Color Schemes](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-4809E31D-8385-4EB9-89C2-B58D7FB25B00.htm)
- [S10 Autodesk Help：About Tag Labels](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-DocumentPresent/files/GUID-C524A9F5-B014-4917-AC1A-96EF56E224D5.htm)
- [S11 Autodesk Help：View Filters](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-145815E2-5699-40FE-A358-FFC739DB7C46.htm)

## 明细表检查清单

- 表类别、字段和筛选条件覆盖本次要表达的对象，且没有误排除关键实例。
- 编号、类型/实例参数归属、单位、舍入和异常值处理符合任务书与项目规则。
- 对代表性记录回查模型；Tag 与表引用同一参数时，抽查两处显示一致。
- 计算字段公式与单位正确；合并显示字段仅用于展示，不依赖它做数值计算或筛选排序。
- 条件格式表达明确的 QA 规则；若表格上图且需打印颜色，确认已启用图纸显示。
- 列宽、换行、分页、标题和单位在最终图纸/PDF中可读。
- 交付表由模型数据更新；修正异常时优先修复模型参数、对象类别或边界。

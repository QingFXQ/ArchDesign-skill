# Revit API 现场笔记

只读查询、批量写入或故障恢复时可参照这份笔记。连接参数、接口名称和输入格式以当前安装的 Revit、插件和工具说明为准。遇到与旧环境相同的症状，可看[Revit 2021 连接实测](../../revit-expert/references/revit-mcp-revit2021-validated.md)。

## 确认连接与活动模型

- 从插件设置和日志确认当前服务，再用实际工具执行一次轻量只读查询。回读活动文档路径、视图和本次操作依赖的标高或样本对象。只读响应能确认当前连接和目标文档。
- 无响应时检查 Revit 的连接开关、模态窗口和最新日志。在旧版插件中曾遇到功能区按钮无法被当时的界面自动化识别，以及异常退出后连接开关未恢复。仅在当前环境确实需要时，请使用者打开插件开关或处理该窗口。
- 有批量写入或删除时，确保活动模型由一个执行者写入，并先建立可回退的版本。在副本或少量代表对象上试做。把一次写入限定在能独立回滚的范围。

## 单位与结果回读

Revit API 的内部长度单位是英尺，米除以 `0.3048`，毫米除以 `304.8`。长度、面积及其他物理量可用对应的 `UnitUtils` 方法转换。工具封装的入参单位另查当前接口说明，先用尺寸已知的对象验证。[Autodesk 关于 Revit API 单位的说明](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-API/files/Revit_API_Developers_Guide/Introduction/Application_and_Document/Revit_API_Revit_API_Developers_Guide_Introduction_Application_and_Document_Units_html.html)

`NewRoom(Level, UV)` 的平面坐标也使用内部长度单位。新房间有 ID 但面积为零时，先独立回读位置和标高。项目坐标若以米给出，用毫米除数会让房间位置缩小千倍。位置正常再查相应阶段、计算高度和围合边界。写入已提交后，重新获取构件来核对 ID、位置、几何、面积或其他关联参数。[Autodesk 关于房间创建的说明](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/28262c8c-d18a-338c-eb17-f406438949d8.htm)

## 事务与故障处理

- 写入前确认是工具包装器还是当前代码管理事务，避免重复开启。旧版连接中，包装事务曾因待处理的警告窗口阻塞后续调用。自己管理事务时，确认 `Start()` 返回 `Started` 后再设置所需的失败处理选项，保留具体失败信息供排查。
- `SetForcedModalHandling(false)` 切换为非模态处理，`Commit()` 或 `RollBack()` 可能先返回 `Pending`。等待失败处理完成，再按最终事务状态决定后续操作。确认 `Committed` 后回读更新结果，确认 `RolledBack` 后检查原状态。 [Autodesk 关于事务状态的说明](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Basic_Interaction_with_Revit_Elements/Transactions/Revit_API_Revit_API_Developers_Guide_Basic_Interaction_with_Revit_Elements_Transactions_Transaction_Classes_html.html) · [启动事务与选项](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/1146fa87-127d-c432-0f51-79a5eb102031.htm) · [失败处理选项](https://help.autodesk.com/cloudhelp/2024/PTB/Revit-API/files/Revit_API_Developers_Guide/Basic_Interaction_with_Revit_Elements/Transactions/Revit_API_Revit_API_Developers_Guide_Basic_Interaction_with_Revit_Elements_Transactions_Failure_Handling_Options_html.html)
- 写入超时后暂停重复调用。只读探针恢复响应时，独立查询原操作涉及的对象，判断是否已生效。仍无响应时查界面、事务、队列和日志。保存提示仍有事务打开时，先确认该事务和失败处理已结束，再在正确的文档上保存和复查。需要关闭程序时先确认未保存的改动，优先正常退出。

## 按故障选择只读查询

| 症状 | 查询方式 |
| --- | --- |
| 房间边界查询过慢 | 先按楼层、区域或目标 ID 缩小范围，再调用 `GetBoundarySegments`。从小样观察当前模型的响应和宿主耗时，据此选择批次。 |
| 构件或图线结果异常 | 用 `FilteredElementCollector` 限定所需类别和范围。只检查实例时先用 `WhereElementIsNotElementType()`。线宽问题同时核对当前视图的样板、对象样式和过滤器。 |
| 怀疑墙体重复或遗漏 | 将同层相近端点作为查找线索，再对照实际底顶标高、类型、宿主及平剖。检查门窗、房间边界和标注依赖后再决定是否清理。 |
| 旧插件传入的中文名称异常 | 用少量已知文本检查往返编码。需要可靠定位时，先从活动模型查询并使用当前文档的 `ElementId`，或使用已验证的 UTF-8 文件传递输入。 |

按需要从[模型整理与故障处理](../guide.md)接着核对受影响的图纸和模型。

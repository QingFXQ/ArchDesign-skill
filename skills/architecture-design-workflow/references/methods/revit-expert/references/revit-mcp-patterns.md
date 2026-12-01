# Revit MCP 操作示例

本文记录的是一个历史 MCP 包装器快照；表中的工具名和 `transactionMode` 只在当前服务说明确认存在时才适用，不代表当前 Revit MCP 的统一接口。`document`、`parameters` 也是该包装器注入的变量，不是 Revit API 固有变量。当前先检查本会话实际暴露的 MCP 工具及其模型/文档参数，再决定走专用工具还是 Revit API。历史上 Mac 经 SSH 连接 Windows Revit 2021 的验证仅适用于该记录的部署，见[历史记录](revit-mcp-revit2021-validated.md)。下方 API 代码以 Revit 2024+ 为基线；Revit 2023 及更早版本的 ElementId 读写方式不同，需按目标版本另行适配。

## 目录
- 1. 连接、事务与单位合同
- 2. 示例工具按任务场景组织
- 3. 历史实现中的调用示例
- 4. `send_code_to_revit` 安全合同
- 5. 需要按工具改写的 C# 示例
- 6. MCP 结果验收
- 7. 来源
## 1. 连接、事务与单位合同
### 1.1 调用前检查

1. 从当前工具中选用能读取活动视图和模型统计的接口，例如示例实现的 `get_current_view_info` 和 `analyze_model_statistics`。核对目标文档、视图与标高。创建构件前查项目实际可用的类型、宿主和 ElementId。
2. 只有本次已经采用 Windows SSH 链路且需要排查连接时，才从 Skill 根目录使用[只读探测脚本](../../../../scripts/revit-mcp/scripts/smoke_revit_mcp.py)。将示例主机和用户名替换为当前部署值。

   ```bash
   python scripts/revit-mcp/scripts/smoke_revit_mcp.py --host "REVIT_HOST" --user "SSH_USER"
   ```

   已连接的本机 MCP 直接走现有接口。`say_hello` 可补充确认链路，但判断目标模型和视图须读实际内容。遇到超时，核当前连接、插件状态、模态和事务，按本次工具配置处理。
3. 同一文档串行写入。回读受影响的对象和视图，保留实际需要追踪的变更及问题。

### 1.2 单位
- 示例的专用创建工具使用毫米传入坐标、长度和标高。具体接口先查当前说明。Revit API 内部长度以英尺计。
- `send_code_to_revit` 中把毫米除以 `304.8` 转为英尺。
- 代码片段统一提供 `Mm()` 辅助函数或显式 `/ 304.8`。
- 制图坐标取自当前采用的定位和标高。试做可用标明来源与单位的候选坐标。面积、体积和角度按各自 API 单位处理。
### 1.3 事务模式

以下是示例包装器的参数。先核对当前工具是否支持，并确认事务由谁管理。

- `transactionMode: "auto"`：MCP 包装器负责一个事务；代码内不要再 `new Transaction(...)`。
- `transactionMode: "none"`：包装器不开事务，用于只读/导出；需要提交后读取或事务组试算时，可在代码内显式创建事务，必须安装失败处理并核对 Commit/RollBack 状态，不能留下未完成事务。
- 一次代码只承担一个可回滚目的。
- 不在一个动态代码中混合建模、删除、导出和数据库写入。
- 返回 success 后仍要用独立查询工具复核。
### 1.4 试算、恢复与跨层回查

- 试算也安装失败处理，出现警告应可撤回并清理；在事务组中提交后读取面积，再按试验目的回滚，不能用提交前的零面积断言设计失败。
- 超时先检查 Revit 模态、连接和事务，不连续重试写入。有限恢复仍失败时请求一次明确人工动作，恢复后核对残留、原构件、房间、warnings 和保存状态。
- 按实际竖向范围或实体筛选跨层墙柱、楼梯；所属 Level 不等于全部服务楼层。整体变换记录基点、方向、单位及包含/排除对象，并触发场地与关联模块复查。
- 明确二维布置、三维占位与原生 BIM 的区别；删除视图元素前识别家具图线、尺寸和标签依赖，优先更新已有对象。
- 受影响的平立剖和三维视图按实际用途核对，见[方案与图纸对读](../../../process/SCHEME_DRAWING_REVIEW.md)。

## 2. 示例工具按任务场景组织
### 2.1 连接与活动上下文
| Tool | 真实用途 | 关键边界 |
| --- | --- | --- |
| `say_hello` | 端到端连接冒烟 | 不证明当前项目可写 |
| `get_current_view_info` | 读取活动视图名、类型、Id | 不证明视图内容正确 |
| `get_current_view_elements` | 读取当前视图模型/注释元素 | 受视图可见性和范围影响 |
| `get_selected_elements` | 读取人工选择，建立人机共同范围 | 选择可能为空或过时 |
### 2.2 模型查询与 QA
| Tool | 真实用途 | 关键边界 |
| --- | --- | --- |
| `ai_element_filter` | 按类别、类型、可见性、空间范围查元素 | 写操作前后使用同一条件对比 |
| `analyze_model_statistics` | 元素、类型、族、视图、图纸、类别、标高统计 | 是统计快照，不替代平剖视觉检查 |
| `get_available_family_types` | 获取项目实际类型 Id | 创建墙、板、门窗前必查 |
| `export_room_data` | 导出房间名、号、面积等 | 结果依赖封闭边界和正确 Phase |
| `get_material_quantities` | 读取材料面积、体积、数量 | 结果依赖正确构件和材料分配 |
### 2.3 基准与系统创建
| Tool | 真实用途 | 推荐顺序 |
| --- | --- | --- |
| `create_level` | 建标高，可同时建 Floor/Ceiling Plan | 先标高表，后主体 |
| `create_grid` | 建规则轴网 | 先少量核对命名/方向 |
| `create_line_based_element` | 建墙、梁、风管等线性对象 | 查类型 → 小样 → 批量 |
| `create_surface_based_element` | 建楼板、天花、屋面 | 闭合/共面边界先验证 |
| `create_structural_framing_system` | 建梁框架系统 | 只在结构任务明确时用 |
### 2.4 点式对象、房间与标注
| Tool | 真实用途 | 推荐顺序 |
| --- | --- | --- |
| `create_point_based_element` | 建门、窗、家具等点式对象 | 实际类型 Id；墙宿主门窗还需宿主 Id |
| `create_room` | 在封闭边界放 Room 并写名称编号 | 先墙闭合，再放房间点 |
| `create_dimensions` | 在 2D 视图建线性尺寸 | 先确认可提取 Reference |
| `tag_all_rooms` | 标注当前视图全部/指定房间 | 先核对 Room 数据和标签类型 |
| `tag_all_walls` | 标注当前视图墙 | 只在图纸规则需要时使用 |
| `color_elements` | 按类别/参数在当前视图着色 | 用于 QA/分析，不修模型 |
### 2.5 视图操作、删除与动态 API
| Tool | 真实用途 | 高风险点 |
| --- | --- | --- |
| `operate_element` | 选择、Section Box、着色、透明、隐藏、隔离、删除 | 不支持 Move；隐藏不是修复 |
| `delete_element` | 按 ElementId 删除 | 先查依赖、范围和备份 |
| `send_code_to_revit` | 动态编译执行 C# | 小样本、明确事务、独立回查 |
### 2.6 MCP server 本地 SQLite
| Tool | 真实用途 | 关键边界 |
| --- | --- | --- |
| `store_project_data` | 存项目元数据到 server 本地 SQLite | 不改变 Revit 模型 |
| `store_room_data` | 存房间元数据到本地 SQLite | 不替代 Revit Room |
| `query_stored_data` | 查已存项目/房间元数据 | 不是当前模型实时真相 |
### 2.7 历史实现的工具清单
历史快照当时公开以下 26 个工具。该清单不说明当前服务或其他 Revit MCP 实现支持这些名称；逐项以当前工具列表与参数说明为准：
```text
ai_element_filter, analyze_model_statistics, color_elements,
create_dimensions, create_grid, create_level, create_line_based_element,
create_point_based_element, create_room, create_structural_framing_system,
create_surface_based_element, delete_element, export_room_data,
get_available_family_types, get_current_view_elements,
get_current_view_info, get_material_quantities, get_selected_elements,
operate_element, query_stored_data, say_hello, send_code_to_revit,
store_project_data, store_room_data, tag_all_rooms, tag_all_walls
```
该历史实现不提供以下操作：
- `modify_element`：空文件，没有注册。
- `create_view`：不存在通用 tool。
- `search_modules`、`use_module`：空文件，没有注册。
- `operate_element(action=Move)`：实际 action 不支持。
## 3. 历史实现中的调用示例
### 3.1 新建一间房：墙 + 门 + 窗 + Room
推荐专用 tools 调用顺序：
1. `get_current_view_info`：确认活动 FloorPlan 和标高。
2. `get_available_family_types`：查 `OST_Walls`、`OST_Doors`、`OST_Windows`。
3. `create_line_based_element`：四面闭合墙，保存四个墙 Id。
4. `get_current_view_elements`：按 `OST_Walls` 回查闭合范围。
5. `create_point_based_element`：门窗使用真实宿主墙 Id。
6. `create_room`：房间点必须在闭合区域内。
7. `export_room_data`：按 Room Number 回查面积大于 0。
8. `tag_all_rooms`：需要图纸标签时再标。
9. 平面 + 剖面 + 3D 人工视觉核对。
何时改用代码模式 1：
- 需要一个事务原子创建一组测试房间。
- 专用 tools 无法表达必要的 API 属性。
- 已在可丢弃项目验证 FamilySymbol、Level 和 WallType。
### 3.2 批量移动
1. `get_selected_elements` 或 `ai_element_filter` 明确目标 Id。
2. 保存移动前几何/边界快照。
3. 用代码模式 2，参数传 Id 列表和 XYZ 毫米位移。
4. `ai_element_filter` 用同一范围回查。
5. 检查宿主、标注、约束、组和链接未被误伤。
示例的 `operate_element` 不支持 `Move`。当前工具支持移动时按工具文档使用，否则在回退条件明确时采用相应 API。
### 3.3 批量写参数
1. `ai_element_filter` 确定类别、类型和空间范围。
2. 用 Schedule/查询保存旧值与目标计数。
3. 优先使用 BuiltInParameter 或共享参数 GUID，避免重名 `LookupParameter`。
4. 用代码模式 3 先试一小批有代表性的目标。
5. 回查只读、空值、失败和成功计数。
6. Tag/Schedule/Filter 联合验证。
### 3.4 建标高与基本平面
优先：
1. `create_level` 传入名称、高程、`createFloorPlan`、`createCeilingPlan`。
2. 人工激活新视图。
3. `get_current_view_info` 回查视图名和类型。
复杂情况用代码模式 4：
- 为既有标高批量补 FloorPlan。
- 按 ViewFamilyType 精确选择平面类型。
- 需要避免重名和重复视图。
### 3.5 批量建 Sheet 并放视图
当前没有专用图纸排版工具时：
1. `analyze_model_statistics` 先记录已有视图/图纸数。
2. `get_available_family_types` 或动态 API 查 TitleBlock type。
3. 用代码模式 5 小样创建 Sheet/Viewport。
4. 再次 `analyze_model_statistics` 检查新增图纸数。
5. 人工检查视口位置、标题、比例和裁切。
### 3.6 导出 FBX
当前没有专用 FBX 导出工具时：
1. 建立并激活专用 3D 导出视图。
2. `get_current_view_info` 记录 View Id/Name。
3. `get_current_view_elements` 抽查范围。
4. 用代码模式 6，`transactionMode: "none"`。
5. 检查文件存在、大小非零。
6. 在 Blender 量测已知尺寸并检查轴向/材质。
### 3.7 模型盘点与 QA
只读快速链：
1. `analyze_model_statistics(includeDetailedTypes=true)`。
2. `export_room_data` 查零面积、空号、空名。
3. `ai_element_filter` 查目标类别和异常范围。
4. `get_material_quantities` 查材料数据。
5. `get_current_view_elements` 读取待核视图的元素。结合平面、剖面或三维确认异常。

确需突出问题时，可在专用检查视图里调用 `color_elements` 修改显示，完成后按项目需要恢复视图。
### 3.8 删除
1. `get_selected_elements` 或 `ai_element_filter` 解析精确 Id。
2. 记录类别、宿主、Level、Group、依赖和视图位置。
3. 保存可回退模型版本。
4. 单个/少量用 `delete_element`。
5. 大批量不直接循环删除；先返回依赖预览和计数。
6. 删除后回查同一 Id、统计、平剖和 warnings。
## 4. `send_code_to_revit` 安全合同
### 4.1 输入合同
调用前写明：
- 目标 Revit 版本。
- `transactionMode`。
- `parameters` 每项类型和单位。
- 目标 ElementId 或过滤规则。
- 预期创建/修改/导出计数。
- 明确不应改变的类别、楼层和区域。
- 回滚方式。
- 独立验收 tool。
### 4.2 代码合同
- 使用包装器变量 `document` 和 `parameters`。
- `auto` 模式不创建内部 Transaction。
- 代码中显式校验 Element、Type、View、Level 非空。
- 先 `WhereElementIsNotElementType()` 或明确查 Type。
- 使用 `ElementId` 而不是 UI 名称作为最终操作目标。
- 类型切换前检查类别兼容。
- 返回成功、跳过、失败的计数和 Id。
- 不吞异常；让调用返回明确错误。
- 不执行网络、进程、注册表或无关文件操作。
### 4.3 验收合同
- `success: true` 只表示代码完成。
- 创建后用元素查询和统计确认类别、数量、位置。
- 修改后用同一 Id 回查新值/几何。
- 导出后检查文件并在目标软件打开。
- 高风险操作还要人工平面、剖面、3D 视觉确认。
- 对后续建模或出图有影响的改动和未决问题，记入既有项目记录。
## 5. 需要按工具改写的 C# 示例
下面是针对该历史包装器的 C# 代码模式，供改写时参考，不保证可直接粘贴到其他 MCP 的脚本运行器。只有当前工具明确提供 `document`、`parameters` 并说明 `transactionMode` 后才可按此调用；事务由谁管理也以当前说明为准。API 示例以 Revit 2024+ 为基线，ElementId 以 `long` / `Value` 读写；正式批量操作前，在可丢弃模型或代表构件上验证。
### 模式 1：一个事务创建墙 + 门 + 窗 + 房间
**调用：** `transactionMode: "auto"`
**parameters：** `wallTypeId, doorTypeId, windowTypeId, levelId`（均为字符串 ElementId）。
```csharp
double Mm(double value) => value / 304.8;
ElementId Id(object value) => new ElementId(long.Parse((string)value, System.Globalization.CultureInfo.InvariantCulture));
var wallType = document.GetElement(Id(parameters[0])) as WallType;
var doorType = document.GetElement(Id(parameters[1])) as FamilySymbol;
var windowType = document.GetElement(Id(parameters[2])) as FamilySymbol;
var level = document.GetElement(Id(parameters[3])) as Level;
if (wallType == null || doorType == null || windowType == null || level == null)
    throw new InvalidOperationException("WallType, DoorType, WindowType or Level is invalid.");
var baseZ = level.ProjectElevation;
var points = new[] {
    new XYZ(Mm(0), Mm(0), baseZ), new XYZ(Mm(6000), Mm(0), baseZ),
    new XYZ(Mm(6000), Mm(4000), baseZ), new XYZ(Mm(0), Mm(4000), baseZ)
};
var walls = new List<Wall>();
for (int i = 0; i < 4; i++) {
    var curve = Line.CreateBound(points[i], points[(i + 1) % 4]);
    walls.Add(Wall.Create(document, curve, wallType.Id, level.Id, Mm(3000), 0, false, false));
}
if (!doorType.IsActive) doorType.Activate();
if (!windowType.IsActive) windowType.Activate();
document.Regenerate();
var door = document.Create.NewFamilyInstance(
    new XYZ(Mm(3000), Mm(0), baseZ), doorType, walls[0], level,
    Autodesk.Revit.DB.Structure.StructuralType.NonStructural);
var window = document.Create.NewFamilyInstance(
    new XYZ(Mm(6000), Mm(2000), baseZ + Mm(900)), windowType, walls[1], level,
    Autodesk.Revit.DB.Structure.StructuralType.NonStructural);
document.Regenerate();
var room = document.Create.NewRoom(level, new UV(Mm(3000), Mm(2000)));
room.Number = "MCP-101";
room.Name = "MCP Test Room";
return new { wallIds = walls.Select(x => x.Id.Value).ToArray(),
    doorId = door.Id.Value, windowId = window.Id.Value,
    roomId = room.Id.Value };
```
此矩形用于空白测试模型，坐标以内部原点为基准。示例取 `Level.ProjectElevation`，避免标高类型的显示基准切到共享坐标时混用显示高程。宿主构件实例的放置点必须按目标族的放置类型、实际宿主/面、参考标高和标高偏移确定；不能把 `Z=0` 当通用楼层或族原点。
验证：`get_current_view_elements(OST_Walls/OST_Doors/OST_Windows)` + `export_room_data` + Revit 平面。
不适用：生产项目中已有专用 tools 足以安全逐项创建时；专用 tools 更易记录每一步。
### 模式 2：按 Id 批量移动
**调用：** `transactionMode: "auto"`
**parameters：** `"123,456,789", dxMm, dyMm, dzMm`。
```csharp
double Mm(string value) => double.Parse(value, System.Globalization.CultureInfo.InvariantCulture) / 304.8;
var ids = ((string)parameters[0]).Split(',')
    .Where(x => !string.IsNullOrWhiteSpace(x))
    .Select(x => new ElementId(long.Parse(x.Trim(), System.Globalization.CultureInfo.InvariantCulture))).ToList();
var delta = new XYZ(Mm((string)parameters[1]), Mm((string)parameters[2]), Mm((string)parameters[3]));
var moved = new List<long>();
foreach (var id in ids) {
    var element = document.GetElement(id);
    if (element == null || element.Pinned) continue;
    ElementTransformUtils.MoveElement(document, id, delta);
    moved.Add(id.Value);
}
return new { requested = ids.Count, moved = moved.Count, ids = moved };
```
风险：组成员、宿主构件、约束元素和监控元素可能无法独立移动；先小样本。
### 模式 3：按 BuiltInParameter 批量写实例 Comments
**调用：** `transactionMode: "auto"`
**parameters：** `"123,456,789", "QA_Checked"`。
```csharp
var ids = ((string)parameters[0]).Split(',')
    .Where(x => !string.IsNullOrWhiteSpace(x))
    .Select(x => new ElementId(long.Parse(x.Trim(), System.Globalization.CultureInfo.InvariantCulture))).ToList();
var value = (string)parameters[1];
var updated = new List<long>();
var skipped = new List<long>();
var unchanged = new List<long>();
var notSet = new List<long>();
foreach (var id in ids) {
    var element = document.GetElement(id);
    var parameter = element?.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS);
    if (parameter == null || parameter.IsReadOnly || parameter.StorageType != StorageType.String) {
        skipped.Add(id.Value); continue;
    }
    if (parameter.AsString() == value) { unchanged.Add(id.Value); continue; }
    if (!parameter.Set(value)) { notSet.Add(id.Value); continue; }
    updated.Add(id.Value);
}
return new { updated, skipped, unchanged, notSet };
```
优点：BuiltInParameter 避免 `LookupParameter("Comments")` 的语言和同名风险。
不适用：需要共享参数 GUID 或类型参数时；应显式按 GUID/Type 取参数。
### 模式 4：为既有标高补建 Floor Plan
**调用：** `transactionMode: "auto"`
**parameters：** `"Level 1,Level 2,Level 3"`。
```csharp
var names = new HashSet<string>(((string)parameters[0]).Split(',').Select(x => x.Trim()));
var planType = new FilteredElementCollector(document).OfClass(typeof(ViewFamilyType))
    .Cast<ViewFamilyType>().FirstOrDefault(x => x.ViewFamily == ViewFamily.FloorPlan);
if (planType == null) throw new InvalidOperationException("No FloorPlan ViewFamilyType found.");
var existingLevelIds = new HashSet<long>(new FilteredElementCollector(document)
    .OfClass(typeof(ViewPlan)).Cast<ViewPlan>()
    .Where(v => !v.IsTemplate && v.GenLevel != null)
    .Where(v => v.ViewType == ViewType.FloorPlan)
    .Select(v => v.GenLevel.Id.Value));
var created = new List<long>();
foreach (var level in new FilteredElementCollector(document).OfClass(typeof(Level)).Cast<Level>()) {
    if (!names.Contains(level.Name) || existingLevelIds.Contains(level.Id.Value)) continue;
    var view = ViewPlan.Create(document, planType.Id, level.Id);
    view.Name = $"A-PLAN-{level.Name}-WIP";
    created.Add(view.Id.Value);
}
return new { createdCount = created.Count, viewIds = created };
```
验证：人工激活新视图后 `get_current_view_info`；再查浏览器命名和模板。
### 模式 5：创建 Sheet 并放置一个视图
**调用：** `transactionMode: "auto"`
**parameters：** `titleBlockTypeId, viewId, sheetNumber, sheetName, xMm, yMm`。
```csharp
double Mm(string value) => double.Parse(value, System.Globalization.CultureInfo.InvariantCulture) / 304.8;
var titleBlockId = new ElementId(long.Parse((string)parameters[0], System.Globalization.CultureInfo.InvariantCulture));
var viewId = new ElementId(long.Parse((string)parameters[1], System.Globalization.CultureInfo.InvariantCulture));
var view = document.GetElement(viewId) as View;
if (view == null || view.IsTemplate)
    throw new InvalidOperationException("View cannot be placed on a sheet.");
var sheet = ViewSheet.Create(document, titleBlockId);
sheet.SheetNumber = (string)parameters[2];
sheet.Name = (string)parameters[3];
if (!Viewport.CanAddViewToSheet(document, sheet.Id, viewId))
    throw new InvalidOperationException("View is already placed or incompatible.");
var viewport = Viewport.Create(document, sheet.Id, viewId,
    new XYZ(Mm((string)parameters[4]), Mm((string)parameters[5]), 0));
return new { sheetId = sheet.Id.Value, viewportId = viewport.Id.Value };
```
注意：`Viewport.CanAddViewToSheet` 必须针对已创建的真实 Sheet；失败时 `auto` 事务应整体回滚。Schedule 需用 `ScheduleSheetInstance`，不能用本片段的 `Viewport`。
### 模式 6：导出一个 3D View 为 FBX
**调用：** `transactionMode: "none"`
**parameters：** `view3dId, outputFolder, fileBaseName, useLod, withoutBoundaryEdges`。
```csharp
var view = document.GetElement(new ElementId(long.Parse((string)parameters[0], System.Globalization.CultureInfo.InvariantCulture))) as View3D;
if (view == null || view.IsTemplate) throw new InvalidOperationException("A non-template View3D is required.");
var folder = (string)parameters[1];
var fileName = (string)parameters[2];
if (!System.IO.Directory.Exists(folder)) throw new System.IO.DirectoryNotFoundException(folder);
var views = new ViewSet();
views.Insert(view);
var options = new FBXExportOptions {
    UseLevelsOfDetail = bool.Parse((string)parameters[3]),
    WithoutBoundaryEdges = bool.Parse((string)parameters[4]),
    StopOnError = true
};
var ok = document.Export(folder, fileName, views, options);
return new { exported = ok, viewId = view.Id.Value,
    expectedPath = System.IO.Path.Combine(folder, fileName + ".fbx") };
```
验证：检查 FBX 存在且非空；Blender 导入后量测已知尺寸。详见 [`fbx-export-render.md`](fbx-export-render.md)。
### 模式 7：创建隔离 QA 3D View
**调用：** `transactionMode: "auto"`
**parameters：** `viewName, "123,456,789"`（目标元素 Id）。
```csharp
var type = new FilteredElementCollector(document).OfClass(typeof(ViewFamilyType))
    .Cast<ViewFamilyType>().FirstOrDefault(x => x.ViewFamily == ViewFamily.ThreeDimensional);
if (type == null) throw new InvalidOperationException("No 3D ViewFamilyType found.");
var view = View3D.CreateIsometric(document, type.Id);
view.Name = (string)parameters[0];
var ids = ((string)parameters[1]).Split(',')
    .Where(x => !string.IsNullOrWhiteSpace(x))
    .Select(x => new ElementId(long.Parse(x.Trim(), System.Globalization.CultureInfo.InvariantCulture))).ToList();
view.IsolateElementsTemporary(ids);
return new { viewId = view.Id.Value, isolatedCount = ids.Count };
```
风险：Temporary Hide/Isolate 是临时状态，不应作为发布视图永久规则；用于 QA 后人工检查并决定 Filter/Template。
## 6. MCP 结果验收
### 6.1 创建类
- 返回 ElementId 非空且互不重复。
- 实际类别与目标类别一致。
- Family/Type 与查询结果一致。
- Level、Offset、坐标和尺寸正确。
- 门窗真实依附墙并切洞。
- 楼板/屋面边界闭合、共面。
- Room 面积大于 0，名称编号正确。
- 平面、剖面、3D 同时可见。
### 6.2 修改类
- 同一 ElementId 仍存在。
- 修改前后差值等于输入。
- 核对修改范围外有代表性的对象，确认未受影响。
- 类型修改没有误伤其他实例。
- 宿主、约束、Group、Dimension、Tag 未失效。
- warnings 没有出现新的严重问题。
### 6.3 视图/图纸类
- 新视图/Sheet 名称唯一。
- ViewFamily、Level、Scale、Template 正确。
- 视图未重复放置。
- TitleBlock 类型正确。
- 视口位置、标题和裁剪可读。
- `analyze_model_statistics` 的 View/Sheet 计数符合预期。
### 6.4 导出类
- 返回 true 不是唯一证据。
- 文件存在、大小非零、文件名正确。
- 目标软件可打开。
- 确认单位、坐标及轴向；核对能识别方向、高差和错位的已知点或尺寸。
- 几何、材质槽与导出视图一致；相机能否传递以实际导入结果为准。
- 文件版本与 Revit 模型版本一致。
### 6.5 失败时
- 保存完整 tool 输入、返回、编译错误和 Revit warnings。
- 不立即扩大参数范围重试。
- 先确认 Revit 版本、API 类型、ElementId、FamilySymbol、Level、View。
- 先确认 transactionMode。
- 先在可丢弃项目复现。
- 若专用 tool 能完成，退回专用 tool。
- 若代码造成部分写入，回退模型版本，不靠第二段代码猜修。
## 7. 来源
- Revit MCP 安装与配置、基础测试计划、上游来源与固定版本：维护者私有归档（开发检出为 `assets/history/tools/revit-mcp/`，不随公开发行版提供）
- [Autodesk Revit API Developers Guide：Export](https://help.autodesk.com/cloudhelp/2019/ITA/Revit-API/files/Revit_API_Developers_Guide/Advanced_Topics/Revit_API_Revit_API_Developers_Guide_Advanced_Topics_Export_html.html)
- [Revit API Docs：FBXExportOptions](https://www.revitapidocs.com/2019/0ecc67db-1f7a-cc97-df7d-af681e1cd1b2.htm)
- [Autodesk Help：About Constraints](https://help.autodesk.com/cloudhelp/2023/ENU/Revit-Model/files/GUID-91CBCCF3-66D1-496B-80B3-D893065D1A50.htm)
- [Autodesk Revit API Reference：ElementId (64-bit `Value` and constructor)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/44f3f7b1-3229-3404-93c9-dc5e70337dd6.htm)
- [Autodesk Developer forum：Revit 2024 `ElementId.Value` compatibility note](https://forums.autodesk.com/t5/revit-api-forum/revit-2024-elementid-integervalue-int32-vs-elementid-value-int64/td-p/11911934)
- [Autodesk Revit API Developers Guide：ViewPlan](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-API/files/Revit_API_Developers_Guide/Basic_Interaction_with_Revit_Elements/Views/View_Types/Revit_API_Revit_API_Developers_Guide_Basic_Interaction_with_Revit_Elements_Views_View_Types_ViewPlan_html.html)
- [Autodesk Revit API Reference：Level.ProjectElevation](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/895ef506-bfea-cc4e-31f8-aad2af6672e4.htm)
- [Autodesk Revit API Reference：Parameter.Set(String)](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/956a1e23-cfe5-a60b-1ff9-0e8e33812774.htm)
- [Autodesk Revit API Reference：NewFamilyInstance with host and level](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/168d4c67-73dd-d7c8-4969-12846eeaddfa.htm)

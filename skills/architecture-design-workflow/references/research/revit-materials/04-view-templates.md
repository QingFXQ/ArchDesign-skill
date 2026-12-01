# View Template、Filter 与可见性：让全套图纸一致

## 适用场景

- 适用于一套课程图纸中有多层平面、立面、剖面、三维和明细表视图的项目。
- 目标是将“同类视图必须一致”的规则从人工记忆转为模板控制。
- View Template 保存一组视图属性；模板能应用到多个同类视图。[S1]
- Filter 按规则或保存的元素选择识别对象，并可在视图中统一控制这些对象的可见性和图形显示。
- Revit 有两类视图 Filter：规则型按类别和参数值识别元素；选择型保存手动选中的元素。需要随模型参数变化的表达或检查时用规则型；只针对一组明确元素时可用选择型。选择型不会因元素参数变化而自动重新识别对象。[S6]

## 核心决策

1. 跨多数同类视图都一致的设置，放入 View Template。
2. 同一类别中只有符合条件的元素需突出/隐藏，使用 Filter。
3. 仅一张图的临时例外，使用视图级 Visibility/Graphics 覆盖，并记录原因。
4. 仅一个元素的临时表现，最后才使用 Override by Element。
5. 不以“每张图调到好看”为流程；先定义一类图的表达目标。

## 先建立视图分类

- 从任务实际需要的总平、平立剖、细部或表现视图中选取分类。
- 每类视图明确比例、细节级别、视觉样式、裁剪、范围、标注密度与打印目的。
- 不同用途不要共用一个模板；1:100 总平与 1:50 平面通常应分离。
- 模板数量按实际视图用途决定：为确有不同表达目标的视图类型分别建模板，避免为了凑数量拆分或把不同用途硬合并。
- 模板名称包含用途、比例、阶段，例如 `A-PLAN-100-提交`。

## 方法步骤：由一张正确视图反推模板

1. 选择最成熟的一张代表视图，而不是空白新视图。
2. 设置比例、Detail Level、Visual Style、阴影、裁剪与范围。
3. 在 VG 中控制类别、子类别、线型、填充、透明度和导入链接。
4. 添加必要 Filter，再检查标注类别和模型类别的层级。
5. 保存为模板，明确哪些参数受模板控制。
6. 将模板属性应用到同类视图；若希望后续模板修改持续传递给这些视图，则将模板指派给视图。按项目需要选择一次性应用或持续关联。[S7]
7. 打印一张图纸验证线宽和信息密度，不只在屏幕上判断。

## 模板应优先控制的项目

- 视图比例与 Detail Level。
- Model Categories 与 Annotation Categories 的可见性。
- 过滤器及其图形覆盖。
- 视觉样式、阴影、环境光、背景和透明度。
- View Range、裁剪显示、Scope Box（视项目需求）。Scope Box 可统一适用平面、立面和剖面的范围；它控制范围边界，不等同于任意绘制的非矩形裁剪轮廓。非矩形裁剪需在对应视图中编辑裁剪区域。[S8][S9]
- Imported Categories、Revit Links 与 Underlay 的显示策略。
- Phase 与 Phase Filter（改造/分期项目尤其重要）。
- Linework 的通用层级不宜靠逐元素覆盖完成。

## Filter：把审图规则变成可重复规则

- 创建规则型 Filter 时，先确认所选类别支持待比较的参数。
- 用 Filter 突出“新建墙”“防火门”“待检查房间”“未编号门”比手工上色可靠。
- 一条 Filter 只承担一个审查/表达语义，避免条件过多后无法解释。
- 颜色是辅助，不应是唯一信息载体；配合填充、线型或文字说明。
- 用 `Comments` 等临时参数做课程检查可行，但交付前要清理或转为明确标准字段。
- Filter 覆盖优先在模板中配置，使所有同类图一致。

## 可见性与图形覆盖的优先级

- View Template 是批量控制视图属性的方式，不是图形覆盖层级中的独立一层。Include 勾选的属性会随模板应用；指派模板后，这些属性由模板持续控制。取消某项 Include 可让该属性继续按视图单独设置；也可直接修改模板，影响所有关联视图。[S1][S7][S10]
- 对同一元素同时存在多种图形覆盖时，常见层级由高到低为：Linework、按元素的半色调、图形显示选项中的轮廓边、按元素覆盖、View Filter、视图深度、阶段覆盖、VG 类别/宿主层、投影与剖切线、Object Styles。实际显示依 Autodesk 列出的覆盖层级判断，按元素覆盖通常高于 Filter，类别 VG 通常低于 Filter。[S11]
- 同一视图中若多个 Filter 都作用于一个元素，Filter 列表靠上的 Filter 优先；这是多个 Filter 之间的次序，不代表 Filter 高于所有其他图形覆盖。[S6][S11]
- Object Styles 是项目级图形基准；避免为一张图随意修改。单视图 VG 可用于明确的视图例外，按元素覆盖尽量少用且保持可追踪。
- 家族内的子类别/可见性决定构件如何被项目视图控制；建族时要预留这个层级。[S2]

## 大量图纸的管理方法

- 创建或整理视图时尽早应用或指派合适模板，避免在出图阶段才统一补救。
- 复制视图时先判断复制方式：仅模型、带标注、带细节各有不同用途。
- 用清晰的视图命名区分用途、比例和工作状态；如需按浏览器规则分类，先确认当前项目的浏览器组织方案支持所选字段。
- 一张图纸上的视图命名应能追溯其用途和比例。

## 图形层级建议

- 平面：切到的墙/柱优先强于投影构件；家具和填充次之；注释清晰但不压过模型。
- 剖面：被剖切构件最强，远处投影减弱，背景模型可半透明或隐藏。
- 立面：主体轮廓、开口、幕墙格网和材质图案保持可读，不展示无关内部构件。
- 三维：先保证设计意图和空间关系，不必与施工平面使用同一模板。
- 同一比例的图纸应通过模板维持相近线宽密度；线宽最终要以 PDF/打印判断。[S3]

## 优点

- 一次调好，多个视图同步，显著降低图纸表达漂移。
- Filter 将可核查的模型数据转为可视化 QA。
- 明确覆盖层级能减少“为什么这张图不一样”的排错时间。
- 模板使新建视图可以快速进入可用状态。

## 风险与坑

- 模板锁定参数后，用户以为自己改了视图，实际被模板覆盖；先识别受控参数。[S1]
- 用大量元素级 Override 会让视图无法从模板安全更新。
- Filter 依赖参数质量；空值、拼写不一、实例/类型混用会使结果漏项。
- 从其他项目 Transfer Standards 后，模板可能引用不合适的 Filter、线型或族类别。
- 以屏幕缩放判断线宽会误导；应在目标比例的 PDF 中复核。[S3]

## 不适用情况

- 单一概念透视图不必承受完整工程图模板体系。
- 每张图有完全不同叙事目标时，强行使用同模板会抹掉必要差异。
- Filter 不适合替代模型分类；元素本身类别错了，应先修模型。

## 课程作业建议

- 按实际用途先建立所需模板，例如总平、平面、立面、剖面和三维；合并或拆分以表达目标是否相同为准。
- 先完成一张“样板平面”和一张“样板剖面”，再复制/套模板。
- 接近交付时优先修正模板和少量有记录的视图例外，减少逐张重调。
- 要出门窗表时，可用明细或过滤器识别漏编号对象。
- 导出 PDF 后用代表性平面、剖面与特殊视图复查比例、裁剪、类别、线宽及文字。

## 来源

- [S1 Autodesk Help：View Templates](https://help.autodesk.com/view/RVT/2026/ENU?guid=GUID-A9C36610-6853-433D-AFB5-639090BD017F)
- [S2 Autodesk Help：Family Editor Tools（子类别与可见性设置）](https://help.autodesk.com/view/RVT/2026/ENU?guid=GUID-253B2300-35C2-4024-AB70-43E576CEA49C)
- [S3 Revit Pure：17 Tips to Understand Line Weights](https://learn.revitpure.com/view/courses/manage/904434-chapter-3-line-weights/2687754-3-1-17-tips-to-understand-line-weights)
- [S4 Revit Pure：BASICS 课程目录（Views、View Templates 的公开课程范围）](https://learn.revitpure.com/basics)
- [S5 Autodesk University：Creating Revit Templates for Fabrication Parts（模板含 Visibility Graphics、Filters、Tags 与 Schedules）](https://au.autodesk.com/au-online/classes-on-demand/class-catalog/classes/year-2017/revit/msf126240)
- [S6 Autodesk Help：About View Filters（规则型与选择型 Filter）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-87A63C25-99A6-428D-A0FF-112E4FC9C3D7.htm)
- [S7 Autodesk Help：Apply a View Template；Assign a View Template（一次应用与持续指派）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-Customize/files/GUID-DA062846-32C9-4FFF-9BC1-BBB548868ACA.htm)；[Assign a View Template](https://help.autodesk.com/cloudhelp/2021/ENU/RevitLT-Customize/files/GUID-04997596-563C-4F09-B623-A77A320A8B65.htm)
- [S8 Autodesk Help：View Properties（Crop View、Crop Region Visible 与 Scope Box）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-8BEBCEF0-CE2C-4635-8C7C-9D03503C0B79.htm)
- [S9 Autodesk Help：Edit a Crop Region（矩形与非矩形裁剪）](https://help.autodesk.com/cloudhelp/2022/ENU/RevitLT-DocumentPresent/files/GUID-9CCF8F61-B0DF-40A4-8EC6-788D3C554304.htm)
- [S10 Autodesk Help：Cannot Change a View Property（Include 与模板控制）](https://help.autodesk.com/cloudhelp/2026/ENU/RevitLT-Troubleshoot/files/GUID-3FD6E8C6-AA45-4A46-814C-859278455FD9.htm)
- [S11 Autodesk Help：Element Visibility Override Hierarchy（覆盖层级）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-67D3D6DB-E78D-4711-B9C3-4D30F1C22205.htm)；[About View Filters（Filter 列表优先顺序）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-87A63C25-99A6-428D-A0FF-112E4FC9C3D7.htm)

## 模板发布检查清单

- 核对模板名称是否说明用途与比例。
- 核对每张新视图是否已套正确模板。
- 核对模板控制的比例是否符合图纸。
- 核对模板控制的细节级别是否一致。
- 核对模型裁剪与注释裁剪是否为视图内容和标注留出所需空间。
- 核对需要协调范围的视图是否关联正确 Scope Box；若需要非矩形轮廓，检查该视图实际裁剪形状。
- 核对视图范围是否切到正确标高。
- 核对墙、门窗、家具类别的可见性。
- 核对注释类别没有被意外隐藏。
- 核对 Revit Link 的显示策略。
- 核对 CAD 导入线没有干扰图纸。
- 核对阴影只用于需要的表现视图。
- 核对透明度不会冲淡剖切信息。
- 核对过滤器的目标类别正确。
- 核对过滤器条件没有空值漏项。
- 核对过滤器颜色有图例或文字说明。
- 核对未编号对象在 QA 视图清楚可见。
- 核对模板更新后没有破坏局部视图。
- 核对例外视图有明确命名或备注。
- 核对没有用元素级 Override 代替标准。
- 核对平面与剖面使用不同的表达规则。
- 核对立面没有显示无关内部对象。
- 核对三维表现视图不承担施工图信息。
- 核对图纸上的线宽以 PDF 为准。
- 核对文字在目标比例可读。
- 核对填充图案在 PDF 中不过密。
- 核对相同用途的视图视觉上可互相比较。
- 核对 Project Browser 可区分工作与发布视图。
- 核对复制视图后的模板未丢失。
- 核对出图前不再无记录地改模板。
- 核对模板修改后抽查受影响的视图类型，确认表达、范围和标注仍符合图纸目标。
- 核对最后 PDF 页没有隐藏/显示意外。
- 核对模板仍服务图纸信息而非单纯特效。
- 核对所有例外在提交前是有意为之。

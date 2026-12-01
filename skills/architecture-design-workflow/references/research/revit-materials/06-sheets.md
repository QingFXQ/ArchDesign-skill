# Sheet 与图纸：图框、视图布置、比例及 PDF/DWG 输出

## 适用场景

- 适用于将 Revit 视图组织为课程提交图纸，并输出 PDF 或 DWG。
- Sheet 是发布容器，View 承载模型和视图专属注释；纸面表达取决于视图尺度、裁剪、图形层级和版式。

## 核心决策

1. 先列图纸清单和每张图的叙事，再创建 Sheet。
2. 每张图纸使用符合提交要求的 Title Block；图框不是普通文字边框。[S1]
3. 视图比例服务纸面阅读，不只为容纳更多模型。
4. 一个视图通常只能放在一张图纸上；要在多张图纸表达同一内容，创建独立副本或依赖视图，再分别放置。[S2][S3]
5. PDF 应在目标纸张尺寸下检查；DWG 是交换格式，需另行核对导出设置。

## 图框与标题栏

- Title Block 是可载入族，包含纸张边界、标题文字、参数标签和可选修订信息。
- 优先使用标准或课程规定图框；自制时从 Title Block 族模板开始，不在项目里用线条拼图框。[S1]
- 项目名、图号和日期等信息尽量通过 Label/参数读取，减少逐张手工修改。
- 有多种纸张尺寸时，分别使用匹配的图框类型。
- 将 CAD 图框导入族时检查单位、文字、线宽和可打印范围，避免尺寸或线型异常。[S1]

## 图纸清单与视图布置

- 按叙事列出封面/总图、平面、立面、剖面、三维/分析和明细表等 Sheet；Sheet Number 保持稳定，View Name 描述视图内容，Sheet Name 描述版面用途。
- 先放主视图，确定纸面重心和阅读尺度；再放关联视图、表格和图例。
- 用对齐、统一留白和清楚的邻接关系组织版面；标题、比例、北箭和图例应靠近所对应的视图。
- 为表格留足列宽；避免视图标题、标注和裁剪边界互相遮挡。
- Revit 通常限制一个视图只放在一张 Sheet 上；Legend 和 Schedule 可重复放置。普通视图需要出现在多张图纸时，使用 Duplicate 创建彼此独立的视图，或使用 Duplicate as Dependent 创建依赖视图。独立副本可分别设置比例和视图属性；依赖视图同步视图比例及多项视图属性，适合把大视图分区放到多张 Sheet，不适合要求各张图独立比例的情况。[S2][S3]

## 比例与标题栏比例文字

- 总平面通常采用较小比例强调场地关系；建筑平面、立面和剖面应能读出门窗与空间。
- 同一 Sheet 的相关平、立、剖尽量采用可比较的比例；局部图需放大时，用 Callout 或独立视图，并在各自视图标题处显示对应比例。
- Sheet 的 Scale 参数汇总该 Sheet 上视图的比例：比例相同时显示该比例；含不同视图比例时显示 “As indicated”。这不是某个 viewport 的比例。需要修改混合比例时标题栏显示的文字，可在 Revit 2026 使用 Title Block 类型参数 “Scale Override (Multiple Values)”；各视图的具体比例仍应由各自的 viewport/view title 清楚标明。[S4][S5]
- 比例变化会影响模型线宽设置和纸面图形密度；按目标纸张检查线宽、注释大小和层级。[S6]
- 不要用 “Fit to Page” 替代正确视图比例；它会改变纸张输出缩放，破坏尺寸判断。[S6]

## PDF 导出与打印

- Revit 原生 PDF Export 与 “Print to PDF” 是两种流程：原生导出从 Export/PDF Export 对话框选择视图或图纸及导出设置；Print to PDF 则从 Print 对话框选择已安装的 PDF 打印驱动，并使用该驱动的属性设置。[S7][S8]
- 后台 PDF 导出于 Revit 2025 引入，是原生 PDF Export 的可选项，让 Revit 可在导出期间继续工作；不是 PDF 打印驱动的功能。[S9]
- 版本差异：Autodesk 2025 文档说明原生后台导出默认关闭；Revit 2026.2 将 “Export in background” 设为默认选项。已保存的导出设置和当前对话框仍应按实际版本核对；遇到不支持后台导出的视图或失败时，检查状态并按需要关闭选项或改用打印驱动。[S9][S10][S12]
- 按提交要求设置纸张尺寸、方向、颜色/灰度和文件命名。正式批量输出前，先用代表性平面和剖面检查线宽、填充、透明度、阴影和文字。
- 输出集合只选交付所需的 Sheet；核对 PDF 页数、顺序、图号，并在 100% 显示比例下逐页检查。模型、视图标题和最终 PDF 应对应同一版设计。

## DWG 导出

- 先确认接收方需要 Sheet、View、图层映射、单位还是模型空间内容；Autodesk 的教程说明可在导出流程选择要输出的视图和图纸。[S11]
- 用小样本验证单位、图层映射、标题栏、视口边界和注释，再按确定的设置批量导出。
- 无明确 CAD 要求时，PDF 作为课程交付的主成果，DWG 作为附加交换文件；不要把 DWG 回导入后当作唯一可编辑成果。

## 常见风险

- 把在 Sheet 上移动 viewport 误认为改变模型位置，或用纸张缩放代替视图比例控制。
- CAD 图框单位不一致，导致图框尺寸或线型异常。
- 同页混用多个比例却只标一个比例，或依赖视图要求各自比例却因同步而一起变化。
- 未清理测试 Sheet/视图就批量输出；或仅凭 Revit 屏幕预览判断线宽、透明度和字体。
- 输出 PDF 与当前 RVT 不是同一版本，或遗漏图纸清单中的必需页面。

## 课程作业建议

- 先建空 Sheet 和图号，再按叙事配置视图；用最重要的平面建立全套比例与线宽基准。
- 在视图比例、标题栏、打印设置或最终版面调整后，重新导出相关 PDF 页面，检查纸面字体大小、图形层级和信息完整性。
- 标题栏保留项目、图号、图名、比例和日期等必要信息；正文标题简洁且层级清楚。
- 交付前在新文件夹输出最终 PDF，并逐页核对图号、图名、顺序和可读性；确认 PDF 与最终 RVT 对应。

## 来源

- [S1 Autodesk Help：Import a Title Block from a CAD Program](https://help.autodesk.com/view/RVT/2024/ENU/?guid=GUID-9D251DA8-9B18-4476-AC05-1BEDAB28DADA)
- [S2 Autodesk Help：Add Views to a Sheet](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-D3E7FDC3-57AB-4497-AB87-D195476254C2.htm)
- [S3 Autodesk Help：About Dependent Views](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-EF8CCDA0-9946-49FA-B7AB-2B94470525D2.htm)
- [S4 Autodesk Help：Sheet Instance Properties](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-AAD676E4-B98A-414C-829E-59143BB958DC.htm)
- [S5 Autodesk Help：Title Block Scale Override（Revit 2026）](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-WhatsNew/files/GUID-66A831CC-3F0C-4450-92F8-5B5809B88A2C.htm)
- [S6 Autodesk Help：About Printing Views and Sheets](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-DocumentPresent/files/GUID-AE5EDF3B-4A91-41A0-BFF1-C7B37C0DE7F0.htm)
- [S7 Autodesk Help：Export a PDF File](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-DocumentPresent/files/GUID-773AD069-024B-425E-8B9A-05D5246BDD16.htm)
- [S8 Autodesk Help：Print to PDF](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-DocumentPresent/files/GUID-8B7424DD-C07A-4FD7-B4DB-5F7F6F14D8E8.htm)
- [S9 Autodesk Help：Background Export to PDF（Revit 2025）](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-WhatsNew/files/GUID-D2EA7A5B-95FC-49FB-974E-FA5FAC9831E4.htm)
- [S10 Autodesk Help：Revit 2026.2 Enhancements](https://help.autodesk.com/cloudhelp/2026/ENU/RevitReleaseNotes/files/2026updates/2026_2/RevitReleaseNotes_2026updates_2026_2_Enhancements_2026_2_html.html)
- [S11 Autodesk Learn：Export Revit views and sheets to DWG](https://www.autodesk.com/learn/ondemand/tutorial/export-revit-views-and-sheets-to-dwg)

- [S12 Autodesk Help：PDF - Export in Background（Revit 2025）](https://help.autodesk.com/cloudhelp/2025/ENU/Revit-DocumentPresent/files/GUID-BECFA1C6-5A10-4A40-92CB-0DCBE07D434C.htm)

## 图纸发布检查清单

- Sheet 数量、编号、名称、图框尺寸与提交清单一致；标题栏信息正确、完整。
- 主视图优先，视图对齐且留白有序；关联视图靠近，标题、标注、图例和表格可读且互不遮挡。
- 每个 viewport 的实际比例与视图标题相符；混合比例 Sheet 的标题栏文字准确，局部图比例明确。
- 平、立、剖图形与模型数据一致；裁剪范围、北箭、尺寸和必要注释完整。
- 按目标纸张检查 PDF 的线宽、灰度/颜色、透明度、字体、100% 可读性及页面方向。
- 导出集没有草稿、重复或遗漏 Sheet；PDF 页数、顺序、图号和命名正确。
- 若交付 DWG，已用小样本确认单位、图层映射、图框和注释；最终 PDF 与 RVT 属于同一版次。

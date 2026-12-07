# 工具接口与宿主验证

当前执行者先发现环境里真实可用的专用连接、CLI/API或宿主脚本，读取实时工具说明，不把历史工具名、端口、版本与盘符当作当前事实。UI用于实际看图与必要交互。

| 工具 | 接口与输入 | 成功证据 | 失败处理 |
| --- | --- | --- | --- |
| 案例检索 | `scripts/resources.py design --query ... --mode lexical/auto/semantic/hybrid` | JSON结果、实际模式、原案例路径与来源 | auto记录语义失败并回退；显式语义失败不降级冒充 |
| 工程方法 | `scripts/resources.py engineering --query ... --software revit/cad/all` | 实际内部文档路径和命中行；可选外部目录 | 配置外部目录时严格核路径，不自动重建 |
| 原生族库 | `scripts/resources.py revit --query ... --revit 实际年份` | 外部工具查询结果和类型/文件 | 未绑定数据库或查询器明确失败；不静默创建空库 |
| CAD | 环境提供的连接或宿主脚本；文档路径、单位、图层、块、坐标 | DWG重开、图层/块与尺寸查询、PDF视觉对照 | 不以SVG冒充DWG；无宿主时标记未验证 |
| Revit | 已连接时优先用 pyRevit 7.0+ Agent Runtime，核对活动文档、宿主年版、恢复点和写入范围 | 批量事务脚本在 Revit 预览并确认，提交后回读对象和参数，复查平剖三维 | Pending/超时先查事务和模态，有限诊断，确认结果后再决定是否重试 |
| Blender | 本机 Blender CLI 批处理；按当前连接局部查询、取景或交互。见[建模与自动化](production.md) | 核实模、关键尺寸和保存重开；按问题显示所需视图 | 保留源文件，仅复查受影响的对象或文件后再重试 |
| SurfaceCraft（可选） | `python scripts/surfacecraft_cli.py roof_m.obj 新输出目录 [--cli 路径] [--target-quads 36]` | 输入未加厚的米制屋盖表面，脚本统一乘 1,000，并复核 STEP 曲面回读偏差、全样本覆盖和单个实体 | 5 mm 门槛未通过时保留报告，只有通过才交付 `roof.step`。接地补面另做专项验证 |
| PDF/排版 | `scripts/check_layout.py layout.json --pdf boards.pdf` | 实际纸幅、边界、比例和碰撞报告，整板查看 | 自动报告不证明美感与字体完整 |
| PSD | Photoshop/相应宿主；文字/置入/蒙版代表小样 | 保存重开后修改文字、替换图像、检查图层与PDF一致 | 未实测标记未验证，不能以扁平图冒充可编辑源 |
| 项目状态与交付复核 | `scripts/project.py --root … artifact/require/review/check/deliver/status` | `status` 读取记录，`check` 对声明的排版与 PDF 生成检查记录，`deliver` 核对登记的成果与证据并返回状态 | 按 `errors` 核对缺失声明或证据；按任务需要使用该检查。交付文件另行导出和整理 |
| 反馈与经验 | `scripts/feedback.py --root … report/search/fix/verify/lesson` | 项目 `feedback.json` 的完整记录、状态流转、回归关联与审核结果 | 未验证经验不写回 Skill；工具只记录，不改写文档 |

pyRevit 用 `pyrevit agent status` 验证真实宿主和活动项目。读取与写入可分批，写入保持 `ask` 审批模式，先做一次可撤销的小样，再扩展到项目批次。官方 Runtime 工作流与本机连通性分别核实。[pyRevit Agent Runtime](https://docs.pyrevitlabs.io/latest/agent-runtime/) · [旧 Revit MCP 只读探测](../scripts/revit-mcp/scripts/smoke_revit_mcp.py)

SurfaceCraft 首先从 Blender 求值网格导出单层屋面，临时略过加厚，保留轴向、原点和变形。取 `report.json` 中的曲面回读偏差、覆盖率与用时，交付实体用 `roof.step`。现有 Revit 2024.3.6 证据限于一个 30 × 18 m 屋盖的 AutoSurface STEP 导入、按面屋顶和纵剖。批量接地补面不走此入口。[建模与交接](production.md) · [建筑资产分层](asset-pipeline.md)

本仓库持续集成仅验证离线工具、真实案例检索和合成项目PDF链；不证明上述设计软件已经连接。宿主实测记录应包含版本、活动文件、操作范围、前后证据、保存重开与限制。

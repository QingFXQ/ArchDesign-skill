# 旧工程资源工具审查

此目录是独立审查分支的候选材料。当前安装的 Skill 通过本机配置调用旧工程索引和 Revit 族库。审查分支保留做去留判断所需的脚本与资料，现有调用入口继续指向实际运行中的本地副本。

| 项目 | 当前用途 | 待判断 |
| --- | --- | --- |
| [工程检索](tools/engineering_assets/find_asset.py)和[操作卡目录](knowledge/engineering-assets/catalog.json) | 用任务词查找 CAD 与 Revit 操作卡 | 对照[现有工具入口](../../skills/architecture-design-workflow/references/TOOLS.md)去重。确认哪些卡值得纳入现有参考，哪些还需跟随宿主版本维护。 |
| [Revit 资源库](tools/revit_assets/library.py)和[来源配置](knowledge/engineering-assets/revit-library/sources.json) | 从外部 SQLite 目录筛选 Revit 年份、类别和原生资源，按需准备工作副本 | 优先保留离线查询、类型读取和复制工作副本。分别评估采集、预览、索引重建和数据库迁移。 |

## 验证与发布范围

从本目录运行 `python -X utf8 tools/engineering_assets/find_asset.py --check --self-test`。Revit 查询需要有授权的外部数据库，通过 `--root` 或 `REVIT_ASSET_ROOT` 指定。来源配置中的 `installed/` 路径是换机占位。原件、数据库、旧宿主验证证据和本机目录保存在本地。

候选文件源自本机仍在使用的旧工作副本。这里沿用该副本的 [PolyForm Noncommercial 许可](LICENSE)。审查时确认可独立重写的范围及许可兼容性，合并前保留适用的许可和归属。

# Revit 2021 连接实测（历史）

供排查类似的 Windows Revit 2021 连接问题。当前使用的主机、版本、插件、端口与工具能力，从本次环境和活动模型读取。已有可用的本机工具时，直接读取活动视图和模型统计。两项结果用于确认连接和目标文档，写入、导出和图纸仍需各自验证。

## 历史连接与实测结果

- 2026-08-13，在 Windows Revit 2021 的空白项目中，使用 Node v22.22.3。该部署让 npm server 与 Revit 插件同机运行，由 server 连接 Windows 的 `localhost:8080`。远程执行器通过 SSH 将 stdio 转接到 Windows 上的 `npx -y mcp-server-for-revit`。
- MCP server v1.0.0 初始化成功，当时发现 26 个工具。`get_current_view_info` 返回「标高 1」平面（1:100，Id 312）。`analyze_model_statistics` 返回 2 个标高、36 个视图、0 张图纸。空白模型没有可供验证的建筑构件。
- 2026-10-04 至 10-19，后续图书馆项目的实际操作覆盖了 `send_code_to_revit` 写入、房间与墙门楼梯家具建模和 PDF 导出。当时有 1,771 次写入工具调用、123 个 Room 和 33 页 PDF。此记录覆盖该项目的操作实例，当时的 BIM 测试计划八项仍待逐项验收。

## 可选跨机探测

当前部署恰好采用上述 Windows SSH 链路时，可从 Skill 根目录运行 [只读探测脚本](../../../../scripts/revit-mcp/scripts/smoke_revit_mcp.py)。把示例中的主机和账号替换为当前环境值。

```bash
python scripts/revit-mcp/scripts/smoke_revit_mcp.py --host "REVIT_HOST" --user "SSH_USER"
```

脚本只读取活动视图与模型统计。打开实际项目文档，核对返回的视图和模型是否为本次目标。有工具列表却读不到数据时，先检查当前插件的 Settings 是否已保存、当前版本是否需要重启 Revit、项目视图是否已激活、是否存在模态对话框以及服务是否已启动。要查端口时以当前插件配置为准，例如旧部署用 `Get-NetTCPConnection -LocalPort 8080 -State Listen` 查看监听。

旧部署曾因两个启用的 `.addin` 含相同 GUID 出现「已存在一个应用程序」。遇到相同提示或功能区缺少插件时，先核对安装年份的 Addins 目录、实际生效的清单、DLL 路径和重复 GUID。实测保留的是 `mcp-servers-for-revit.addin`，重复清单当时被禁用。

## 写入与复核

按任务授权确认活动模型和修改范围。会影响原文件时先建立可回退版本，再查实际 Family、Type 与 Level，用少量对象验证单位、宿主和事务。同一活动模型串行写入，提交后查询实际对象，再看相关平剖或三维。需要导出时，打开实际文件核对内容。写入与排错做法见 [Revit MCP 操作示例](revit-mcp-patterns.md)。

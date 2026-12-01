# Blender 与 MCP：建筑渲染研究参考

历史调研日期为 2026-08-11。仓库活跃度、发布号与架构细节按当时记录引用。后续查阅及本地测试各按证据日期标明。

## 1. 工作方式

需要通过客户端查询或编辑 Blender 场景时，按所选 MCP 的安装版本、工具和运行环境配置。用于固定机位的批量表现研究时，Blender 后台可以直接运行发布包的脚本。

## 2. 候选项目比较

下表中的星标、提交和版本是 **2026-08-11 调研快照**。工具覆盖和安装细节也应理解为当时所读 README 或源码中的描述。

| 候选 | 历史快照与证据 | 当时观察到的能力与架构 | 应留意的事项 |
|---|---|---|---|
| [`ahujasid/mcp-for-blender`](https://github.com/ahujasid/mcp-for-blender) | 当时读取的旧仓库名为 `ahujasid/blender-mcp`。GitHub API 记录 25,707 stars、2,449 forks、4 个 open issues，`pushed_at` 为 2026-08-11，最近提交为 2026-08-03。历史数据不用于当前排名。 | 当时源码展示了场景和对象查询、视口截图、任意 `bpy` Python、资产相关流程等。相机、灯光、渲染和对象修改可经任意 Python 完成，不能据此视为每项都有专用工具。 | 后续读取到的上游 README 使用当前仓库名 `mcp-for-blender`，并将旧的 `blender-mcp` 命名作为兼容信息记录。README 记载 Blender addon socket 默认监听 `localhost:9876`。历史 addon 因依赖 GUI timer，不支持无 GUI 的后台模式。部署时核对当前包名、配置键和代码行为。任意 Python 工具具有较高执行权限。 |
| [`dcc-mcp/dcc-mcp-blender`](https://github.com/dcc-mcp/dcc-mcp-blender) | 当时记录 20 stars、3 forks、1 个 open issue，`pushed_at` 与最近提交为 2026-08-06，最新 Release 为 v0.1.43（2026-08-06）。这些均为历史数据。 | 当时 README 列出 Camera、Light、Scene、Render、Object、Import 等专用工具，并称工具总数超过 200。同时提供 Python 执行能力。 | 后续读取到的 README 写明最低 Blender 版本为 **4.5**，通过 **Extension ZIP** 安装，并另有后台启动 bootstrap。当前所需版本、扩展格式、工具合同及 transport 应按选定版本 README 确认。历史调研记录的 HTTP/gateway 和 `127.0.0.1:9765/mcp` 示例不可直接视为当前配置。 |
| [`VxASI/blender-mcp-vxai`](https://github.com/VxASI/blender-mcp-vxai) | 当时记录 299 stars、24 forks、2 个 open issues。尽管 API 的 `updated_at` 为 2026-08-10，`pushed_at` 与最后一次提交为 2025-03-21。以上仅说明当时观测到的仓库元数据，不评价性能。 | README 声称支持相机、灯光、场景、渲染、对象、导入和 Python 工作流。当时未取得可复核的专用工具清单和 Python 执行接口证据。 | README 中出现了不同版本号（包括 1.0.5 和 1.0.7），安装说明也存在需要复核的部分。采用前查明实际发布版本、安装包与接口。不要从这些历史文字推断当前维护或表现。 |

## 3. 连接与安装

以选定版本的 README 和 release 确定插件格式、客户端启动命令及传输参数。历史调研曾记录跨机 loopback 转发，采用时需按项目名称、真实监听和现场网络配置确认。

## 4. 受控图像比较

先明确要检验的空间问题，如高侧窗、光井和遮阳对关键剖面或表面明暗的影响。自然光定性先检查太阳、天空、材料和曝光。相对亮度比较固定相机、构图、曝光、材质和色彩变换，并记录取样区域。实际照度需要专业模拟或测量。

在 `history` 模式下比较已对齐的源模型。在 `daylight` 模式下，用同一源文件、场景、相机与光照，只切换同一组明确命名对象的 `visibility`。`true` 隐藏渲染对象，`false` 显示。先核对模型和坐标的米制基准，配置中的单位声明仅记录口径。[视觉实验](../../visual-studies.md) · [配置样例](../../../assets/render-study.json)

从 Skill 根目录运行，配置文件需替换为项目实际配置，输出目录须尚未创建。

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/smoke_blender.py
blender --background --python-exit-code 2 --python scripts/render_study.py -- config.json study-output
```

核对 PNG、关键剖面及 `study.json` 的渲染器、相机、受控对象和源文件哈希。结合图面判读可能受影响的表面。[后台样例](../../../scripts/smoke_blender.py) · [批量渲染脚本](../../../scripts/render_study.py)

## 5. 通用后台渲染

可用 Blender 原生命令渲染一帧。先指定源场景、格式和输出，最后给帧或动画参数。[Blender 命令行手册](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)

```text
blender --background scene.blend --render-output //out/frame_##### --render-format PNG --render-frame 10
```

## 6. 本机 CLI 实测（2026-11-30）

在 Windows 上，Blender **5.3.0**（build `02f0899d78e3`）实际运行了打包的 `smoke_blender.py` 和 `render_study.py`。以同一个 `.blend`、固定相机与曝光进行比较，只改变 `Shutter` 的 render visibility，得到两张不同的 **64×48** 输出图像及 `study.json`。记录包含渲染器、相机和源文件 SHA。复用已有输出目录，或改变相机设置后复跑，均被拒绝并以 exit code 2 退出。成功运行以 exit code 0 结束。

本次复核再次在同一版本运行后台样例，验证米制模型导出、重开、同源双图和相机变更检查。MCP 连接、插件工具与光照性能分别由相应运行或模拟记录验证。概念生图及白模与剖面的验证方式见[视觉实验](../../visual-studies.md)。

## 7. 来源

- [mcp-for-blender 仓库与 README](https://github.com/ahujasid/mcp-for-blender) · [旧仓库名 blender-mcp](https://github.com/ahujasid/blender-mcp) · [历史 addon 源码](https://raw.githubusercontent.com/ahujasid/blender-mcp/main/addon.py)
- [dcc-mcp-blender 仓库与 README](https://github.com/dcc-mcp/dcc-mcp-blender)
- [VxAI blender-mcp-vxai 仓库](https://github.com/VxASI/blender-mcp-vxai)
- [Blender 官方命令行渲染文档](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)
- [视觉实验](../../visual-studies.md) · [smoke_blender.py](../../../scripts/smoke_blender.py) · [render_study.py](../../../scripts/render_study.py)

# ArchDesign-skill

从优秀建筑案例的完整图纸与作品集出发，把可学的做法试进当前方案、模型、图纸和版面。设计、制图、表现与排版共用一个入口。[architecture-design-workflow](skills/architecture-design-workflow/SKILL.md)

> 采用 [MIT License](LICENSE)。授权范围、第三方素材例外与依赖许可见 [许可证说明](docs/licensing.md)。

## 快速开始

把 `skills/architecture-design-workflow` 整个目录安装到支持 Skill 的环境。目录包含入口、参考、案例与脚本。项目文件继续保存在项目目录。

从本轮的实际问题开始，打开能够回答它的案例原图，再选一处做法在当前草模、平剖或真实纸幅上试做。沿用项目已有记录，简记出处、适用条件和实际效果。[连续建筑设计](skills/architecture-design-workflow/references/process/PIPELINE_WORKFLOW.md) · [设计知识库](skills/architecture-design-workflow/references/knowledge/README.md)

## 按需使用的工具

设计案例默认用随附语料。离线时可以直接输入完整的中文问题。其他本地资料按资源接口配置。[资源接口](skills/architecture-design-workflow/references/resources.md)

```text
python skills/architecture-design-workflow/scripts/resources.py design --query "图书馆入口如何连接下沉庭院" --mode lexical
```

需要按版本追踪交付文件和检查证据时，再选用 `project.py` 和 `project.json`。需要复现、定位工具故障时，可用 `feedback.py` 记录现象、预期和复现条件。项目按实际情况选用工具。[项目状态工具](skills/architecture-design-workflow/references/project-state.md) · [故障记录](skills/architecture-design-workflow/references/process/FEEDBACK_WORKFLOW.md)

Revit、CAD 或 Blender 的连接由运行环境提供。使用宿主功能时，先确认当前可用的连接和活动模型。[工具与宿主核查](skills/architecture-design-workflow/references/TOOLS.md)

## 参与社区

| 你想 | 去哪 |
| --- | --- |
| 报缺陷、提需求、交案例、做软件适配 | [Issue 表单](.github/ISSUE_TEMPLATE/)（4 类结构化表单） |
| 讨论做法、展示工作流 | [Discussions](https://github.com/QingFXQ/ArchDesign-skill/discussions) |
| 贡献代码、文档或设计经验 | [CONTRIBUTING](CONTRIBUTING.md) |
| 报告安全或隐私问题 | [SECURITY](SECURITY.md)（私密渠道，不要开公开 Issue） |
| 不知道怎么问 | [SUPPORT](SUPPORT.md) |

不会 Git、不会 Python 也能参与：L0 使用者、L1 测试者、L2 知识贡献者、L3 开发贡献者、L4 维护者，各层的门槛写在 CONTRIBUTING 里。正常使用 Skill 不需要 GitHub 账号；向 GitHub 提交内容才需要相应权限。

## 专业资料与发行

- [内部专业资料索引](skills/architecture-design-workflow/references/library.md)
- [建筑展板排版目录](skills/architecture-design-workflow/assets/knowledge/layout-cases/README.md) · [在线浏览](https://qingfxq.github.io/ArchDesign-skill/layout-cases/) · [HTML 源码](docs/layout-cases/index.html)
- [发行说明](docs/release.md)、[许可选择](docs/licensing.md)、[社区配置现状](docs/community-setup.md)

历史工程、迁移过程和验证记录由维护者私下归档。向社区贡献前确认有权公开相关图纸与资料。

## 开发验证

维护脚本使用 Python 3.11+。PDF 检查与图片联系表分别使用 PyMuPDF 和 Pillow。

```text
python -m pip install -r requirements-dev.txt
python scripts/run_tests.py
python scripts/audit_repository.py --check
python scripts/publication_audit.py
```

Windows 检出含较长路径的案例语料，建议安装到较短目录并启用 Git 长路径支持，不必修改全局配置。

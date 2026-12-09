# 公开发行版说明

本仓库的 main 是 ArchDesign-skill 的维护与安装来源。仓库从按白名单整理的公开快照开始维护，随后接入工程工作流和建筑学研究。

## 包含什么

| 内容 | 路径 |
| --- | --- |
| Skill 唯一入口与全部专业参考 | `skills/architecture-design-workflow/`（`SKILL.md`、`references/`、`assets/knowledge/`、`assets/templates/`） |
| 项目状态、版本记录与交付验证 | `skills/architecture-design-workflow/scripts/project.py` |
| 问题记录与改进 | `skills/architecture-design-workflow/scripts/feedback.py` |
| 专业知识库 | `skills/architecture-design-workflow/references/knowledge/`（Markdown） |
| 检索与检查工具 | `check_layout.py`、`resources.py`、案例 RAG 脚本 |
| 社区文件与 Issue 表单 | `CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、`SECURITY.md`、`SUPPORT.md`、`.github/` |
| 测试与 CI | `tests/`、`.github/workflows/test.yml` |
| 许可证 | `LICENSE`（MIT）、`docs/licensing.md` |

案例语料（128 条中文摘要 + 来源链接 + 检索索引）随发行版提供，图片仅保留外链，不转载原文或图片本体。

另含 [261 组建筑展板排版索引](../skills/architecture-design-workflow/assets/knowledge/layout-cases/README.md) 和 [HTML 图库](layout-cases/index.html)。图库提供 1,135 张参考图的缩略图和原尺寸图片，保留构图笔记和发布来源。

## 不包含什么

| 内容 | 原因 |
| --- | --- |
| `assets/history/` | 真实课程作业与工程文件（含 RVT 模型、图册、评图记录），属于私人过程证据 |
| `audit/` 下的迁移、依赖与检查报告 | 含本机目录结构，且只对私有仓库的迁移历史有意义 |
| `docs/open-source-audit.md` | 私有仓库的公开审计记录，含不可公开的项目细节 |
| `.gitattributes` 中的 LFS 规则 | 只服务于被移除的历史模型 |
| 任何凭据、密钥、私人配置 | 从不入库 |

## 缺少私人素材时会怎样

- **案例检索**：随发行版提供 `index/cases.json` 与语义索引。不配置外部案例库时，可用随附语料进行关键词检索。
- **工程资产与 Revit 库**：属于外部本地资源，按 `references/resources.md` 配置 `CODEX_HOME/architecture-resources.json`（未设置 `CODEX_HOME` 时为 `~/.codex/architecture-resources.json`）。未配置工程资产目录时，工程检索会退回随附方法的关键词检索；Revit 检索需要配置工作流仓库和 Revit 数据库，否则返回资源不可用错误。缺少这些外部库不影响随附方法与文档的读取。
- **历史工程证据**：不参与任何运行时逻辑，缺失不影响 Skill 执行，也不影响测试（`test_package.py` 在没有历史目录时跳过保全校验）。
- **专业知识库**：按具体设计问题读取随附的 Markdown 方法与案例，结合现行规范判断适用性。

## 安装

```text
git clone https://github.com/QingFXQ/ArchDesign-skill.git
# 把整个 skills/architecture-design-workflow 安装到支持 Skill 的环境
python -m pip install -r requirements-dev.txt
python scripts/run_tests.py
python scripts/audit_repository.py --check
```

只复制 `SKILL.md` 会丢失参考、案例和脚本。

## 如何重建发行快照

从开发仓库根目录运行以下命令。先检查，再生成快照。

```text
python scripts/build_release.py --out ../ArchDesign-public --check
python scripts/build_release.py --out ../ArchDesign-public
```

构建器按白名单复制文件，跳过上表“不包含”的内容，写出 `RELEASE-MANIFEST.json`（逐文件 SHA256）。`--check` 只检查将纳入快照的文件，不复制文件、不写清单，也不改动目标目录；发现私有标记、凭据或超限文件时返回问题并以非零状态退出。它不会扫描白名单之外的文件。只有实际构建时，目标目录非空才需要 `--force` 替换。

## 已知状态

- 采用 MIT License，见 [LICENSE](../LICENSE) 与 [licensing.md](licensing.md)。
- 安装与更新来自 [ArchDesign-skill 的 main](https://github.com/QingFXQ/ArchDesign-skill/tree/main)。

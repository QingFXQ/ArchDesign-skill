# 社区配置与待办

仓库当前为 **public**，默认分支为 `main`，Discussions 已启用。下文列出仓库文件中的配置，以及仍需维护者核对或在网页端完成的事项；不代表此前列出的手动任务已经完成。

## 已生效

| 项 | 状态 | 说明 |
| --- | --- | --- |
| Issue Forms | 已生效 | `.github/ISSUE_TEMPLATE/` 下 4 个表单与 `config.yml`，推送到默认分支后自动出现在 New issue 页 |
| PR 模板 | 已生效 | `.github/PULL_REQUEST_TEMPLATE.md` |
| 标签 | 已创建 18 个 | 名单见下；如需调整，在仓库 Labels 页手工维护 |
| Discussions | 已启用 | `has_discussions: true`；分类使用 GitHub 默认命名（见下） |
| 社区文档 | 已添加 | `CONTRIBUTING.md`、`CODE_OF_CONDUCT.md`、`SECURITY.md`、`SUPPORT.md` |

标签体系（18 个，分四组，不再扩张）：

```text
type:bug  type:feature  type:knowledge  type:tool-adapter  type:documentation
scope:universal  scope:tool-specific  scope:environment-specific  scope:project-specific
status:needs-triage  status:reproduced  status:confirmed  status:fixed  status:needs-feedback
priority:critical  priority:major  priority:minor  priority:usability
```

GitHub 自带的 `bug`、`documentation`、`enhancement` 等默认标签仍在，可按需手工清理。

## Discussions 分类

截至 2026-11-30，已核实分类为 Announcements、General、Ideas、Polls、Q&A、Show and tell。使用问题可在 Q&A 提出。

## 待核对：仓库安全设置

仓库已公开。请在 Settings → Code security 核对以下设置：

| 设置 | 建议 |
| --- | --- |
| Private vulnerability reporting | 确认已开启，使 `SECURITY.md` 中的私密报告入口可用 |
| Dependabot alerts | 建议开启，覆盖依赖漏洞提醒 |

许可证文件 `LICENSE` 已存在，见 [licensing.md](licensing.md)。

## 快速核对

```text
gh label list --repo QingFXQ/ArchDesign-skill --limit 50
gh api repos/QingFXQ/ArchDesign-skill --jq '{has_discussions,has_issues,visibility,default_branch}'
gh issue list --repo QingFXQ/ArchDesign-skill --limit 1
```

Issue Forms 配置位于 `.github/ISSUE_TEMPLATE/`，字段调整直接修改对应文件。

## 维护方式

分类、标签、安全设置、可见性与分支保护在 GitHub 端维护。仓库状态变化后及时更新本文，避免把历史待办当作当前状态。

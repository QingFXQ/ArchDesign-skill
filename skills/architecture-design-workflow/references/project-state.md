# 项目状态工具

有成套交付需要按修订追踪文件和实际检查证据时，可以采用 `scripts/project.py`。设计、制图和排版直接从现有任务书、图纸与项目记录接续。只有选用此工具的项目才建立 `project.json`。

## 使用示例

以下命令从本 Skill 根目录运行。把 `PROJECT` 换成项目目录，含空格时加引号。图件、布局和证据文件用项目目录下的路径。

```text
python scripts/project.py --root "PROJECT" init --brief "任务书位置和交付范围"
python scripts/project.py --root "PROJECT" artifact --path boards.pdf --kind pdf
python scripts/project.py --root "PROJECT" check --layout layout.json --pdf boards.pdf
python scripts/project.py --root "PROJECT" review --kind visual --artifact boards.pdf --evidence visual-review.md --note "整页与实尺局部" --scope whole_board --scope print
python scripts/project.py --root "PROJECT" deliver
```

`init` 仅用于新建记录。已有记录先用 `status` 查看有效产物和检查缺项。`deliver` 默认核对本修订有效的产物和项目采用的检查要求，成功后登记交付阶段。确有正式用户签认要求时，先用 `decision --scope delivery --text "用户确认内容"` 记录当前版本的实际确认，再用 `deliver --require-user-decision`。

## 查看和更新版本

- `checkpoint --revision R2 --stage presentation --reason "调整版式"` 开启新修订。重新登记当前使用的文件。旧修订文件仍登记为有效时会报版本不符。
- `artifact` 默认登记为 `active`。会将同路径或旧修订下的有效记录标为 `superseded`。同一修订更换文件名时用 `--supersedes` 指定旧路径。撤下本轮不交的文件可用 `archive --path ... --reason "..."`。
- 检查证据与实际文件及修订绑定，摘要用于识别文件变化。图件、布局、证据或登记记录变更后，用 `status` 查看失效项，重做受影响的检查。
- `status` 只读，结果里的 `gate_summary` 是技术检查摘要。`deliver` 的 `accepted` 表示记录满足检查要求，`blocked` 会列出缺项并以退出码 2 返回。设计判断和用户确认以实际图面与批注为准。

## 按项目登记检查

- `check` 读取布局声明和实际 PDF，核查图件、纸幅、版本等可计算条件。
- `review --kind visual` 记录实际看过的图面，可选 `whole_board`、`drawing_local`、`print`、`cross_drawing`。明确写 `--artifact` 能限定到本次看过的文件，省略时绑定本修订全部有效产物。结论 `needs_rework` 会阻止此工具报告通过。
- `review --kind host` 用 `--check`、单个 `--artifact`、`--result passed|failed` 和项目内证据记录具体软件操作。例如 DWG 保存后重开用 `cad_reopen`。宿主操作的证据来自实际宿主。更详细的核查方法见[检查方法](verification.md)。

工具默认要求项目级自动检查和产物的整页视觉检查，PDF 加印刷尺度检查，DWG、RVT、BLEND、PSD 按类型加宿主检查。如某条检查对实际交付确实不适用，用 `require --check ... --status not_applicable --reason "..."` 说明。文件特定的检查用 `--artifact`，项目级 `automatic_check` 省略它。

现有 `schema_version: 1` 记录会自动读取并在下次写入时迁移。旧自动和视觉证据按已有绑定复用，旧宿主审查保留为历史，作为当前宿主证据时应重新实测。项目记录由一名执行者顺序写入。

# Architecture Case Ingestion

这是面向人工研究与本地案例扩库的极简流程，不是爬虫平台。支持 gooood、ArchDaily、Divisare、事务所官网及人工粘贴资料；优先保存项目 URL 和原始来源，未知事实绝不补写。

1. 在 `queue.jsonl` 增加项目 URL、来源和研究问题。
2. 从 `templates/case-template.md` 创建 Markdown；从项目页提取已证实的元数据、正文、图纸链接和访问日期。
3. 运行 `python3 ingestion/normalize_case.py /path/to/case.md`。它调用 `validate_case.py` 检查必填 frontmatter、来源和图面字段、15 节正文及 canonical tags；不检查 ID 是否与库中其他案例重复。
4. 运行 `python3 ingestion/ingest_case.py /path/to/case.md`。它先验证案例并预检重复 ID，再复制到 `cases/`，重建 metadata 索引和 section-level semantic 索引。构建失败时会恢复原索引，并移除本次新复制的案例。传入 `--skip-semantic` 可跳过 semantic 索引，只重建 metadata 索引。

页面无法读取或资料不完整时，可将项目页 URL 保留在 `sources`。`images` 只记录已核实的直达文件或单张图面页面，并按实际内容区分照片、效果图、地图、剖面等；项目页 URL 不得代替多张图面的链接。无法确认的内容记入证据缺口，不作为图面记录。

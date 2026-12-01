# 建筑案例库

从当前图上要解决的问题找案例。检索结果提供正文段落、出处和图纸线索。先打开来源页的完整图纸，再按问题对读。判断临湖入口时，把总图、首层平面和沿到达路线的剖面放在一起看。研究制图或排版时，打开整张图或整套图册，再看比例、图线、主图和图组关系。只有照片或文字的案例，结论限于资料能支持的部分。

挑一个能借用的做法，在本项目的平剖、草模、制图样张或实际纸幅里试一次。用现有项目笔记留原图链接、适用条件和试做结论，供下一轮接着画。

## 检索

以下命令在本案例库目录运行。

```sh
python scripts/search_cases.py --query "博物馆入口与湖岸高差" --mode lexical --max 5
python scripts/search_cases.py --query "博物馆入口与湖岸高差" --max 5
```

`lexical` 在本地按问题找正文证据，无需模型服务。直接运行 `search_cases.py --query` 默认用语义检索，需要可用的本地 Ollama 嵌入服务和语义索引。从 Skill 根目录运行 `python scripts/resources.py design --query "博物馆入口与湖岸高差"` 时，默认先尝试语义检索，失败后回退到离线文字检索，返回实际使用的模式和回退原因。

需要缩小范围时用 `--type`、`--site` 或 `--strategy` 精确筛标签，也可用 `--quality` 筛最低资料星级。星级是线索，使用前仍需核查图纸本身。直接运行检索脚本时，`--mode baseline --problem` 可按现有问题标签精确筛选。用 `same_project_as` 关联的同项目案例笔记，检索会展示最匹配的一条。

## 更新案例库

以 [案例模板](templates/case-template.md) 整理出处、已确认的图纸链接与可借鉴的做法。缺少的资料按实际记录。[入库说明](ingestion/README.md) 和 [标签词表](ontology/tags.json) 可按需查阅。

案例出处、图纸链接、星级等元数据改变后，更新案例索引。参与检索的正文或摘要变化时，再更新语义索引。核对资料星级时可运行审计，查看哪些案例待补图纸登记。

```sh
python scripts/build_index.py
python scripts/build_semantic_index.py
python scripts/audit_case_quality.py
```

维护检索算法时，可用 [基准脚本](benchmarks/run_benchmark.py) 和 [问题样本](benchmarks/queries.json) 对比召回。

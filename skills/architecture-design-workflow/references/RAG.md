# 找案例、读原图、试做法

## 按设计问题找

用具体问题检索，例如「博物馆入口与湖岸高差」「楼梯平台怎样接入上层阅览区」。先看命中的章节和图面出处，再选真正能解释问题的案例。标签、文字命中和星级用于筛选。星级提示资料完整度，采用前看实际取得的图纸和原始说明。

以下命令以 `skills/architecture-design-workflow` 为当前目录。

```powershell
python -X utf8 scripts/resources.py design --query "博物馆入口与湖岸高差"
python -X utf8 scripts/resources.py design --mode lexical --query "博物馆入口与湖岸高差"
python -X utf8 assets/knowledge/architecture-case-rag/scripts/search_cases.py --mode baseline --type museum --site waterfront
```

`resources.py` 默认 `auto`，先做语义检索，语义运行失败时改用离线词检索。空结果会保留实际模式。查 JSON 的 `actual_mode` 和 `fallback_reasons` 可确认这次用了什么。直接指定 `lexical` 时可输入自然中文，无需连接嵌入服务。按已知标签精确查找时，直接用案例库脚本的 `baseline`，例如类型、场地和策略过滤。库路径及其他模式见[本地资源接入](resources.md)和[案例工具](../assets/knowledge/architecture-case-rag/README.md)。

## 用原图判断，放进项目试

- 打开建筑师、馆方或正式出版物的来源页。研究到达和空间组织时，看完整总图、平面、剖面与相应图例。研究排版时，找完整图页或整套作品集，连着看主图、辅助图和翻页节奏。
- 每项判断以实际看过的资料为限。剖面能读高差、视线与空间联通，照片可读画面内的光、材料和尺度线索。看不到的尺寸、构造或使用条件留待核。用到案例中的法规、尺度或运营做法时，回到本项目的任务书、场地及现行规范核对适用性。
- 选一个能画出来的做法，在当前草模、平剖、代表图或实际纸幅上试。例如比较两种门厅落位时，在同一比例剖面核对岸线高差、到达距离和可见水面，再决定采用、调整或舍弃。记录原图或链接、出处、用到的做法和适用条件即可。直接引用标明出处，进入成果的图像依来源规则署名。[案例转译](methods/concept-design/precedent-transfer.md)

## 维护共用案例库时

按[案例模板](../assets/knowledge/architecture-case-rag/templates/case-template.md)记录可核实的元数据、正文、图面类别、原始 URL 和访问日期。资料不足的字段留空或注明缺口，复用现有标签。新增或修改后，按[入库说明](../assets/knowledge/architecture-case-rag/ingestion/README.md)检查唯一 ID、链接与字段，再按实际检索方式更新索引。日常项目查图把来源和试做法留在现有项目参考即可。

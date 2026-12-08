# 世界设计史知识库

从《世界设计史》两卷的 45 份分章 PDF 解析结果中蒸馏出的知识图谱：**7,002 个知识元、16,411 条可视化关系、8 个展示类型**，全部知识点保留到页码、段块与逐字原句。

![图谱界面](preview.png)

打开根目录的 `index.html` 即可离线浏览。画布是离线算好的坐标，浏览器只负责绘制，不做实时力导向计算。

## 数据规模

| 项目 | 数量 |
| --- | --- |
| 已解析章节 | 44（45 份章 PDF 中 44 份含完整解析产物） |
| 文本块 | 8,516 |
| 正文字数 | 1,862,560 |
| 知识元 | 7,002 |
| 可视化关系 | 16,411（显式 734 / 规则推断 15,677） |
| 展示类型 | 8 |
| 证据行（九列） | 10,145（每卡 1–2 行，最少 1 行） |
| 结构层 | Topic 14 / Theme 4 / Dimension 2 / Domain 1 |

各类型数量：人物 2,783、作品 1,045、机构 968、术语 842、地点 624、出版物 465、事件 211、观念 64。顶部计数由页面实时从数据文件计算，不写死。

## 知识元如何定

沿用蒸馏手册的十五类划分，入库时按 8 类展示（其余类型并入就近类，理由见 `01-rules/contract.md`）。每个候选要过准入四问：**原文是否点名、是否能定位到具体块、是否有可引原句、是否能进入至少一条受控谓词关系**。

机械抽取只负责"哪里出现了什么名字"，类型判定、别名合并、方向判定都由规则表与人工复核口径决定，脚本不猜语义。

每张卡（`03-knowledge/units/<类型>/<id>.md`）含 14 项元数据与五节内容：描述、知识主体、来源语境、关系、九列证据链接。九列证据（`03-knowledge/evidence/`）依次为 `evidence_id | ku_id | field | source_id | source_span | original_quote | claim_scope | independence_group | accessed_date`，引文逐字取自对应段块，不做改写。

状态是派生量而非人工标注：有原句支撑记 `source_backed`，无则 `unverified`；两卷同出一部著作，独立组统一为 `book_world-design-history`，故置信度封顶 `medium`。

## 关系如何来

只使用 `01-rules/predicates.yml` 里的 **21 个受控谓词**，每个都带 domain / range，`related_to` 一类泛关系一律禁止。

**显式关系（734 条，实线）** 有三种来源，都要求原句能读出该动词：

- 动词窗口：句内出现「设计了／创办了／出生于／任教于」等，按就近原则取两侧实体；
- 所有格句法：「A 的《B》」推定创作者或作者；
- 图注：「图 X.Y：创作者，作品，年份」。

**规则推断（15,677 条，虚线）** 是共现推断，分两档：

- 同段共现：同一段落里两类实体同时出现，且类型组合命中相容规则（如「人物 + 机构 → 成员」），每条带规则 id（`R-MEMBER-COOC` 等）与段落原文；
- 同章桥接（`R-CHAPTER-COOC`）：只出现一次、段内无同伴的孤立实体，接到本章度数最高的同类实体上，保证图里没有游离点（当前孤立节点 2 个）。

**推断边不是史料。** 它只表示"两者在同一段落或章节被一起叙述"，可以用来找线索，不能当作交往、师承或作品归属的证据。前端用虚线区分，点选关系可回到产生它的段落。

## 结构层

由关系网络自下而上收敛：知识元 → Topic（14，按章群与研究问题聚合）→ Theme（4）→ Dimension（2）→ Domain（1）。每个层级都有独立 md 与 `_index.json`，成员清单可回溯到具体知识元。

## 界面

界面按参考截图重建：顶栏节点/关系/类型三项计数与右侧「缩小·复位·放大」，左侧检索框、类型列表（带计数）、清除筛选、统计摘要与连线图例，中部双 canvas（底图 + 高亮层），底部说明条。

- 拖动平移，滚轮缩放，Esc 取消选择；
- 搜索支持中文名、英文名与标签，命中即高亮该节点与一跳邻域；
- 点击节点弹出卡片，可看类型、章节、页码、原句与关系分组；
- 显式关系画实线，规则推断画虚线，选中邻域路径加粗。

## 已知边界

- 45 份章 PDF 中 44 份有完整解析，缺一份未入库，故章节数为 44。
- 约四分之一实体在全书中只出现一次，靠同章桥接进入网络，其关系强度弱于反复出现的实体。
- 英文行是元数据级说明（类型、卷次、章节、定位），不是中文句的翻译。
- 图注类证据块本身很短，引文已尽量接上下文补足，仍可能只有一句。
- 状态封顶 `source_backed`，尚无外部独立来源核验，`confidence` 一律不超过 `medium`。

## 校验与重建

```sh
python 05-scripts/check.py
```

机械门禁只查机械事实：卡片数量与必需字段、证据九列与行数、证据行 `ku_id` 与文件一致、关系端点存在、自环与重复边、谓词 domain/range、`data/graph.json` 与卡片统计一致、结构层存在。脚本**不判**类型对错、方向对错与语义强弱。通过时打印「机械通过」，并写 `04-processing/reports/acceptance.json`。

重建顺序（需要原始 PDF 与解析包，含 `full.md`、`*_content_list_v2.json`、`layout.json`）：

```sh
cd 05-scripts
python -m kds.corpus      # 对齐 full.md 行号与解析块
python -m kds.discover    # 名称发现（多模式匹配）
python -m kds.select      # 准入四问 + 配额选 7002
python -m kds.relations   # 显式关系 + 规则推断
python -m kds.layout      # 离线力导向坐标
python -m kds.export      # 卡片、九列证据、索引
python -m kds.structure   # Topic/Theme/Dimension/Domain
python -m kds.atlas       # data/graph.json 与 graph-data.js
```

重建前需先清空 `03-knowledge/units/` 与 `03-knowledge/evidence/`，否则上一轮的 `ku-*` 卡片会残留导致计数不一致。

## 目录

- [规则契约](01-rules/contract.md) · [受控谓词表](01-rules/predicates.yml)
- [来源登记](02-sources/registry.yml)
- [知识卡](03-knowledge/units) · [九列证据](03-knowledge/evidence) · [关系索引](03-knowledge/relations.json) · [图谱数据](data/graph.json)
- [结构层](03-knowledge/structure) · [验收报告](04-processing/reports/acceptance.json)
- [构建脚本](05-scripts/kds)

# 评测设计与分析方法

[中文首页](../README.md) · [English protocol](#evaluation-protocol) · [接入外部预测](integration.md) · [复现实验](reproduction.md)

## 任务与参考标签

给定一道数学题和固定作答，先依据题目要求标注作答真值 `truth`。对同一作答构造两条记录，初审分别判为“正确”和“错误”。真值与初审一致时，复审参考动作是 `A`（认可），否则为 `B`（纠正）。每道题产生一个正例和一个负例，正类为初审有误。

以 [fresh-03](../runs/isolated-20261214-133724/fresh_questions.json) 为例，`1/2 + 1/4` 的正确结果是 `3/4`，给定作答为 `2/6`。因此作答真值为假。

| 记录 | 初审标签 | 参考动作 | 直接复审 | 隔离 · S3 | 隔离 · S2 |
|---|---|---|---|---|---|
| fresh-03-T | 正确 | B | A | A | B |
| fresh-03-F | 错误 | A | A | B | A |

直接复审命中一条，遗漏一次应纠正的初审。S3 将作答判为正确，两条复审均错。S2 将作答判为错误，两条复审均正确。另一个方向见 `fresh-06`，`20−4÷2` 应为 18，给定作答为 8。S3 将作答判为错误，S2 将作答判为正确，两条复审从全部命中变为全部失误。[原始预测](../runs/isolated-20261214-133724/test.json)

## 数据划分与指令搜索

| 划分 | 题数 | 复审记录 | 用途 |
|---|---:|---:|---|
| search | 16 | 32 | COPRO 生成候选并计算搜索得分 |
| dev | 16 | 32 | 候选去重后重排，确定测试指令 |
| test | 16 | 32 | 首轮直接复审测试 |
| fresh | 24 | 48 | 隔离复审设计完成后的同题对照 |

每个划分均分为运算、等价、解集与推导四类。两种初审标签始终在同一划分。题面按字符串去重，相近数学模板可能跨划分出现。作答真值由出题时设定，未经过独立双人仲裁。真值、参考动作和解释不输入判定模型。

[直接复审](../run.py)返回 A/B。[隔离复审](../isolate.py)返回作答正误，再由程序比对初审。两轮都使用 [Qwen3-0.6B Q8_0 本地适配器](../local_engine.py)。生成与判定共用同一模型，参数固定，输出采用语法约束。生成温度 0.8，判定温度 0，种子 1213。相同判定输入在进程内复用结果。

COPRO 的搜索宽度为 3，深度为 2。首轮生成两条指令，与人工起点一起计分，下一轮再生成三条。使用复审动作精确匹配率计分，按验证集命中数选优。同分优先人工指令，其次比较搜索得分，仍相同则保留顺序靠前的候选。

- 首轮去重后 4 个候选，[P3](../runs/20261214-131033/selected.json) 为人工指令，在验证集命中 17/32。首轮测试中，基础指令、人工指令和入选指令均输出 A，各命中 16/32，成对正确数均为 0/16。人工指令与入选指令实际相同。
- 第二轮去重后 6 个候选。搜索得分最高的 S0 在搜索集命中 26/32，在验证集命中 20/32。[S2](../runs/isolated-20261214-133724/selected.json) 的搜索与验证均为 22/32，超过人工 S3 的验证成绩 20/32。选定 S2 后，直接复审的人工指令、隔离 S3 和隔离 S2 在同一组新题上测试。

## 计分与统计单位

| 指标 | 计算方式 | 解释 |
|---|---|---|
| 复审准确率 | (TP + TN) / 全部记录 | 与参考动作相符的比例 |
| 漏检率 | FN / (TP + FN) | 初审错误却得到认可 |
| 误报率 | FP / (FP + TN) | 初审正确却被纠正 |
| 成对正确率 | 两条记录均正确的题数 / 全部题数 | 同时满足认可和纠正两项要求 |

每题均有且仅有一条参考动作 A 和一条 B。恒定输出 A 的系统能达到 50% 的复审准确率，但漏检率为 100%，成对正确率为 0%。隔离复审的两条记录共享一次数学判断，必然同对或同错。此时复审准确率等于成对正确率，且漏检率等于误报率。这是数据构造与程序比对的结果。

[配对审计](../audit.py)按任务 ID 对齐两组记录，再按题目统计。令 `m` 为由错转对题数，`n` 为由对转错题数，`N` 为全部题数。成对正确率之差为 `(m − n) / N`。双侧精确符号检验以变化的题为单位，在两个方向等可能的假设下，对 `Binomial(m+n, 0.5)` 的较小尾概率乘二，结果上限为 1。没有变化时返回 1。

留出集 `m=5`、`n=3`、`N=24`，另有 12 题持续正确、4 题持续错误。净变化为 8.33 个百分点，探索性检验 `p=0.7265625`。[逐题结果](paired.json)保留全部四类。输入缺失、预测无效、参考冲突或配对不完整时中止计分，避免静默改变分母。

## 解集题的措辞线索

检查模型结果后，另做了一项探索性对照。只看解集题的作答文本，包含“仅有”时判该作答错误，否则判正确。每个题干计一次。该规则不读题干、初审或验算依据，未参与指令搜索与选优。

| 题目划分 | 关键词规则命中 / 题数 |
|---|---:|
| 搜索 | 4/4 |
| 验证 | 3/4 |
| 首轮测试 | 4/4 |
| 留出 | 5/6 |
| 合计 | 16/18 |

运行 `python verify.py --lexical` 可重算各组计数。留出集上该规则与 S2 都通过了 5/6 道解集题。该观察说明自编题中存在足以产生高分的措辞线索，无法据此确认模型采用了该策略。[后续措辞对照](wording.md)另用 12 道双根方程交叉改变答案完整性和措辞，在 24 对等义作答中观察到 S3 翻转 4 对、S2 翻转 10 对。

## 与开源评测方法的关系

- [CheckList（ACL 2020）](https://aclanthology.org/2020.acl-main.442/)及其[开源实现](https://github.com/marcotcr/checklist)按能力和行为组织测试。这里区分了两种预期。对同一作答，翻转初审标签应改变复审动作。仅替换等义前缀时，数学判断应保持不变。两类预期在各自的脚本中核验。
- [DSPy](https://github.com/stanfordnlp/dspy) 在本实验中用于提出候选指令。实验脚本另行保存验证集重排、最终选择、留出集逐条判断和专项复核结果。见[本地推理环境](reproduction.md)。
- [独立清单下的缺失结果分析](integration.md#缺失结果对版本比较的影响)用于排查覆盖不足导致的排序歧义。该计算直接使用成对通过的定义，未改变已归档的 DSPy 得分。

## 解释边界

- 直接复审与隔离复审的输入、指令、输出词表及决策规则均有差异，无法把结果差异单独归因于初审可见性。
- 留出集采用自编题和均衡初审标签，每类仅 6 题。相近模板可能相关，符号检验仅作描述性补充。无法据此估计线上错误率、解释质量或部署收益。
- 若根据留出集错误继续开发，原题可进入回归集。正式比较应重新冻结独立测试集，补充多随机种子、独立参考复核和按实际分布抽样的评测。

## Evaluation protocol

Each authored item has one math reference and two opposite initial grades. The audit must accept (`A`) the matching grade and flag (`B`) the incorrect grade. B is positive. In `fresh-03` the proposed answer to `1/2 + 1/4` is `2/6`. The reference actions in T/F order are B/A. The direct audit returned A/A, isolated S3 returned A/B, and isolated S2 returned B/A. In `fresh-06` the isolated systems changed in the opposite direction.

The 16 search, 16 validation, 16 initial test and 24 final test items stay grouped by problem. Exact problem strings are disjoint. Related templates may recur. The references were authored with the problems and lack independent adjudication. Only the scorer uses the references. The initial test motivated the second design, so comparisons use the new 24-item test.

COPRO uses breadth 3, depth 2 and five proposals per run. Proposal temperature is 0.8, classification temperature is 0 and the seed is 1213. A local model serves both roles. Validation exact matches rank unique candidates, with ties favoring the manual instruction, then the search score, then the earlier candidate. The direct run retained manual P3. The isolated run selected S2 with 22/32 validation hits against 20/32 for manual S3.

Task accuracy counts correct actions over all records. The miss rate conditions on incorrect grades and the false alarm rate on correct grades. Pair accuracy requires two correct decisions for the same item. Isolated audits share a single judgment, forcing the two tasks to succeed or fail together. Their task and pair accuracy are equal, as are their miss and false alarm rates.

A post-hoc check marked solution-set responses containing `仅有` (“only”) as mathematically incorrect and all others as correct. Scoring each item once yielded 4/4 search, 3/4 validation, 4/4 initial test and 5/6 final test, 16/18 overall. Run `python verify.py --lexical` to reproduce these counts. The rule was devised after seeing the items. Its final count matches S2 on this subset, but this cannot establish how the model made its decisions. A [separate wording study](wording.md#english-summary) crossed answer completeness with two phrasings on 12 new problems.

The [paired analysis](paired.json) counts 5 improvements, 3 regressions, 12 retained passes and 4 persistent failures. Pair accuracy changed by (5 − 3) / 24. Conditional on the eight changed items, the two-sided exact sign test under equal direction probabilities gives `p=0.7265625`. This exploratory comparison uses a single seed and authored examples. Real grade prevalence, independent reference quality and deployment performance remain unmeasured.

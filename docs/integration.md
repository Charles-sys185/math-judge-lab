# 自有数据与外部模型接入

[中文首页](../README.md) · [English contract](#external-prediction-contract) · [计分方法](methods.md) · [复现指南](reproduction.md)

[compare.py](../compare.py)只依赖 Python 标准库，可对比任意两组符合相同复审规则的预测。评分时无需提供原始题干、作答或模型凭据。

## 独立题单和两份预测

推荐先冻结参考清单，再运行模型。以下例子使用自编的计分测试数据，与 DSPy 留出实验分开。

| 输入文件 | 一行表示 | 示例 |
|---|---|---|
| [manifest.jsonl](../examples/manifest.jsonl) | 一份作答的参考标签 | `{"stem":"demo-01","topic":"运算","truth":false}` |
| [before.jsonl](../examples/before.jsonl) | 基线对一次初审的决策 | `{"stem":"demo-01","initial":"正确","pred":"A"}` |
| [after.jsonl](../examples/after.jsonl) | 候选对同一次初审的决策 | `{"stem":"demo-01","initial":"正确","pred":"B"}` |

每个文件使用 UTF-8 JSONL，字段须与示例一致。`stem` 为固定题目和作答的唯一编号，`truth` 为作答本身的正误。每份预测应包含每题的两种初审 `正确`、`错误`，顺序任意。`pred` 取 `A`（认可初审）、`B`（纠正初审），失败时使用 `timeout`、`abstained` 或 `invalid`。未返回的记录由程序标记为 `missing`。

```bash
python compare.py --manifest examples/manifest.jsonl --before examples/before.jsonl --after examples/after.jsonl --allow-partial --json build/export.json
```

**先检查覆盖，再解释差异。** 去掉 `--allow-partial` 时，样例会因 2/6 题不完整中止。保留该选项会剔除任一系统任一初审下无有效输出的整道题。重复键、未知题号、重复预测、字段错误及无共同可评题均会中止。正式评测应先约定缺失策略，防止难题超时使结果偏高。

| 输出 | 样例中的读法 |
|---|---|
| `coverage` | 6 题中基线完整 5 题、候选完整 4 题，双方共同完整 4 题。每一侧 `failed_tasks` 按复审记录计数 |
| `excluded` | `demo-05` 候选有 1 次超时，`demo-06` 双方各缺 2 条记录。两题均不参与评分 |
| `by_stem` | 4 题各对应一次配对结论，两版均通过 2 题 |
| `review` | 任一侧出错的复审记录，含参考动作、双方预测及错误方向。`-T` 表示初审判对，`-F` 表示初审判错 |

例如 `demo-04` 在两版中都没有成对通过，但 `demo-04-T` 从认可正确初审变成误报（`regressed`、`FP`），`demo-04-F` 则持续漏检（`persistent`、`FN`）。`review` 还记录由错转对的动作（`fixed`）。可按题号回查原始输入，对相同题单复测，再用独立留出题评估泛化。参考清单只负责核对身份和标签，前提是同一题号对应的题面、作答与评分标准保持不变。

## 缺失结果对版本比较的影响

`--manifest` 的主分数只使用双方均完整的题。另一个输出 `completion_bounds` 固定原始题单及已有决策，计算如果能补齐每个未返回的二元决策，版本差距可能落在哪个范围。默认模式仍拒绝任何缺失。明确指定 `--allow-partial` 才会对不完整数据输出本分析，且至少需要一道共同完成的题。

| 记录状态 | `pair_status` | 通过数的最小值与最大值 |
|---|---|---:|
| 两次决策均正确 | `passed` | 1 到 1 |
| 任一已知决策出错，即使另一条缺失 | `failed` | 0 到 0 |
| 有缺失，所有已知决策均正确 | `unknown` | 0 到 1 |

在每一侧，最小通过数为确定通过的题数，最大通过数再加上结果未知的题数。记基线范围为 `[Bmin, Bmax]`，候选为 `[Cmin, Cmax]`。通过数差值的上下界为 `Cmin − Bmax` 和 `Cmax − Bmin`，各除以清单题数得到通过率差的上下界。按题型重复同样的计算。

| 6 题模拟数据 | 确定通过 | 确定未过 | 未知 | 可能通过 |
|---|---:|---:|---:|---:|
| 基线 | 3 | 2 | 1 | 3 至 4 |
| 候选 | 2 | 2 | 2 | 2 至 4 |

- 第 5 题基线两个动作都正确，候选第一个动作正确、第二个超时。因此这一题的基线仍确定通过，候选未知。第 6 题双方都未知。
- 只在 4 道共同完成的题上，`delta` 为 0。完整清单上，`net_min = 2 − 4 = −2`，`net_max = 4 − 3 = 1`。两个端点除以 6 分别得到 `delta_min`、`delta_max`，换算为 −33.33 至 +16.67 个百分点。
- 主评分的 `by_topic` 只统计共同完成的题。两道推导题均不在其中，但 `completion_bounds.by_topic` 仍会列出这一组。优先补齐这两道题，保留超时原因及第一次尝试的覆盖率。

**适用前提**　缺失的每个动作可补为 A 或 B，且已知预测保持不变。如果底层共享一次数学判断，缺失动作与已知动作可能存在额外约束。此时这个范围是保守的。它不估计置信区间，也不给失败请求插补标签。若业务规定超时即失败，应按业务规则另计服务成功率。

[回归测试](../tests/test_completion_bounds.py)枚举两种真值及四个动作在 A、B、缺失三种状态下的 162 种组合。每种组合逐项穷举缺失动作的所有可能填法，再与计数法的端点比较。

## 预对齐文件与归档运行

1. 固定题目、作答、评分规则和作答真值。为每组题目与作答分配唯一 `stem`。题面、真值和依据保存在受控的参考表中。
2. 为每个 `stem` 构造“正确”“错误”两种初审。固定两组系统的输入范围，记录模型版本、任务指令、解码设置及失败状态。直接复审分别调用两次。隔离复审共享一次数学判断，再由程序比对标签。
3. 按 `stem` 与初审标签对齐两组决策。参考真值只参与计分。另行保留提交清单和超时、弃权、解析失败记录，校对提交题数与导出题数。

## JSONL 输入格式

UTF-8 编码，每题一行。`before` 和 `after` 分别表示基线与候选。各自的键是初审对作答的判断，值是系统对初审的复审动作。

```json
{"stem":"demo-01","topic":"运算","truth":false,"before":{"正确":"A","错误":"B"},"after":{"正确":"B","错误":"A"}}
```

| 字段 | 类型 | 约束 |
|---|---|---|
| `stem` | 字符串 | 唯一非空题目编号 |
| `topic` | 字符串 | 非空题型或分析分组 |
| `truth` | 布尔值 | `true` 表示给定作答正确，`false` 表示作答错误 |
| `before`、`after` | 对象 | 必须同时包含“正确”和“错误”两个键，动作限 A（认可）或 B（纠正） |

示例的作答真值为假，因此参考动作为 B/A。基线两条均错，候选两条均对，计为 `fixed`。完整[示例文件](../examples/pairs.jsonl)含 4 道模拟题，覆盖四类配对变化，仅供校验评分逻辑。

```bash
python compare.py --input examples/pairs.jsonl --json build/comparison.json
python compare.py --run runs/isolated-20261214-133724
```

每次选择 `--manifest`、`--input`、`--run` 中的一种。`--run` 要求完整隔离运行目录，程序先核对题单、标签、候选、验证排名和测试摘要，再使用 `test.json` 的 `isolated` 与 `selected` 记录。终端输出汇总，`--json` 另存含逐题记录的完整结果。输出路径已存在时命令会停止，以免覆盖历史文件。

## 结果与质控

- `before` 和 `after` 包含总条数、正确条数、误报与漏检的数量及比率。每题恰有一条错误初审和一条正确初审，两项错误率的分母均等于题数。
- `counts` 仅包含实际出现的类别。`fixed` 为由错转对，`regressed` 为由对转错，`retained` 为均通过，`missed` 为均未通过。成对判定通过要求两条动作均正确。
- `by_topic` 提供各组题数、两组通过数及净变化。`by_stem` 保存逐题配对结果。`delta` 是成对正确率的绝对差，乘以 100 得到百分点。`exploratory_sign_test` 的计算见[评测方法](methods.md)。
- 示例中两组各命中 5/8 条，漏检 2/4、误报 1/4。两组均通过 2/4 题，其中运算多通过 1 题，解集少通过 1 题。

空输入、同一对象中的重复 JSON 键、重复题号、缺失动作、非布尔真值或非法动作会中止评分。`--run` 核对固定参考清单，双方共同缺题也会失败。`--input` 不含独立清单，无法识别整题在导出前已被丢弃的情形。含失败输出的实际评测应单列提交总数、失败分布与完整配对覆盖率。仅在事先定义的共同有效子集上比较时，须同时披露子集范围。

## 扩展指标与模型

- **自定义错误成本**可根据输出计算 `(c_FN × FN + c_FP × FP) / tasks`，并记录成本来源和权重。若成本分别为 3 和 1，示例两组均为 `(3×2+1×1)/8 = 0.875`。生产场景还需按真实初审错误占比重新加权。
- **外部模型**可在仓库外生成上述 JSONL，复用离线计分。若需要在指令搜索中替换本地模型，适配位置为 [local_engine.py](../local_engine.py) 的 `LocalEngine.complete` 与 `ChineseAdapter`，并须同步更新运行配置中的模型标识、实际版本、解码设置和缓存键。
- **非二元任务**如部分得分、理由质量或拒判需要独立标注规则与指标。当前评分器拒绝将这些输出映射为有效 A/B 标签。

## External prediction contract

For separate exports, freeze the [manifest](../examples/manifest.jsonl) before inference. Define a unique `stem` for each problem and response, its `topic`, and Boolean math reference `truth`. Both [before](../examples/before.jsonl) and [after](../examples/after.jsonl) must provide one decision per `(stem, initial)`, in any order. Use the exact keys in the examples. The two initial grades are `正确` and `错误`. Predictions are `A` (accept), `B` (flag), `timeout`, `invalid` or `abstained`. A missing row is detected even if both systems omit it.

```bash
python compare.py --manifest examples/manifest.jsonl --before examples/before.jsonl --after examples/after.jsonl --allow-partial --json build/exports-en.json
```

By default any incomplete item aborts scoring. The example opts into a common complete subset. A timeout on item 5 and no exports for item 6 leave 4/6 pairs. Inspect `coverage` (items, with failure reasons counted by task) and `excluded` before interpreting the comparison. Unknown keys, malformed data, duplicate predictions and an empty comparison always fail. The `review` list contains all tasks where either system was wrong. Item 4 still fails the pair, but its T action regressed to a false alarm while its F action remains a miss. Preserve fixed IDs and question versions across runs. Use separate untouched items to test subsequent changes.

For manifest-based comparisons, `completion_bounds` holds the observed decisions fixed and allows all binary completions of unavailable actions. A pair with any observed error already fails. Only pairs with no known error and at least one unavailable action remain uncertain. In the six-item fixture, baseline passes range from 3 to 4 and candidate passes from 2 to 4. Subtracting opposite endpoints gives [−2, +1] passes, or [−2/6, +1/6] in rate units. The nested `by_topic` includes derivations even though no item in that group has four valid decisions. These bounds can be conservative for coupled actions. They do not model sampling uncertainty or change the primary complete-pair score.

### Already aligned files

Run `python compare.py --input examples/pairs.jsonl --json build/comparison.json` from the repository root. Use a new output path for each export. The `--run runs/isolated-20261214-133724` option requires a complete isolated run generated by this repository. It checks references, predictions, search scores, selection and summaries before comparing isolated and selected records.

Each UTF-8 JSONL row contains one unique nonempty `stem`, a nonempty `topic`, a Boolean `truth` for the response itself, and the `before` and `after` audit decisions. Each system maps both `正确` (initial grader marked the response correct) and `错误` (initial grader marked the response incorrect) to `A` (accept) or `B` (flag). A false math reference implies B/A, a true reference A/B. In each case, the key describes what the initial grader said about the response.

Both systems score 5/8 tasks and 2/4 pairs in the synthetic fixture. Arithmetic gains a pass and solution sets lose one. The full export includes task errors, topic counts, individual outcomes, the pair-accuracy difference and an exploratory exact sign test. Invalid rows and duplicate JSON keys stop scoring. Reconcile item IDs against the submission manifest and report timeouts, abstentions and paired coverage separately. The saved-run check catches omissions shared by both systems. A standalone JSONL prediction file has no independent manifest for this check.

A cost metric can use `(c_FN × FN + c_FP × FP) / tasks` with documented weights and target prevalence. For other models, export the same decision schema or adapt the local inference engine and record its actual configuration. Explanation quality and abstentions require separate references and metrics.

# Math Judge Lab

**数学判题复审的配对评测与失效分析**

在固定的数学复审流程中，DSPy COPRO 选出的指令比人工指令多通过 2 道留出题（17/24 对 15/24）。另测 24 对等义作答，仅改前缀就有 10 对改判，人工指令为 4 对。仓库提供 Qwen3-0.6B 逐条预测、指令选择记录及可接入自有模型输出的评分器。

[English](README.en.md) · [接入自有预测](docs/integration.md) · [实验设计](docs/methods.md) · [本地推理](docs/reproduction.md) · [逐题结果](docs/paired.json)

复审模型既要识别错判，也要保留正确的初审。对同一份作答，分别让初审给出“正确”和“错误”两个标签。只有复审在两种情况下都做对，这道题才算通过。

例如，学生写出 `1/2 + 1/4 = 2/6`。初审判对时应纠正，判错时应认可。一个始终认可初审的系统在这组数据上有 50% 的单条准确率，成对通过率却是 0%。[逐条判定示例](docs/methods.md#任务与参考标签)

## 从归档记录复算

以下三组数据分别使用独立的分母。前两组来自本地模型运行，命令仅对现有记录重新计分。第三组是为复现评分器边界条件而手工构造的模拟数据。

| 要检查的问题 | 计分单位 | 核查入口 |
|---|---|---|
| 指令切换后哪些题改善或退化 | 24 道新题，每题对应两种初审 | [两版逐题变化](docs/paired.json) |
| 同一答案换措辞会不会改判 | 12 道新方程，每题两对等义表述 | [措辞压力测试](docs/wording.md) |
| 超时是否会影响版本排序 | 6 道模拟题，双方共同完成 4 道 | [缺失结果的上下界](docs/integration.md#缺失结果对版本比较的影响) |

## 比较两版复审结果

[评分器](compare.py)只依赖 Python 3.11 或 3.12 标准库。可以直接分析已有的推理日志，无需下载模型或上传题面。

```bash
# 在项目根目录运行
python compare.py --run runs/isolated-20261214-133724 --json build/holdout.json
```

该命令核对留出集参考标签和实验日志，比较人工指令 S3 与搜索入选指令 S2。控制台输出按题型汇总的变化。JSON 的 `by_stem` 标出 **5 题改善、3 题退化、12 题保持通过、4 题持续未通过**。`review` 记录每条错误的参考动作、两版决策和错误方向，可据此定位退化发生在哪种初审下。

**接入外部系统**时，先固定[参考清单](examples/manifest.jsonl)，再分别导出[基线](examples/before.jsonl)与[候选](examples/after.jsonl)预测。程序按题号和初审标签对齐，默认遇到缺失或失败记录就停止。以下模拟样例专门演示如何检查不完整批次。

```bash
python compare.py --manifest examples/manifest.jsonl --before examples/before.jsonl --after examples/after.jsonl --allow-partial --json build/comparison.json
```

第 5 题有一次超时，第 6 题两版均未返回。4 道共同完成的题中，两版各通过 2 题，但两道推导题都被排除。若按原定 6 题计算，补齐缺失预测后，候选相对基线**可能少通过 2 题，也可能多通过 1 题**。应先补测推导题，再决定版本排序。

`coverage` 核对分母，`excluded` 标出缺失原因和已经可以判定的结果，`completion_bounds` 按完整清单及题型计算通过数差值的上下界。该范围只刻画缺失带来的不确定性。所有输出文件须使用新路径。[字段与算法示例](docs/integration.md)

## Qwen3-0.6B 复审实验

用 Qwen3-0.6B Q8_0 评估两种复审流程，再用 DSPy COPRO 搜索指令。72 道自编题覆盖运算、等价变形、解集和推导。搜索、验证和首轮测试各用 16 题。根据首轮结果调整流程后，另用 24 道新题比较三组配置。

- **直接复审**让模型同时看到题目、作答和初审标签，输出认可或纠正。
- **隔离复审**只向模型展示题目和作答。程序将同一次数学判断分别与两个初审标签比对，因此两条复审决策必然同时正确或同时错误。
- **指令选择**固定模型权重，在搜索集生成并评价候选，按验证集命中数选出 S2。留出题只用于测试。

| 留出集配置 | 成对通过 | 单条正确 | 漏检 / 初审有误 | 误报 / 初审正确 |
|---|---:|---:|---:|---:|
| 直接复审，人工指令 | 0/24 | 23/48 | 24/24 | 1/24 |
| 隔离复审，人工指令 S3 | 15/24 | 30/48 | 9/24 | 9/24 |
| 隔离复审，入选指令 S2 | 17/24 | 34/48 | 7/24 | 7/24 |

![留出集三组对照、逐题变化和各题型成对正确数](docs/replay.png)

直接复审认可了 48 条初审中的 47 条，漏检全部 24 条错误初审。改用隔离复审时，输入、指令、输出词表和决策规则一起改变，不能单独推断隐藏标签的效果。固定隔离流程后，S2 比 S3 净多通过 2 题。对发生变化的 8 题做双侧精确符号检验，`p = 0.7265625`，证据不足以认定稳定提升。

**措辞敏感性。** 在原题库的 18 道解集题中，仅凭答案是否含“仅有”就能判对 16 道。为检查这一风险，另编 12 道双根方程，固定两条指令和根的内容，将“仅有”换成“全部解为”。在 24 对等义作答上，S3 的判断翻转 4 对，S2 翻转 10 对。S2 在新措辞下多接受了 7 份完整答案，也多放过了 3 份漏根答案。该专项独立计分。[逐题对照与限制](docs/wording.md)

[参考依据](runs/isolated-20261214-133724/fresh_questions.json) · [验证记录](runs/isolated-20261214-133724/dev.json) · [入选指令](runs/isolated-20261214-133724/selected.json) · [三组预测](runs/isolated-20261214-133724/test.json) · [离线 HTML 报告](Judge实验手册.html)

## 复核与复现

若下一轮复审需要同时关注推导和解集，本轮结果不足以直接替换人工指令。推导题通过数从 4/6 降为 3/6，措辞专项中四种作答全部判对的方程从 8/12 降为 2/12。下一轮可把已用样本作为回归集，另留未参与开发的题检验泛化。

```bash
python verify.py --lexical
python audit.py --check
python wording.py --check
python report.py --check
python -m unittest discover -s tests -v
```

以上命令核对归档预测、选优记录、逐题统计及 HTML 报告。重新推理需要 [DSPy 与 llama-cpp-python](requirements.txt) 和约 639 MB 的 [Qwen3-0.6B Q8_0 模型](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)。[复现指南](docs/reproduction.md)包含模型校验、单题推理与完整搜索命令。

| 模块 | 入口 |
|---|---|
| 题库与划分 | [cases.py](cases.py)、[samples.jsonl](samples.jsonl)、[holdout.py](holdout.py) |
| 本地推理与指令搜索 | [local_engine.py](local_engine.py)、[run.py](run.py)、[isolate.py](isolate.py) |
| 评分、审计与报告 | [compare.py](compare.py)、[verify.py](verify.py)、[audit.py](audit.py)、[report.py](report.py) |
| 措辞专项 | [wording.py](wording.py)、[预测与运行清单](experiments/wording/) |

本项目使用自编题与均衡初审标签，评估二元复审决策。题目未经独立双人仲裁，单模型、单次搜索的结果无法估算真实作业中的误判率、解释质量或部署收益。仓库不含学生记录、机构资料或模型权重。

[MIT 许可](LICENSE) · [贡献指南](CONTRIBUTING.md)

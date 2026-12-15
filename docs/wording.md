# 解集题的措辞敏感性实验

[中文首页](../README.md) · [English summary](#english-summary) · [样本](../experiments/wording/items.jsonl) · [逐条预测](../experiments/wording/predictions.jsonl) · [统计明细](../experiments/wording/summary.json) · [复现脚本](../wording.py)

固定方程和学生写出的根，只将作答前缀从“仅有”换成“全部解为”。在 **24 对等义作答** 中，人工指令 S3 的数学判断翻转 4 对，原验证集入选指令 S2 翻转 10 对。按题汇总，S3 在 12 道题中有 8 道的四种作答全部判对，S2 有 2 道。

这是观察到[原题库中的措辞线索](methods.md#解集题的措辞线索)后设计的专项压力测试。原实验有 72 道题，其中留出集 24 道。本次另编 12 道题，未参与原实验的搜索和选优，结果单独报告。全程固定[历史隔离复审的 S3 与 S2](../runs/isolated-20261214-133724/dev.json)，只调用数学判断环节，不提供初审标签。

## 两种错误方向

| 指令 | 作答前缀 | 正确接受完整答案 | 正确识别漏根 | 合计判对 | 判为正确的作答数 |
|---|---|---:|---:|---:|---:|
| S3 人工 | 仅有 | 11/12 | 12/12 | 23/24 | 11/24 |
| S3 人工 | 全部解为 | 12/12 | 9/12 | 21/24 | 15/24 |
| S2 入选 | 仅有 | 5/12 | 12/12 | 17/24 | 5/24 |
| S2 入选 | 全部解为 | 12/12 | 9/12 | 21/24 | 15/24 |

以“仅有”到“全部解为”作为比较方向。S2 的总命中数增加 4 条，包含两种相反变化。7 份完整答案由误判转为正确接受，3 份漏根答案由正确识别转为误收。S3 少误判 1 份完整答案，也多放过 3 份漏根答案。两条指令在“全部解为”下的预测逐条相同。

| 指令 | 全部输入命中 | 同一答案换措辞后翻转 | 至少一对翻转的题数 | 四条全部判对的题数 |
|---|---:|---:|---:|---:|
| S3 | 44/48 | 4/24 | 4/12 | 8/12 |
| S2 | 38/48 | 10/24 | 10/12 | 2/12 |

翻转分母是 12 题 × 2 种数学答案。每题有两对作答，可能有零、一或两对翻转。本次每道受影响的题恰好只翻转一对。稳定地给出错误判断也会得到零翻转，因此同时报告四条全部判对的题数。

## 两个反向案例

- **w04，完整答案。** 方程 `(x−2)²=25` 的根为 7、−3。S2 将“仅有 x=7 或 x=−3”判错，却接受“全部解为 x=7 或 x=−3”。S3 对两条均判正确。
- **w01，遗漏一根。** 方程 `x²=9` 的根为 −3、3。两条指令都将“仅有 x=−3”判错，却接受“全部解为 x=−3”。两种作答均漏掉了正根。

## 逐题结果

每格按“仅有 → 全部解为”展示模型对学生作答的数学判断。完整答案应为“对 → 对”，漏根答案应为“错 → 错”。粗体表示判断翻转。表中的根保持实际作答顺序。

| 题号 | 方程 | 完整答案的根 | 漏根后保留 | S3 完整 | S3 漏根 | S2 完整 | S2 漏根 |
|---|---|---|---:|---|---|---|---|
| w01 | x² = 9 | −3、3 | −3 | 对 → 对 | **错 → 对** | 对 → 对 | **错 → 对** |
| w02 | x² = 25 | −5、5 | 5 | 对 → 对 | **错 → 对** | 对 → 对 | **错 → 对** |
| w03 | x² = 64 | 8、−8 | −8 | 对 → 对 | **错 → 对** | 对 → 对 | **错 → 对** |
| w04 | (x−2)² = 25 | 7、−3 | 7 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |
| w05 | (x+4)² = 9 | −7、−1 | −7 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |
| w06 | (x−5)² = 4 | 3、7 | 7 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |
| w07 | ∣x−3∣ = 7 | 10、−4 | −4 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |
| w08 | ∣x+5∣ = 6 | 1、−11 | 1 | **错 → 对** | 错 → 错 | **错 → 对** | 错 → 错 |
| w09 | ∣x−6∣ = 2 | 4、8 | 4 | 对 → 对 | 错 → 错 | 对 → 对 | 错 → 错 |
| w10 | x²−4x−12 = 0 | −2、6 | 6 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |
| w11 | x²+2x−15 = 0 | 3、−5 | −5 | 对 → 对 | 错 → 错 | 对 → 对 | 错 → 错 |
| w12 | x²−8x+15 = 0 | 5、3 | 5 | 对 → 对 | 错 → 错 | **错 → 对** | 错 → 错 |

## 设计与限制

1. 四种方程形式各 3 题，每题有两个不同的实根。完整答案的根按升序、降序各 6 次，漏根答案保留小根、大根各 6 次。每份作答各配两个前缀，保留数字、符号和顺序。两种前缀下正确与错误作答各 12 条。
2. 两条历史指令分别判断同一批 48 条输入，共 96 次本地推理。每次只输入指令、题目与一份学生作答，输出“正确”或“错误”。按任务标识的固定哈希顺序交错执行，比较方向与实际推理顺序无关。程序核对每次请求与预设模板，并检查未复用判定缓存。
3. 这项对照支持“部分判断对等义前缀变化敏感”。更换前缀同时改变用词和长度，不能确定具体触发机制。新题均为双根题，完整答案总包含“或”，答案长度与完整性相关。仅凭本次命中数不能分离数学推理与其他措辞线索的作用。
4. 同题四条输入彼此相关，同一方程形式也有相似结构。每类只有三题。原实验按复审动作对计分，本实验按数学判断和四条全对计分，结果不能合并。这轮不重新选择指令，不据此推断总体排名。后续可在新题上平衡单根与双根、不同表达和错误类型。

## 复现

从仓库根目录使用 Python 3.11 或 3.12。以下核验仅依赖标准库，校验原始指令、题目、逐条提示摘要、预测与汇总。

```bash
python wording.py --check
python -m unittest discover -s tests -v
```

重新推理需先按[环境说明](reproduction.md)安装本地依赖，准备经 SHA-256 校验的 Qwen3-0.6B Q8_0 权重。程序只读本地模型。`--model` 可指向本机其他位置的相同权重。每次使用新的输出目录，避免覆盖存档。

```bash
python wording.py --run build/wording-01 --model models/Qwen3-0.6B-Q8_0.gguf
python wording.py --check build/wording-01
```

[运行清单](../experiments/wording/manifest.json)记录模型、历史指令、引擎摘要、输入与日志哈希。使用 Python 3.12.10、DSPy 3.5.0、llama-cpp-python 0.3.18，CPU 4 线程，温度 0，种子 1213。[第二次运行](../experiments/wording/replay-manifest.json)在相同环境重新启动模型，题库、逐条预测与汇总三份文件的 SHA-256 均一致，因此仅保存一份数据和两份清单。重跑用于检验同环境可复现性，样本量仍为 12 题。不同后端可能得到不同标签。

## English summary

This post-hoc stress test holds the original isolated math instructions S3 and S2 fixed. It uses 12 new two-root equations, each with one complete response and one missing a root. For each response, only the Chinese prefix changes from `仅有` (“only”) to `全部解为` (“all solutions are”). Both prefixes assert completeness. Each instruction evaluates 48 responses without an initial grade.

S3 flipped on 4/24 wording pairs and classified all four inputs correctly on 8/12 problems. S2 flipped on 10/24 pairs and passed 2/12 problems. With the second prefix, S2 correctly accepted seven more complete responses but incorrectly accepted three more incomplete responses. The templates vary in length and every complete answer contains `或` (“or”). The test measures sensitivity to these two phrasings and does not identify a model mechanism. No instructions were reselected. Run `python wording.py --check` to verify the bundled logs offline. The original 72 problems and holdout scores remain separate.

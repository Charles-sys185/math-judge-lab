# Math Judge Lab · 数学判题复审的配对评测

[English](README.en.md) · [评测方法](docs/methods.md) · [数据接入](docs/integration.md) · [复现指南](docs/reproduction.md) · [逐题结果](docs/paired.json)

本项目评估数学作业批改中的**复审决策**。对同一道题和同一份作答，分别构造“正确”和“错误”两种初审标签，检验复审系统能否认可正确初审、纠正错误初审。仓库提供自编题、两轮本地推理日志、DSPy 指令搜索程序和可独立使用的离线评分工具。

**在 24 道留出题上，直接复审漏检了全部 24 条初审错误。** 将数学判断与初审标签比对分开后，人工指令有 15 道题的两次复审均正确。保持这一流程，只替换验证集选出的指令，成对正确数变为 17 道，其中 5 道由错转对、3 道由对转错。

![留出集三组对照、逐题变化和各题型成对正确数](docs/replay.png)

[离线 HTML 报告](Judge实验手册.html)包含候选指令、筛选成绩和全部留出题的逐条判定，下载后可用浏览器打开。

[后续实验 · 解集题措辞敏感性](docs/wording.md) 使用 12 道新题，固定原有两条指令。仅把作答前缀“仅有”换为“全部解为”，人工指令 S3 有 4/24 对判断翻转，入选指令 S2 有 10/24 对翻转。S2 少误判 7 份完整答案，同时多接受 3 份漏根答案。运行 `python wording.py --check` 可离线复核逐题日志。该实验单独计分。

## 实验设计

```mermaid
flowchart LR
    Q[固定题目与作答] --> D[直接复审]
    I[两种初审标签] --> D
    Q --> M[独立判断数学正误]
    M --> C[程序比对标签]
    I --> C
    D --> R[认可或纠正初审]
    C --> R
    R --> E[逐条计分与逐题配对]
    G[独立参考标签] --> E
```

- **直接复审**将题干、作答、初审标签一并提供给模型。模型输出 `A`（认可初审）或 `B`（纠正初审）。
- **隔离复审**仅向模型提供题干和作答。程序将数学判断与两种初审标签分别比对，生成两条复审记录。两条记录共享一次数学判断。
- **指令筛选**使用 Qwen3-0.6B Q8_0 生成候选并执行判定。DSPy COPRO 在搜索集生成和评价候选，验证集按标签命中数选优。模型权重固定。测试集仅用于报告结果。

72 道自编题覆盖运算、等价变形、解集和步骤推导。搜索集、验证集、首轮测试集各 16 题。首轮测试后引入隔离复审，另设 24 道留出题，同题比较三组配置。详见[实验方法与计分示例](docs/methods.md)。

## 留出集结果

| 复审方式 | 成对正确 / 题 | 复审正确 / 条 | 漏检 / 错误初审 | 误报 / 正确初审 |
|---|---:|---:|---:|---:|
| 直接复审 · 人工指令 | 0/24 | 23/48 | 24/24 | 1/24 |
| 隔离复审 · 人工指令 S3 | 15/24 | 30/48 | 9/24 | 9/24 |
| 隔离复审 · 入选指令 S2 | 17/24 | 34/48 | 7/24 | 7/24 |

直接复审与隔离复审同时改变输入、指令、输出词表和决策规则。只有后两组可以比较同一流程下的指令差异。S2 在运算、等价、解集三类各多答对 1 题，在推导类少答对 1 题。对结果发生变化的 8 道题进行双侧精确符号检验，得到 `p = 0.7265625`。本次结果不足以确认指令带来稳定增益。

[留出集及参考依据](runs/isolated-20261214-133724/fresh_questions.json) · [候选验证记录](runs/isolated-20261214-133724/dev.json) · [入选指令](runs/isolated-20261214-133724/selected.json) · [三组预测](runs/isolated-20261214-133724/test.json)

## 快速开始

**离线复算**使用 Python 3.11 或 3.12 标准库。克隆后无需下载权重或配置模型服务。

```bash
git clone https://github.com/Charles-sys185/math-judge-lab.git
cd math-judge-lab
python verify.py
python audit.py --check
python report.py --check
python -m unittest discover -s tests -v
```

**比较自有预测**使用一题一行的 JSONL 文件，包含作答真值和两组系统在两种初审标签下的决策。小型示例用于验证计分规则。输出包括漏检、误报、分题型结果和逐题变化。字段定义、输入校验及指标扩展见[数据接入](docs/integration.md)。

```bash
python compare.py --input examples/pairs.jsonl --json build/comparison.json
python compare.py --run runs/isolated-20261214-133724
```

**重新推理**需要 [DSPy 与 llama-cpp-python](requirements.txt)、本地 CPU 后端和约 639 MB 的 [Qwen3-0.6B Q8_0 权重](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)。[复现指南](docs/reproduction.md)列出依赖安装、模型校验、单题推理、两轮搜索和报告生成命令。

## 仓库结构

| 路径 | 内容 |
|---|---|
| [cases.py](cases.py) · [samples.jsonl](samples.jsonl) · [holdout.py](holdout.py) | 题目、参考真值、标签构造和数据划分 |
| [local_engine.py](local_engine.py) · [run.py](run.py) · [isolate.py](isolate.py) | 推理适配器、直接复审与隔离复审 |
| [runs/](runs/) | 配置、指令生成记录、候选评分和逐条预测 |
| [verify.py](verify.py) · [audit.py](audit.py) · [compare.py](compare.py) | 运行核查、逐题审计与外部预测评分 |
| [report.py](report.py) · [tests/](tests/) | 离线报告生成器与回归测试 |

## 适用范围

本项目是使用 AI 编程辅助完成的个人实验。样本均为自编题，初审标签按设计均衡分布。仅评估二元复审动作，未评估解释质量、部分得分、弃权或真实学生作业上的表现。单模型、单次搜索的结果不支持部署或收益判断。

**措辞线索。** 事后在 18 道解集题上，仅凭作答中是否出现“仅有”就能判对 16 道，包括留出集的 5/6 道。该规则没有参与模型选优，无法据此判断模型是否使用了相同线索。运行 `python verify.py --lexical` 可按划分复算，详见[局限与对照设计](docs/methods.md#解集题的措辞线索)。

代码采用 [MIT 许可](LICENSE)。仓库不包含模型权重、学生记录或机构内部资料。[贡献指南](CONTRIBUTING.md)

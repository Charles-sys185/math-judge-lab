# 离线复算与本地推理

[中文首页](../README.md) · [English instructions](#reproduction-notes) · [评测方法](methods.md) · [数据接入](integration.md)

所有命令均在仓库根目录运行。Python 3.11 或 3.12，保留解释器断言。默认报告和下列核验结果对应仓库内的两份运行快照。

## 1. 离线复算

```bash
python verify.py
python verify.py --lexical
python audit.py --check
python wording.py --check
python report.py --check
python -m unittest discover -s tests -v
```

此路径仅使用标准库，不加载推理后端。核验指标与选优过程依赖已保存的预测，无法证明底层推理在另一台机器上逐字一致。

| 命令 | 输入和预期结果 |
|---|---|
| `verify.py` | 分别检查最新完成的直接、隔离运行。核对样本摘要、标签、记录归属、混淆矩阵和入选结果。原始快照应显示 P3 命中 16 条、S2 命中 34 条 |
| `verify.py --lexical` | 对解集题执行事后关键词检查，分别命中 4/4、3/4、4/4、5/6 |
| `audit.py --check` | 固定读取 `isolated-20261214-133724`，与 [docs/paired.json](paired.json) 比较。预期 5 题转对、3 题转错 |
| `wording.py --check` | [单独的措辞专项](wording.md)核对 96 条预测与运行摘要，预期 S3 和 S2 的翻转数分别为 4/24 和 10/24 |
| `report.py --check` | 根据两类运行各自最新结果重新渲染，逐字比较本地 HTML，不写入磁盘 |
| `unittest` | 覆盖配对、输入错误、运行结果与报告生成 |

`verify.py`、`audit.py`、`compare.py --run` 和报告生成器使用同一套归档校验。程序核对固定题目和参考动作、每个预测的 ID 和题型、同题两条记录共享的数学判定、搜索与验证的候选关联及最终入选指令。所有展示分数均依据逐条记录重算校对。缺失任务、重复 JSON 键、判定冲突或汇总不符会中止运行。校验仅检查内容的一致性，无法鉴别整套文件是否被协同改写。

多次推理后，可显式指定两份归档以核对仓库内的报告。

```bash
python report.py --direct runs/20261214-131033 --isolated runs/isolated-20261214-133724 --check
```

## 2. 依赖和模型

仅在需要生成新预测时安装。依赖与模型下载需要联网，判定和指令生成使用本地 CPU。安装包列表见 [requirements.txt](../requirements.txt)，归档环境见 [versions.txt](../versions.txt)。

```bash
python -m venv .venv
```

Windows PowerShell 激活命令为 `.\.venv\Scripts\Activate.ps1`，macOS 或 Linux 使用 `source .venv/bin/activate`。在已激活的环境中执行下列命令。

```bash
python -m pip install -r requirements.txt
python download_model.py
```

- 直接依赖为 DSPy 3.5.0、llama-cpp-python 0.3.18 和 requests。CPU 后端需兼容本机指令集。若无适配的二进制包，源码构建需 CMake 和 C++ 编译环境。
- [下载脚本](../download_model.py)校验 `models/Qwen3-0.6B-Q8_0.gguf` 的长度（639,446,688 字节）与 SHA-256。连接中断后可复用 `.part` 文件。已有同名文件但校验不符时程序停止。模型使用条款见 [Qwen 模型卡](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)。
- [本地引擎](../local_engine.py)采用 2,048 token 上下文、4 个 CPU 线程和受限标签解码，禁止非法标签参与计分。不同后端、浮点实现和依赖版本可能改变新候选和预测。

## 3. 单题复现和完整运行

```bash
python demo.py 3
python demo.py 6
python run.py
python isolate.py
python verify.py
python report.py --output build/report.html
python report.py --output build/report.html --check
```

`demo.py` 从最新完成的隔离运行加载入选指令，调用本地模型生成指定题的预测。可选题号 1–24。示例 03 和 06 在归档中分别对应转对和转错。若在新测试集上做正式比较，先锁定配置再查看该集输出。

[run.py](../run.py) 写入 `runs/YYYYMMDD-HHMMSS/`，[isolate.py](../isolate.py) 写入 `runs/isolated-YYYYMMDD-HHMMSS/`。两者会按 [cases.py](../cases.py) 重新导出 `samples.jsonl`。原题库不变时导出内容相同。自有数据可通过 [compare.py](../compare.py) 接入，避免修改归档题库。

每个完成的运行包含以下文件。

| 文件 | 用途 |
|---|---|
| `config.json`、`run_stats.json` | 数据摘要、模型摘要、推理和搜索配置、调用次数与耗时 |
| `generation.json`、`candidates.json` | 生成请求、输出及去重后的搜索成绩 |
| `dev.json`、`selected.json` | 验证成绩和最终入选指令 |
| `test.json` | 每组配置的逐条预测及汇总 |
| `fresh_questions.json` | 仅隔离运行保存，包含留出题与标注依据 |

报告默认按目录名排序，读取两类各自最新且含 `run_stats.json` 的目录。若运行时间早于归档目录时间，或存在多轮不同配置，使用 `--direct`、`--isolated` 显式指定两份目录。`--output` 指定独立报告路径，省略时写入根目录的 `Judge实验手册.html`。新实验的逐题比较使用 `python compare.py --run` 加目标隔离运行目录。同一次运行内比较人工与入选指令。

## Reproduction notes

Run the command blocks above from the repository root with Python 3.11 or 3.12 and assertions enabled. Section 1 uses the standard library only. It verifies saved predictions, expected selections (P3 and S2), the archived ledger and the HTML. `verify.py --lexical` reports the post-hoc keyword counts on solution-set items. `audit.py --check` always targets the archived holdout. `verify.py` and the default report choose the latest completed directory of each type by name. Use explicit report directories to verify a specific pair.

Every saved-run consumer checks complete task coverage, reference metadata, shared math decisions, score summaries and the validation winner. Invalid or duplicate data aborts the operation before writing an output. Internal consistency checks cannot authenticate an entire rewritten archive.

For fresh inference, create and activate a virtual environment, using `.\.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on macOS and Linux. Execute sections 2 and 3. Dependency installation and the checked model download require network access. CPU inference stays local. A source build of llama-cpp-python may require CMake and a C++ compiler. Verify backend compatibility before comparing runs.

`demo.py` reruns one item with the most recent isolated selection. Each search writes a timestamped directory under `runs/` and regenerates `samples.jsonl` from the authored problem bank. Save fresh reports with `--output` to retain the original HTML. Use `compare.py --run` with a completed isolated directory to examine its own paired changes. Inference variation can change the selected candidate and final metrics.

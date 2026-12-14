# Math Judge Lab

**一个复审模型会不会顺着初审说？** 用同一道数学题、同一份作答，翻转初审标签。理想的复审结果也应当随之翻转。模型如果永远点头，任务准确率仍有 50%，但没有任何一题能通过双向检查。

![实验概览](docs/replay.png)

[English guide](docs/methods.md) · [逐题变化](docs/paired.json) · [选中指令](runs/isolated-20261214-133724/selected.json) · [复现实验手册](Judge实验手册.html)

## 先核验，再决定要不要下载模型

在 Python 3.11–3.12 下，从仓库根目录运行。前三条检查仅用标准库，不联网。下载仓库后可直接双击本地 HTML 查各轮候选与逐题记录。

~~~bash
git clone https://github.com/Charles-sys185/math-judge-lab.git
cd math-judge-lab
python verify.py
python audit.py --check
python -m unittest discover -s tests -v
~~~

## 实验设计

| 比较 | 首轮判断看见什么 | 新留出集复审正确数 |
|---|---|---:|
| 直接复审，人工指令 | 题目、学生作答、初审标签 | 23 / 48 |
| 隔离复审，人工指令 | 题目与作答，判完后由程序核对初审 | 30 / 48 |
| 隔离复审，DSPy 选中指令 | 输入、解码与核对程序固定，仅指令变化 | 34 / 48 |

72 道自编题涵盖运算、等价、解集、推导。每题正反两种初审，按题干拆成 16 道搜索、16 道验证、16 道首测、24 道新留出。第一轮测试后才改评审结构，第二轮另外出题验收。**仅后两行能比较同一结构下的指令效果**。按原题看，15/24 到 17/24，修复 5 题同时退化 3 题。题量小且单次运行，暂不支持稳定提升的结论。

~~~mermaid
flowchart LR
    A[Manual task instruction] --> B[DSPy COPRO]
    B --> C[Exact match on search]
    C --> D[Rank on dev]
    D --> E[Lock instruction]
    E --> F[Held-out pairs]
    F --> G[Review fixes and regressions]
~~~

**复核 03 和 06**。在 [测试日志](runs/isolated-20261214-133724/test.json) 查 fresh-03-T、fresh-03-F，接着查 fresh-06。逐个核对题目、模型数学判断和最终复审标签。A 表示认可初审，B 表示需要纠正。初审错是正类，误报与漏检分别以真实初审正确和错误为分母。

## 从零运行 DSPy

~~~bash
python -m venv .venv
# Windows PowerShell 使用 .\.venv\Scripts\Activate.ps1
# macOS / Linux 使用 source .venv/bin/activate
python -m pip install -r requirements.txt
python download_model.py
python demo.py 3
python demo.py 6
python run.py
python isolate.py
python verify.py
python report.py
~~~

本地 Qwen3-0.6B Q8_0，约 639 MB。下载器检查长度和 SHA-256，模型许可见[原模型卡](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF)。参考运行环境见 [versions.txt](versions.txt)，CPU 后端需兼容本机指令集，缺少 wheel 时需要 CMake 和 C++ 编译环境。新运行写入时间戳目录，report.py 会更新本地手册，audit.py 固定审计仓库自带的留出集快照。

- [local_engine.py](local_engine.py) 连接 llama.cpp，限制标签解码。提案温度 0.8，判题温度 0，种子 1213。相同调用命中缓存，反向标签共享隔离判定。
- [run.py](run.py) 与 [isolate.py](isolate.py) 实现直接与隔离两种判定。COPRO 宽度 3、深度 2，人工种子加 5 次生成，候选去重后按验证集命中数重排，同分优先人工指令，再看搜索分。测试集不参与重排。
- [verify.py](verify.py) 检查数据摘要、划分、标签、混淆矩阵、选优、逐题结果。运行时请保留 Python 断言。推理的浮点误差、依赖和平台差异可能改变新一轮输出。

这是用 AI 编程辅助搭建的个人方法复现。只评复审标签，不给解释质量打分。示例、规则和数据均为独立练习，不含学生原始作答、机构模板、密钥或权重。代码采用 [MIT](LICENSE)。

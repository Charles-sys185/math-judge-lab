# Math Judge Lab · Paired evaluation of math grading audits

[中文](README.md) · [Methodology](docs/methods.md) · [External predictions](docs/integration.md) · [Reproduction](docs/reproduction.md) · [Per-item results](docs/paired.json)

This repository evaluates a second-pass grader that must accept a correct initial grade and flag an incorrect one. For a fixed response such as `1/2 + 1/4 = 2/6`, the auditor should reject a positive grade and accept a negative grade. A pair passes only if both decisions are correct. Always accepting would give 50% task accuracy and zero passing pairs.

## Quick start

Python 3.11 and 3.12 can score saved predictions with the standard library. The first comparison below uses the archived DSPy run. The second uses separate exports from a synthetic six-item fixture with a timeout and a shared omission.

```bash
# From the project root
python compare.py --run runs/isolated-20261214-133724 --json build/holdout.json
python compare.py --manifest examples/manifest.jsonl --before examples/before.jsonl --after examples/after.jsonl --allow-partial --json build/comparison.json
```

The scorer joins predictions by item and initial grade. Omit `--allow-partial` to reject any incomplete item, the default. With the flag, the fixture compares only the four complete items out of six. Inspect `coverage` and `excluded` alongside scores. The two systems each pass 2/4 pairs, gaining one arithmetic item and losing one solution-set item. The `review` list identifies individual misses and false alarms even if a pair fails in both versions. Use a new output path for each run. [Input schema and worked example](docs/integration.md#external-prediction-contract)

The two excluded items are the entire derivations slice. With both systems' observed decisions held fixed, the full six-item change could range from two fewer passes to one extra pass. Read `completion_bounds` for each topic, including slices with zero joint coverage. These bounds describe possible completions of missing outputs, not sampling uncertainty. [Worked calculation](docs/integration.md#external-prediction-contract)

## Qwen3-0.6B instruction experiment

**The direct audit missed all 24 incorrect grades on the final holdout.** A pipeline that assessed the mathematics independently and compared labels in code passed 15 of 24 pairs with a manually written instruction. Replacing only that instruction with the validation winner yielded 17 passing pairs. Five items improved and three regressed.

![Held-out performance, paired changes and results by topic](docs/replay.png)

The [offline HTML report](Judge实验手册.html) is in Chinese. Open the downloaded file locally to inspect candidates, validation scores and the decisions for each held-out item.

[Follow-up study on wording sensitivity](docs/wording.md#english-summary) uses 12 new solution-set problems. Changing only the response prefix flipped 4/24 decisions under manual S3 and 10/24 under selected S2. S2 accepted seven more complete answers and three more answers with a missing root. This post-hoc test is scored separately. Run `python wording.py --check` to verify the logs offline.

## Design

```mermaid
flowchart LR
    Q[Problem and response] --> D[Direct audit]
    I[Opposite initial grades] --> D
    Q --> M[Independent math judgment]
    M --> C[Compare labels in code]
    I --> C
    D --> R[Accept or flag]
    C --> R
    R --> E[Task and pair metrics]
    G[Reference actions] --> E
```

- **Direct audit.** The model reads the problem, response and initial grade. Its output is `A` to accept the grade or `B` to flag it.
- **Isolated audit.** The model sees the problem and response. Python compares a single math judgment with each initial grade. Both audit tasks share the same judgment.
- **Instruction selection.** One local Qwen3-0.6B Q8_0 model proposes instructions and performs the audits. DSPy COPRO uses the search split to generate and score candidates. Exact matches on the validation split determine the winner. The model weights stay fixed and neither test split selects instructions.

The 72 authored problems cover arithmetic, equivalence, solution sets and derivations. Search, validation and initial test each use 16 items. The isolated design was introduced after reviewing the first test. The three configurations below ran on the same 24 additional items.

## Final holdout

| Configuration | Pairs passed | Correct audits | Missed / incorrect grades | False alarms / correct grades |
|---|---:|---:|---:|---:|
| Direct · manual | 0/24 | 23/48 | 24/24 | 1/24 |
| Isolated · manual S3 | 15/24 | 30/48 | 9/24 | 9/24 |
| Isolated · selected S2 | 17/24 | 34/48 | 7/24 | 7/24 |

The direct and isolated pipelines differ in inputs, instructions, output vocabulary and decision logic. Only the two isolated rows support a comparison of instructions under a fixed pipeline. S2 gained one item each in arithmetic, equivalence and solution sets, and lost one in derivations. The two-sided exact sign test on eight changed items gives `p = 0.7265625`. This run provides insufficient evidence of a repeatable gain.

[Holdout references](runs/isolated-20261214-133724/fresh_questions.json) · [Validation logs](runs/isolated-20261214-133724/dev.json) · [Selected instruction](runs/isolated-20261214-133724/selected.json) · [Predictions](runs/isolated-20261214-133724/test.json)

## Verify archived results

**Offline verification** requires only the Python 3.11 or 3.12 standard library. After cloning, these commands run locally without model weights.

```bash
python verify.py --lexical
python audit.py --check
python wording.py --check
python report.py --check
python -m unittest discover -s tests -v
```

**Already aligned predictions** can use one JSONL row per item with the reference and both systems’ audit decisions. This mode cannot detect items omitted before export. See the [input contract](docs/integration.md#already-aligned-files).

```bash
python compare.py --input examples/pairs.jsonl --json build/aligned.json
```

**Local inference** requires [DSPy and llama-cpp-python](requirements.txt), a compatible CPU backend and the [Qwen3-0.6B Q8_0 checkpoint](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) of about 639 MB. The [reproduction guide](docs/reproduction.md) covers installation, checksum validation, single-item inference, both searches and report generation.

## Repository map

| Files | Purpose |
|---|---|
| [cases.py](cases.py) · [samples.jsonl](samples.jsonl) · [holdout.py](holdout.py) | Authored items, references, paired labels and splits |
| [local_engine.py](local_engine.py) · [run.py](run.py) · [isolate.py](isolate.py) | Local inference, direct audits and isolated audits |
| [runs/](runs/) | Configurations, generated candidates, scores and predictions |
| [verify.py](verify.py) · [audit.py](audit.py) · [compare.py](compare.py) | Run verification, paired analysis and external scoring |
| [report.py](report.py) · [tests/](tests/) | Offline report generation and regression tests |

## Scope

This independent experiment used AI-assisted programming. Opposite initial grades are equally frequent by construction. The evaluation covers binary audit actions on authored problems. It does not measure explanation quality, partial credit, abstention or performance on actual student work. A single model and search seed cannot establish deployment readiness.

**Lexical cues.** A post-hoc rule based solely on the presence of `仅有` (“only”) in the response classified 16/18 solution-set items correctly, including 5/6 on the final holdout. This rule did not select instructions. The result cannot establish whether the model used the cue. Run `python verify.py --lexical` to reproduce the split counts.

The code is available under the [MIT license](LICENSE). Model weights, student records and proprietary material are excluded. [Contributing](CONTRIBUTING.md)

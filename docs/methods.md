# What did the optimizer actually change?

The first run takes problem, work and an initial label. The audit target is whether to accept that label. The second run hides the label while the model assesses the mathematics, then compares the result with the initial label in Python. A is accept, B is correct the label. B is the positive class. Invalid outputs are not valid labels. The constrained classifier does not produce free-form reasoning.

| Comparison on the new set | Correct tasks | What varies |
|---|---:|---|
| Direct audit, manual | 23/48 | Prompt, output vocabulary and pipeline differ from isolation |
| Isolated, manual | 30/48 | Same wrapper and decision rule as next row |
| Isolated, COPRO selection | 34/48 | Task instruction only |

These figures come from [test.json](../runs/isolated-20261214-133724/test.json). Both flips of each question share a mathematical decision under isolation. We therefore compare exact pairs across **24** stems. 5 changed to correct, 3 regressed. With 8 discordant stems, the two-sided exact sign test gives 0.7265625. Even a small p-value here could not turn a convenience set into a deployment estimate. No training updates, latency savings, generalization claim or human agreement is implied.

## Failure review

1. Read the initial label and the reference truth for fresh-03 and fresh-06 in [the fresh set](../runs/isolated-20261214-133724/fresh_questions.json).
2. Match by ID across the three methods. Check both flipped labels. [The ledger](paired.json) records changes at stem level.
3. Preserve both improvements and regressions for future development. Any later comparison after seeing them requires a newly frozen test set. During a full rerun, compare the generated run to its own baseline, never mix new and original predictions.

## Protocol

16 search + 16 dev + 16 initial test + 24 fresh = 72 authored stems. The second design was motivated by the first run. The new 24 are separate from those first 48. Candidate generator and judge share a small model. The reference labels are authored from known arithmetic. Every optimization trial is scored by exact label match, not another model. Use the frozen test only for reporting. No real student records.

Consider a multi-seed rerun, hidden reference adjudication and a separate reason-quality rubric before extending to education. Calibration, abstention and invalid-output coverage need a richer output schema. An accuracy gain in this lab is insufficient to justify student-facing feedback.

References: [DSPy COPRO](https://dspy.ai/3.4.1/api/optimizers/COPRO/), [LLM-as-a-Judge limitations](https://arxiv.org/abs/2306.05685), [Qwen weights and licensing](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF).

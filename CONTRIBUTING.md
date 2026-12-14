# Contributing

Use Python 3.11 or 3.12. Run the [offline checks](README.en.md#quick-start) from a clean checkout. The scoring and verification paths depend only on the standard library.

## Evaluation changes

- Define the unit of analysis, denominator, invalid-output policy and expected result for each new metric. Add a hand-checkable fixture and regression test.
- Keep each problem and its two grades within one split. Record the model revision, adapter, sampling settings, evaluation split and per-topic failures for any new run.
- Preserve archived predictions and distinguish observed outputs from synthetic scoring fixtures. Report changes should be reproducible with `python report.py` and pass `python report.py --check`.

## Data handling

Use authored or explicitly licensed fixtures. Exclude credentials, personal information, student submissions, private logs, model weights and proprietary materials. Report any accidental disclosure privately to the repository owner.

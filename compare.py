"""Compare two audit systems on paired JSONL records or a saved isolated run."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from audit import paired
from verify import load_run, parse_json


def unpack(rows):
    """Build the two task logs from a single shared reference per stem."""
    left, right = [], []
    seen = set()
    for num, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not all(
            isinstance(row.get(k), str) and row[k].strip() for k in ("stem", "topic")
        ):
            raise ValueError(f"row {num}: expected nonempty stem and topic")
        if type(row.get("truth")) is not bool:
            raise ValueError(f"row {num}: truth must be a JSON boolean")
        stem = row["stem"]
        if stem in seen:
            raise ValueError(f"row {num}: duplicate stem {stem}")
        seen.add(stem)
        for key, log in (("before", left), ("after", right)):
            out = row.get(key)
            if not isinstance(out, dict) or set(out) != {"正确", "错误"}:
                raise ValueError(f"row {num}: {key} requires both initial labels")
            for initial, suffix in (("正确", "-T"), ("错误", "-F")):
                if out[initial] not in ("A", "B"):
                    raise ValueError(f"row {num}: invalid prediction for {key}.{initial}")
                log.append(dict(
                    id=stem + suffix, stem=stem, topic=row["topic"], pred=out[initial],
                    gold="A" if row["truth"] == (initial == "正确") else "B",
                ))
    return left, right


def task_counts(records):
    """Each valid stem contributes one negative and one positive audit task."""
    n = len(records)
    fp = sum(r["gold"] == "A" and r["pred"] == "B" for r in records)
    fn = sum(r["gold"] == "B" and r["pred"] == "A" for r in records)
    return dict(tasks=n, correct=n - fp - fn, FP=fp, FN=fn, fpr=2 * fp / n, fnr=2 * fn / n)


def compare(before, after):
    result = paired(before, after)
    groups = defaultdict(list)
    for item in result["by_stem"]:
        groups[item["topic"]].append(item)
    slices = []
    for topic, items in groups.items():
        a = sum(r["before"] for r in items)
        b = sum(r["after"] for r in items)
        slices.append(dict(topic=topic, stems=len(items), before=a, after=b, net=b - a))
    return {
        "before": task_counts(before),
        "after": task_counts(after),
        "by_topic": slices,
        **result,
    }


def read_input(path):
    def rows():
        with path.open(encoding="utf-8-sig") as file:
            for num, line in enumerate(file, 1):
                try:
                    yield parse_json(line)
                except ValueError as exc:
                    raise ValueError(f"line {num}: {exc}") from exc
    return compare(*unpack(rows()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", type=Path, help="UTF-8 JSONL with one row per stem")
    src.add_argument("--run", type=Path, help="complete isolated run directory with references and logs")
    parser.add_argument("--json", type=Path, help="write the full result to a new file")
    args = parser.parse_args()
    try:
        if args.run:
            test = load_run(args.run, isolated=True)["test"]
            result = compare(test["isolated"]["records"], test["selected"]["records"])
        else:
            result = read_input(args.input)
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            with args.json.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(result, out, indent=2, ensure_ascii=False)
                out.write("\n")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps({k: v for k, v in result.items() if k != "by_stem"},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Compare paired audits from separate exports, joined JSONL or an isolated run."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from audit import paired
from verify import load_run, parse_json

LABELS = ("正确", "错误")
FAILURES = ("timeout", "abstained", "invalid")


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as file:
        for num, line in enumerate(file, 1):
            try:
                yield parse_json(line)
            except ValueError as exc:
                raise ValueError(f"{path} line {num}: {exc}") from exc


def read_manifest(path):
    """The manifest defines the evaluation population independently of inference."""
    refs = {}
    for num, row in enumerate(read_jsonl(path), 1):
        if (not isinstance(row, dict) or set(row) != {"stem", "topic", "truth"}
                or not all(isinstance(row[k], str) and row[k].strip() for k in ("stem", "topic"))
                or type(row["truth"]) is not bool):
            raise ValueError(f"{path} line {num}: expected stem, topic and Boolean truth")
        if row["stem"] in refs:
            raise ValueError(f"{path} line {num}: duplicate stem {row['stem']}")
        refs[row["stem"]] = row
    if not refs:
        raise ValueError("empty manifest")
    return refs


def read_predictions(path, refs):
    """A failed call is a recorded status, never an A or B decision."""
    decisions = {}
    for num, row in enumerate(read_jsonl(path), 1):
        if (not isinstance(row, dict) or set(row) != {"stem", "initial", "pred"}
                or not isinstance(row["stem"], str) or row["stem"] not in refs
                or row["initial"] not in LABELS
                or row["pred"] not in ("A", "B", *FAILURES)):
            raise ValueError(f"{path} line {num}: expected a known stem, initial and valid pred")
        key = row["stem"], row["initial"]
        if key in decisions:
            raise ValueError(f"{path} line {num}: duplicate prediction {key}")
        decisions[key] = row["pred"]
    return decisions


def expected_action(truth, initial):
    return "A" if truth == (initial == "正确") else "B"


def pair_status(truth, outputs):
    """Bound an AND of two audit successes without imputing a failed call."""
    unknown = False
    for label in LABELS:
        if outputs[label] not in ("A", "B"):
            unknown = True
        elif outputs[label] != expected_action(truth, label):
            # An observed error rules out a pass even if the other call failed.
            return "failed"
    return "unknown" if unknown else "passed"


def completion_bounds(counts):
    """Range over all binary completions on the submitted stems, not sampling error."""
    n = sum(counts["before"].values())
    sides = {}
    for name, counter in counts.items():
        low = counter["passed"]
        sides[name] = dict(min_passed=low, max_passed=low + counter["unknown"],
                           failed=counter["failed"], unknown=counter["unknown"])
    low = sides["after"]["min_passed"] - sides["before"]["max_passed"]
    high = sides["after"]["max_passed"] - sides["before"]["min_passed"]
    return dict(stems=n, **sides, net_min=low, net_max=high,
                delta_min=low / n, delta_max=high / n)


def compare_exports(manifest, before, after, *, allow_partial=False):
    """Score common complete pairs and bound the change on the frozen manifest."""
    refs = read_manifest(manifest)
    systems = {key: read_predictions(path, refs)
               for key, path in (("before", before), ("after", after))}
    failures = {name: Counter() for name in systems}
    complete = Counter()
    total = {name: Counter() for name in systems}
    topics = defaultdict(lambda: {name: Counter() for name in systems})
    rows, excluded = [], []
    for stem, ref in refs.items():
        row = ref.copy()
        issues = []
        statuses = {}
        for name, preds in systems.items():
            outputs = {label: preds.get((stem, label), "missing") for label in LABELS}
            row[name] = outputs
            status = pair_status(ref["truth"], outputs)
            statuses[name] = status
            total[name][status] += 1
            topics[ref["topic"]][name][status] += 1
            invalid = [(label, status) for label, status in outputs.items()
                       if status not in ("A", "B")]
            complete[name] += int(not invalid)
            for label, status in invalid:
                failures[name][status] += 1
                issues.append(dict(system=name, initial=label, reason=status))
        if issues:
            excluded.append(dict(stem=stem, topic=ref["topic"], issues=issues,
                                 pair_status=statuses))
        else:
            rows.append(row)
    if not rows:
        raise ValueError(f"no fully paired stems out of {len(refs)}")
    if excluded and not allow_partial:
        raise ValueError(f"{len(excluded)}/{len(refs)} stems incomplete, first: {excluded[0]}. "
                         "Use --allow-partial to score only the common complete subset.")
    coverage = dict(submitted_stems=len(refs), paired_stems=len(rows),
                    paired_fraction=len(rows) / len(refs))
    for name in systems:
        coverage[name] = dict(complete_stems=complete[name],
                              failed_tasks=dict(failures[name]))
    bounds = completion_bounds(total)
    bounds["by_topic"] = [dict(topic=topic, **completion_bounds(counts))
                         for topic, counts in sorted(topics.items())]
    return dict(coverage=coverage, excluded=excluded, completion_bounds=bounds,
                **compare(*unpack(rows)))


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
                    gold=expected_action(row["truth"], initial),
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
    # A pair can fail both times even as one specific action regresses.
    # Retain action-level differences for error triage, including recovered errors.
    candidates = {r["id"]: r["pred"] for r in after}
    review = []
    for r in sorted(before, key=lambda row: row["id"]):
        a, b, gold = r["pred"], candidates[r["id"]], r["gold"]
        if a == b == gold:
            continue
        review.append(dict(
            id=r["id"], stem=r["stem"], topic=r["topic"], gold=gold,
            before=a, after=b, error="FN" if gold == "B" else "FP",
            change="fixed" if b == gold else ("regressed" if a == gold else "persistent"),
        ))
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
        "review": review,
        **result,
    }


def read_input(path):
    return compare(*unpack(read_jsonl(path)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", type=Path, help="UTF-8 JSONL with one row per stem")
    src.add_argument("--run", type=Path, help="complete isolated run directory with references and logs")
    src.add_argument("--manifest", type=Path, help="independent JSONL of expected items and truth")
    parser.add_argument("--before", type=Path, help="baseline predictions for --manifest")
    parser.add_argument("--after", type=Path, help="candidate predictions for --manifest")
    parser.add_argument("--allow-partial", action="store_true",
                        help="explicitly restrict --manifest scoring to common complete pairs")
    parser.add_argument("--json", type=Path, help="write the full result to a new file")
    args = parser.parse_args()
    if args.manifest and not (args.before and args.after):
        parser.error("--manifest requires both --before and --after")
    if not args.manifest and (args.before or args.after or args.allow_partial):
        parser.error("--before, --after and --allow-partial require --manifest")
    try:
        if args.manifest:
            result = compare_exports(args.manifest, args.before, args.after,
                                     allow_partial=args.allow_partial)
        elif args.run:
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
    print(json.dumps({k: v for k, v in result.items() if k not in ("by_stem", "review", "excluded")},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

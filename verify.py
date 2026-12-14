"""Validate completed DSPy runs and reproduce the post-hoc lexical check offline."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from cases import build
from download_model import EXPECTED
from holdout import fresh

BASE = Path(__file__).resolve().parent


def _unique_keys(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError(f"duplicate JSON key {name!r}")
        fields[name] = value
    return fields


def _invalid_number(text):
    raise ValueError(f"invalid JSON number {text}")


def parse_json(text):
    return json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_invalid_number)


def read(folder, name):
    path = folder / (name + ".json")
    try:
        return parse_json(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def latest(independent):
    pattern = ("isolated-" if independent else "") + r"\d{8}-\d{6}"
    folders = [p for p in (BASE / "runs").iterdir()
               if re.fullmatch(pattern, p.name) and (p / "run_stats.json").is_file()]
    if not folders:
        raise FileNotFoundError(f"No completed run matching {pattern}")
    return max(folders)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_config(cfg):
    require(cfg["model_sha256"] == EXPECTED, "unexpected model digest")
    require(isinstance(cfg["dspy"], str) and cfg["optimizer"] == "COPRO", "invalid DSPy configuration")
    for key in ("breadth", "depth", "seed"):
        require(type(cfg[key]) is int, f"invalid {key}")
    for key in ("temperature", "task_temperature"):
        require(type(cfg[key]) in (int, float) and math.isfinite(cfg[key]), f"invalid {key}")


def references(data, isolated):
    cfg = data["config"]
    raw = (BASE / "samples.jsonl").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == cfg["cases_sha256"], "samples.jsonl SHA-256 mismatch")
    samples = [parse_json(line) for line in raw.decode("utf-8").splitlines()]
    require(samples == build(), "samples.jsonl differs from cases.py")
    if isolated:
        digest = hashlib.sha256((BASE / "holdout.py").read_bytes()).hexdigest()
        require(digest == cfg["holdout_sha256"], "holdout.py SHA-256 mismatch")
        require(data["fresh_questions"] == fresh(), "holdout differs from fresh_questions.json")
        samples.extend(data["fresh_questions"])

    splits = defaultdict(dict)
    for q in samples:
        require(type(q["truth"]) is bool, "invalid mathematical reference")
        gold = "A" if (q["initial"] == "正确") == q["truth"] else "B"
        require(q["gold"] == gold, f"invalid reference action for {q['id']}")
        splits[q["split"]][q["id"]] = q
    n = 72 if isolated else 48
    require(len({q["id"] for q in samples}) == n * 2, "unexpected number of reference IDs")
    require(len({q["problem"] for q in samples}) == n, "problem repeated across splits")
    return splits


def check_scores(group, refs, isolated, label):
    """Verify complete task coverage and recompute every exported score."""
    records = group["records"]
    require(isinstance(records, list) and len(records) == len(refs) > 0,
            f"{label}: expected {len(refs)} tasks")
    seen, judgments, counts, hits = set(), {}, Counter(), Counter()
    for r in records:
        key, pred = r["id"], r["pred"]
        require(key in refs and key not in seen, f"{label}: unexpected or repeated ID {key}")
        seen.add(key)
        q = refs[key]
        stem = q["stem"]
        require(all(r[k] == q[k] for k in ("gold", "topic", "stem")),
                f"{label}: reference mismatch for {key}")
        require(pred in ("A", "B"), f"{label}: invalid decision for {key}")
        if isolated:
            value = r.get("math_label")
            require(value in ("正确", "错误"), f"{label}: invalid math_label for {key}")
            require((value == q["initial"]) == (pred == "A"),
                    f"{label}: math_label contradicts decision for {key}")
            require(judgments.setdefault(stem, value) == value,
                    f"{label}: conflicting math judgments for {stem}")
        else:
            require("math_label" not in r, f"{label}: unexpected math_label for {key}")
        counts[q["gold"], pred] += 1
        hits[stem] += int(q["gold"] == pred)

    tp, tn = counts["B", "B"], counts["A", "A"]
    fp, fn = counts["A", "B"], counts["B", "A"]
    n = len(refs)
    expected = dict(n=n, correct=tp + tn, accuracy=(tp + tn) / n, TP=tp, TN=tn, FP=fp, FN=fn,
                    both=sum(v == 2 for v in hits.values()), pairs=len(hits),
                    fpr=fp / (fp + tn), fnr=fn / (fn + tp))
    for key, value in expected.items():
        actual = group["summary"][key]
        require(type(actual) in (int, float) and actual == value,
                f"{label}: inconsistent summary.{key}, expected {value}")


def check_selection(data, splits, isolated):
    cfg = data["config"]
    candidates, dev = data["candidates"], data["dev"]
    stats, generated = data["run_stats"], data["generation"]
    manual = cfg["isolated_manual" if isolated else "manual"]
    require(len(generated) == stats["generations"], "generation count mismatch")
    require(len(candidates) == len(dev) == stats["candidate_count"] > 1, "candidate count mismatch")
    proposed = {g["response"].strip(' "\'“”。') for g in generated}
    ids, instructions = set(), set()
    for c, d in zip(candidates, dev, strict=True):
        cid, text = c["id"], c["instruction"]
        require(isinstance(cid, str) and cid and cid not in ids, "invalid or duplicate candidate ID")
        require(isinstance(text, str) and text.strip() and text not in instructions,
                f"{cid}: invalid or repeated instruction")
        ids.add(cid)
        instructions.add(text)
        require(all(c[k] == d[k] for k in ("id", "instruction", "source", "search_pct")),
                f"{cid}: search and validation metadata differ")
        source = "人工" if text == manual else "模型生成"
        require(c["source"] == source, f"{cid}: instruction source mismatch")
        require(text == manual or text in proposed, f"{cid}: missing from generated proposals")
        check_scores(c, splits["search"], isolated, f"search {cid}")
        check_scores(d, splits["dev"], isolated, f"dev {cid}")
        expected = c["summary"]["accuracy"] * 100
        require(type(c["search_pct"]) in (int, float)
                and math.isclose(c["search_pct"], expected, rel_tol=0, abs_tol=0.005),
                f"{cid}: inconsistent search_pct")
    require(manual in instructions, "manual instruction missing")
    best = max(dev, key=lambda d: (d["summary"]["correct"], d["source"] == "人工", d["search_pct"]))
    require(all(data["selected"][k] == best[k] for k in ("id", "instruction", "source")),
            "selected instruction does not match validation ranking")


def check_tests(data, splits, isolated):
    cfg = data["config"]
    methods = ({"manual": cfg["first_manual"], "isolated": cfg["isolated_manual"]}
               if isolated else {"direct": cfg["direct"], "manual": cfg["manual"]})
    methods["selected"] = data["selected"]["instruction"]
    require(methods.keys() == data["test"].keys(), "unexpected test methods")
    refs = splits["fresh" if isolated else "test"]
    for key, instruction in methods.items():
        result = data["test"][key]
        require(result["instruction"] == instruction, f"test {key}: instruction mismatch")
        check_scores(result, refs, isolated and key != "manual", f"test {key}")


def load_run(folder, isolated):
    """Read one complete run once. All offline consumers use this validated snapshot."""
    folder = Path(folder)
    names = ["config", "run_stats", "generation", "candidates", "dev", "selected", "test"]
    if isolated:
        names.append("fresh_questions")
    data = {k: read(folder, k) for k in names}
    try:
        check_config(data["config"])
        splits = references(data, isolated)
        check_selection(data, splits, isolated)
        check_tests(data, splits, isolated)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError) as exc:
        raise ValueError(f"Invalid run {folder.name}: {exc}") from exc
    return data


def lexical_check():
    """Post-hoc response-only check on the authored solution-set subset, once per stem."""
    result = {}
    for item in build() + fresh():
        if item["topic"] != "解集" or item["initial"] != "正确":
            continue
        bucket = result.setdefault(item["split"], {"correct": 0, "n": 0})
        bucket["correct"] += int(("仅有" not in item["student"]) == item["truth"])
        bucket["n"] += 1
    return result


def check_run(iso):
    folder = latest(iso)
    data = load_run(folder, iso)
    print(folder.name, "verified", data["selected"]["id"], data["test"]["selected"]["summary"]["correct"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lexical", action="store_true", help="run only the post-hoc keyword check")
    args = parser.parse_args()
    try:
        if args.lexical:
            print(json.dumps(lexical_check(), indent=2))
        else:
            for flag in (False, True):
                check_run(flag)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

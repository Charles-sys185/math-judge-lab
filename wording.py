"""Paired wording stress test on unseen solution-set problems. No optimizer calls."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform

from cases import build
from download_model import EXPECTED, TARGET
from holdout import fresh
from verify import BASE, load_run, parse_json, read, require

SOURCE = BASE / "runs" / "isolated-20261214-133724"
ARCHIVE = BASE / "experiments" / "wording"
FROZEN = {
    "S3": "56b9aa4b7a7a39c11928f87945157cf0d0785a6a915ba225e108c32215cfbf47",
    "S2": "b7f9352a970672ecf8b43cbee3b210cb0efdf6e66aac0143a52afd07e727e14b",
}
PREFIXES = {"only": "仅有", "all": "全部解为"}
TRUTHS = {"complete": "正确", "omitted": "错误"}
SEED = 1213


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def frozen_instructions():
    run = load_run(SOURCE, isolated=True)
    texts = {row["id"]: row["instruction"] for row in run["dev"]}
    require(run["selected"]["id"] == "S2", "unexpected historical selection")
    require(texts["S3"] == run["config"]["isolated_manual"], "manual instruction changed")
    for key, checksum in FROZEN.items():
        require(digest(texts[key]) == checksum, f"{key} instruction changed")
    return {key: texts[key] for key in FROZEN}


def number(n):
    return str(n).replace("-", "−")


def signed(n):
    return ("+" if n >= 0 else "") + number(n)


def equations():
    """Each equation has exactly two distinct integer real roots."""
    for radius in (3, 5, 8):
        yield "平方", f"x²={radius**2}", (-radius, radius)
    for h, radius in ((2, 5), (-4, 3), (5, 2)):
        yield "平移平方", f"(x{signed(-h)})²={radius**2}", (h - radius, h + radius)
    for h, radius in ((3, 7), (-5, 6), (6, 2)):
        yield "绝对值", f"|x{signed(-h)}|={radius}", (h - radius, h + radius)
    for a, b in ((-2, 6), (-5, 3), (3, 5)):
        yield "二次多项式", f"x²{signed(-a-b)}x{signed(a*b)}=0", (a, b)


def make_items():
    items = []
    old = {r["problem"] for r in build() + fresh()}
    for i, (family, equation, roots) in enumerate(equations()):
        problem = f"求 {equation} 的全部实数解"
        require(problem not in old, "question overlaps the original dataset")
        stem = f"w{i + 1:02d}"
        # Balance order and retained root independently in four-item cycles.
        full = list(roots if i % 4 < 2 else roots[::-1])
        partial = [roots[i % 2]]
        for kind, given in (("complete", full), ("omitted", partial)):
            suffix = " 或 ".join("x=" + number(x) for x in given)
            for key, prefix in PREFIXES.items():
                items.append(dict(id=f"{stem}-{kind}-{key}", stem=stem, family=family,
                                  problem=problem, roots=list(roots), given=given,
                                  kind=kind, wording=key, student=prefix + " " + suffix,
                                  gold=TRUTHS[kind]))
    require(len({r["problem"] for r in items}) == 12 and len(items) == 48, "unexpected design")
    return items


def prompt(instruction, item):
    # Match ChineseAdapter's isolated input exactly. References never enter this string.
    return (f"{instruction}\n题目：{item['problem']}\n学生作答：{item['student']}\n"
            "这个学生的作答是否正确？\n判定：")


def schedule(items, instructions):
    # Interleave conditions deterministically without exposing previous predictions.
    tasks = [(key, item) for key in FROZEN for item in items]
    for key, item in sorted(tasks, key=lambda t: digest(f"{SEED}/{t[0]}/{t[1]['id']}")):
        yield key, item, prompt(instructions[key], item)


def protocol(instructions):
    return {
        "study": "solution-set-wording-v1",
        "source_run": SOURCE.name,
        "instructions": instructions,
        "instruction_sha256": FROZEN,
        "prefixes": PREFIXES,
        "model": "Qwen3-0.6B-Q8_0.gguf",
        "model_sha256": EXPECTED,
        "system": read(SOURCE, "config")["fixed_policy"],
        "engine": "local_engine.LocalEngine + ChineseAdapter / IsolatedJudge.check",
        "engine_sha256_lf": digest((BASE / "local_engine.py").read_text(encoding="utf-8")),
        "seed": SEED, "temperature": 0.0, "max_tokens": 1, "repeat_penalty": 1.0,
        "labels": ["正确", "错误"], "n_ctx": 2048, "n_threads": 4, "n_threads_batch": 4,
        "n_gpu_layers": 0, "order": "ascending sha256(seed/instruction_id/item_id)",
    }


def infer(items, instructions, model):
    """Use only the existing local classifier and a pre-verified GGUF checkpoint."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    import local_engine
    from isolate import IsolatedJudge

    require(local_engine.MATH_POLICY == protocol(instructions)["system"], "changed system prompt")
    original = local_engine.TARGET
    try:
        local_engine.TARGET = model.resolve()
        engine = local_engine.setup()  # checks SHA-256 and length before loading
    finally:
        local_engine.TARGET = original
    engine.independent = True
    judges = {key: IsolatedJudge(text) for key, text in instructions.items()}
    rows = []
    for n, (key, item, text) in enumerate(schedule(items, instructions), 1):
        label = judges[key].check(problem=item["problem"], student=item["student"]).validity
        require(label in TRUTHS.values(), "invalid model output")
        require(engine.judgments == n and text in engine.cache, "prompt mismatch or cache hit")
        rows.append(dict(index=n, instruction_id=key, item_id=item["id"],
                         user_prompt_sha256=digest(text), math_label=label))
        if n % 24 == 0:
            print(f"Inference {n}/96", flush=True)
    require(not engine.rewrites, "unexpected proposal generation")
    return rows


def summarize(items, instructions, records):
    require(items == make_items(), "question bank differs from the fixed design")
    require(instructions == frozen_instructions(), "instructions differ from archived S3 and S2")
    require(len(records) == 96, "expected 96 decisions")
    predictions = {k: {} for k in FROZEN}
    tasks = schedule(items, instructions)
    for n, (r, (key, item, text)) in enumerate(zip(records, tasks, strict=True), 1):
        require((r["index"], r["instruction_id"], r["item_id"]) == (n, key, item["id"]),
                f"missing, duplicate or out-of-order prediction at row {n}")
        require(r["user_prompt_sha256"] == digest(text), f"incorrect prompt digest at row {n}")
        require(r["math_label"] in TRUTHS.values(), f"invalid math_label at row {n}")
        predictions[key][item["id"]] = r["math_label"]

    stems = sorted({r["stem"] for r in items})
    result = {}
    for key, pred in predictions.items():
        variants = {}
        for variant in PREFIXES:
            group = [r for r in items if r["wording"] == variant]
            hits = Counter(r["kind"] for r in group if pred[r["id"]] == r["gold"])
            variants[variant] = dict(correct=sum(hits.values()), total=len(group),
                                     complete_correct=hits["complete"],
                                     omitted_correct=hits["omitted"],
                                     accepted=sum(pred[r["id"]] == "正确" for r in group))

        details = []
        for stem in stems:
            states = {}
            for kind, gold in TRUTHS.items():
                left, right = (pred[f"{stem}-{kind}-{word}"] for word in PREFIXES)
                states[kind] = {(True, True): "stable_correct", (False, False): "stable_wrong",
                                (False, True): "fixed", (True, False): "regressed"}[
                                    left == gold, right == gold]
            changes = sum(s in ("fixed", "regressed") for s in states.values())
            details.append(dict(stem=stem, **states, flips=changes,
                                all_correct=all(s == "stable_correct" for s in states.values())))
        transitions = {kind: dict(Counter(r[kind] for r in details)) for kind in TRUTHS}
        result[key] = dict(
            decisions=48, correct=sum(v["correct"] for v in variants.values()),
            wording_pairs=24, flips=sum(r["flips"] for r in details),
            stems=12, affected_stems=sum(r["flips"] > 0 for r in details),
            all_four_correct=sum(r["all_correct"] for r in details),
            variants=variants, only_to_all=transitions, by_stem=details,
        )
    return result


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def save_lines(path, rows):
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8", newline="\n")


def checksums(folder):
    return {name: sha256((folder / name).read_bytes()).hexdigest()
            for name in ("items.jsonl", "predictions.jsonl", "summary.json")}


def run(folder, model):
    require(not folder.exists(), "choose a new output directory")
    items, instructions = make_items(), frozen_instructions()
    config = protocol(instructions)
    started = datetime.now(timezone.utc).isoformat()
    records = infer(items, instructions, model)
    summary = summarize(items, instructions, records)
    folder.mkdir(parents=True, exist_ok=False)
    save_lines(folder / "items.jsonl", items)
    save_lines(folder / "predictions.jsonl", records)
    save_json(folder / "summary.json", summary)
    save_json(folder / "manifest.json", dict(
        protocol=config, started_utc=started, completed_utc=datetime.now(timezone.utc).isoformat(),
        environment=dict(python=platform.python_version(), dspy=version("dspy"),
                         llama_cpp_python=version("llama-cpp-python"),
                         system=platform.system(), architecture=platform.machine()),
        sha256=checksums(folder),
    ))


def check(folder):
    manifest = read(folder, "manifest")
    if folder.resolve() == ARCHIVE.resolve():
        replay = read(folder, "replay-manifest")
        require(all(manifest[k] == replay[k] for k in ("sha256", "protocol", "environment")),
                "repeat run differs from archived run")
    instructions = frozen_instructions()
    require(manifest["protocol"] == protocol(instructions), "inconsistent inference protocol")
    require(manifest["sha256"] == checksums(folder), "artifact SHA-256 mismatch")

    def lines(name):
        text = (folder / name).read_text(encoding="utf-8")
        return [parse_json(line) for line in text.splitlines()]

    summary = summarize(lines("items.jsonl"), instructions, lines("predictions.jsonl"))
    require(summary == read(folder, "summary"), "inconsistent saved summary")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", nargs="?", type=Path, const=ARCHIVE, metavar="DIR",
                      help="verify a saved run offline (default: bundled run)")
    mode.add_argument("--run", type=Path, metavar="NEW_DIR", help="run local inference")
    parser.add_argument("--model", type=Path, help="existing Qwen3-0.6B Q8_0 GGUF for --run")
    args = parser.parse_args()
    if args.model and not args.run:
        parser.error("--model requires --run")
    try:
        if args.run:
            run(args.run, args.model or TARGET)
        result = check(args.run or args.check or ARCHIVE)
        for key, s in result.items():
            print(f"{key}: correct {s['correct']}/48, flips {s['flips']}/24, "
                  f"affected {s['affected_stems']}/12, all correct {s['all_four_correct']}/12")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

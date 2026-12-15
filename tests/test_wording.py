"""Check references, paired design, actual run and failure behavior without DSPy."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

import wording as w


class WordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = w.make_items()
        cls.instructions = w.frozen_instructions()
        path = w.ARCHIVE / "predictions.jsonl"
        cls.rows = [json.loads(line) for line in path.read_text("utf-8").splitlines()]

    def test_equations_and_real_roots(self):
        # Independently enumerated references for the displayed equations.
        expected = {
            "x²=9": (-3, 3), "x²=25": (-5, 5), "x²=64": (-8, 8),
            "(x−2)²=25": (-3, 7), "(x+4)²=9": (-7, -1), "(x−5)²=4": (3, 7),
            "|x−3|=7": (-4, 10), "|x+5|=6": (-11, 1), "|x−6|=2": (4, 8),
            "x²−4x−12=0": (-2, 6), "x²+2x−15=0": (-5, 3), "x²−8x+15=0": (3, 5),
        }
        self.assertEqual({eq: roots for _, eq, roots in w.equations()}, expected)
        self.assertEqual(len({r["id"] for r in self.items}), 48)
        self.assertEqual(len({r["stem"] for r in self.items}), 12)
        for row in self.items:
            self.assertEqual(row["gold"] == "正确", set(row["given"]) == set(row["roots"]))
            self.assertTrue(set(row["given"]) <= set(row["roots"]))

    def test_only_the_prefix_changes(self):
        for left, right in zip(self.items[::2], self.items[1::2], strict=True):
            self.assertEqual((left["wording"], right["wording"]), ("only", "all"))
            self.assertEqual(left["student"].removeprefix("仅有 "),
                             right["student"].removeprefix("全部解为 "))
            for field in ("stem", "problem", "given", "roots", "gold", "kind"):
                self.assertEqual(left[field], right[field])
        cells = Counter((r["gold"], r["wording"]) for r in self.items)
        self.assertEqual(len(cells), 4)
        self.assertEqual(set(cells.values()), {12})
        partial = self.items[2::4]
        self.assertEqual(sum(r["given"][0] == r["roots"][0] for r in partial), 6)
        self.assertEqual(sum(r["given"][0] == r["given"][1] for r in self.items[::4]), 0)
        self.assertEqual(sum(r["given"] == r["roots"] for r in self.items[::4]), 6)

    def test_archived_results(self):
        result = w.check(w.ARCHIVE)
        for key, expected in (("S3", (44, 4, 4, 8)), ("S2", (38, 10, 10, 2))):
            s = result[key]
            self.assertEqual((s["correct"], s["flips"], s["affected_stems"],
                              s["all_four_correct"]), expected)
            self.assertEqual(s["only_to_all"]["omitted"]["regressed"], 3)
        self.assertEqual(result["S2"]["only_to_all"]["complete"]["fixed"], 7)
        self.assertEqual(result["S3"]["only_to_all"]["complete"]["fixed"], 1)
        output = {(r["instruction_id"], r["item_id"]): r["math_label"] for r in self.rows}
        for item in self.items:
            if item["wording"] == "all":
                self.assertEqual(output["S3", item["id"]], output["S2", item["id"]])

    def test_constant_label_has_zero_flips_and_zero_full_passes(self):
        rows = [dict(r, math_label="正确") for r in self.rows]
        for s in w.summarize(self.items, self.instructions, rows).values():
            self.assertEqual((s["correct"], s["flips"], s["all_four_correct"]), (24, 0, 0))
            self.assertEqual(s["only_to_all"]["omitted"]["stable_wrong"], 12)

    def test_prefix_rule_flips_twice_per_stem(self):
        rows = [dict(r, math_label="错误" if r["item_id"].endswith("-only") else "正确")
                for r in self.rows]
        for s in w.summarize(self.items, self.instructions, rows).values():
            self.assertEqual((s["correct"], s["flips"], s["affected_stems"]), (24, 24, 12))
            self.assertEqual(s["all_four_correct"], 0)

    def test_missing_duplicate_or_changed_record(self):
        for bad in (self.rows[:-1], self.rows[:1] + self.rows[:-1]):
            with self.assertRaises(ValueError):
                w.summarize(self.items, self.instructions, bad)
        for field in ("instruction_id", "item_id", "math_label", "user_prompt_sha256"):
            rows = deepcopy(self.rows)
            rows[0][field] = "?"
            with self.subTest(field=field), self.assertRaises(ValueError):
                w.summarize(self.items, self.instructions, rows)
        items = deepcopy(self.items)
        items[0]["student"] = "changed"
        with self.assertRaises(ValueError):
            w.summarize(items, self.instructions, self.rows)
        with self.assertRaises(ValueError):
            w.summarize(self.items, dict(self.instructions, S2="changed"), self.rows)

    def test_artifacts_and_summary_verified_before_use(self):
        with TemporaryDirectory() as tmp:
            folder = shutil.copytree(w.ARCHIVE, Path(tmp) / "trial")
            summary = w.read(folder, "summary")
            summary["S3"]["flips"] = 0
            w.save_json(folder / "summary.json", summary)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                w.check(folder)
            manifest = w.read(folder, "manifest")
            manifest["sha256"] = w.checksums(folder)
            w.save_json(folder / "manifest.json", manifest)
            with self.assertRaisesRegex(ValueError, "inconsistent saved summary"):
                w.check(folder)
            with self.assertRaisesRegex(ValueError, "new output directory"):
                w.run(folder, Path("missing.gguf"))

    def test_report_table_matches_predictions(self):
        report = (w.BASE / "docs" / "wording.md").read_text(encoding="utf-8")
        rows = [line for line in report.splitlines() if line.startswith("| w")]
        self.assertEqual(len(rows), 12)
        outputs = {(r["instruction_id"], r["item_id"]): r["math_label"] for r in self.rows}
        for n, line in enumerate(rows, 1):
            cells = [part.strip().strip("*") for part in line.strip("|").split("|")]
            stem = f"w{n:02d}"
            self.assertEqual(cells[0], stem)
            first = self.items[(n - 1) * 4]
            self.assertEqual(cells[1].replace(" ", "").replace("∣", "|"), first["problem"].split()[1])
            self.assertEqual(cells[2], "、".join(map(w.number, first["given"])))
            self.assertEqual(cells[3], w.number(self.items[(n - 1) * 4 + 2]["given"][0]))
            expected = []
            for key in w.FROZEN:
                for kind in w.TRUTHS:
                    expected.append(" → ".join(
                        "对" if outputs[key, f"{stem}-{kind}-{variant}"] == "正确" else "错"
                        for variant in w.PREFIXES))
            self.assertEqual(cells[4:], expected)

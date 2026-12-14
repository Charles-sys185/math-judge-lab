"""Regression tests for malformed inputs, corrupted snapshots and the lexical probe."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from audit import RUN, run
from compare import read_input
from report import render
from verify import lexical_check, load_run, parse_json, read


ROOT = Path(__file__).resolve().parents[1]
DIRECT = ROOT / "runs" / "20261214-131033"


class SavedRunTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = shutil.copytree(RUN, Path(temp.name) / "isolated")
        self.test = read(self.folder, "test")

    def save(self, name, data):
        (self.folder / (name + ".json")).write_text(json.dumps(data), encoding="utf-8")

    def rejected(self, script, *args):
        result = subprocess.run(
            [sys.executable, "-S", "-O", "-X", "utf8", str(ROOT / script), *args],
            capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def test_same_missing_pair_in_both_arms(self):
        for arm in ("isolated", "selected"):
            del self.test[arm]["records"][:2]
        self.save("test", self.test)
        with self.assertRaisesRegex(ValueError, "expected 48"):
            run(self.folder)
        target = self.folder / "comparison.json"
        message = self.rejected("compare.py", "--run", self.folder, "--json", target)
        self.assertIn("expected 48", message)
        self.assertFalse(target.exists())

    def test_changed_question_manifest(self):
        questions = read(self.folder, "fresh_questions")
        questions[0]["truth"] = not questions[0]["truth"]
        self.save("fresh_questions", questions)
        with self.assertRaisesRegex(ValueError, "holdout differs"):
            run(self.folder)

    def test_stale_scores_after_prediction_rewrite(self):
        questions = {q["id"]: q for q in read(self.folder, "fresh_questions")}
        for row in self.test["selected"]["records"]:
            row["pred"] = row["gold"]
            row["math_label"] = "正确" if questions[row["id"]]["truth"] else "错误"
        self.save("test", self.test)
        with self.assertRaisesRegex(ValueError, "summary.correct"):
            render(DIRECT, self.folder)
        path = self.folder / "report.html"
        path.write_text("previous", encoding="utf-8")
        error = self.rejected("report.py", "--direct", DIRECT, "--isolated", self.folder,
                              "--output", path)
        self.assertIn("summary.correct", error)
        self.assertEqual(path.read_text(encoding="utf-8"), "previous")

    def test_every_exported_score_checked(self):
        for metric in self.test["manual"]["summary"]:
            with self.subTest(metric=metric):
                test = read(RUN, "test")
                test["manual"]["summary"][metric] += 1
                self.save("test", test)
                with self.assertRaisesRegex(ValueError, "summary." + metric):
                    load_run(self.folder, True)

    def test_predictions_bound_to_reference(self):
        for field, value in (("id", "bad"), ("stem", "bad"), ("topic", "bad"),
                             ("gold", "B"), ("pred", "?"), ("math_label", "正确")):
            with self.subTest(field=field):
                test = read(RUN, "test")
                first = test["isolated"]["records"][0]
                self.assertNotEqual(first[field], value)
                first[field] = value
                self.save("test", test)
                with self.assertRaises(ValueError):
                    run(self.folder)

    def test_isolation_requires_one_valid_math_decision(self):
        for value in ("invalid", None, "正确"):
            with self.subTest(value=value):
                test = read(RUN, "test")
                r = test["isolated"]["records"][0]
                self.assertEqual(r["math_label"], "错误")
                if value is None:
                    del r["math_label"]
                else:
                    r["math_label"] = value
                    r["pred"] = "A" if value == "正确" else "B"
                self.save("test", test)
                with self.assertRaisesRegex(ValueError, "math"):
                    run(self.folder)

    def test_candidate_validation_and_selection_links(self):
        for name, field, value in (
            ("selected", "id", "S1"), ("selected", "source", "人工"),
            ("selected", "instruction", "changed"), ("dev", "id", "S1"),
            ("dev", "search_pct", 72), ("dev", "source", "人工"),
            ("candidates", "instruction", "unexpected instruction"),
        ):
            with self.subTest(name=name, field=field):
                data = read(RUN, name)
                (data if name == "selected" else data[0])[field] = value
                self.save(name, data)
                with self.assertRaises(ValueError):
                    load_run(self.folder, True)
                self.save(name, read(RUN, name))

    def test_both_search_percentages_changed_consistently(self):
        for name in ("candidates", "dev"):
            data = read(RUN, name)
            data[0]["search_pct"] = 50
            self.save(name, data)
        with self.assertRaisesRegex(ValueError, "search_pct"):
            load_run(self.folder, True)

    def test_order_of_prediction_records_does_not_matter(self):
        self.test["selected"]["records"].reverse()
        self.save("test", self.test)
        self.assertEqual(run(self.folder), run())

    def test_incompatible_configs(self):
        cfg = read(self.folder, "config")
        cfg["seed"] += 1
        self.save("config", cfg)
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            render(DIRECT, self.folder)

    def test_duplicate_json_fields(self):
        first = (ROOT / "examples/pairs.jsonl").read_text(encoding="utf-8").splitlines()[0]
        for key in ('"truth":false', '"正确":"A"'):
            with self.subTest(key=key):
                path = self.folder / "input.jsonl"
                broken = first.replace(key, key + "," + key, 1)
                path.write_text(first + "\n" + broken, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "line 2: duplicate JSON key"):
                    read_input(path)
                self.assertIn("line 2: duplicate JSON key", self.rejected("compare.py", "--input", path))

    def test_nonstandard_json_numbers(self):
        for word in ("NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                parse_json(word)


class LexicalTests(unittest.TestCase):
    def test_keyword_rule_scored_once_per_problem(self):
        scores = lexical_check()
        self.assertEqual(scores, {
            "search": {"correct": 4, "n": 4}, "dev": {"correct": 3, "n": 4},
            "test": {"correct": 4, "n": 4}, "fresh": {"correct": 5, "n": 6},
        })
        self.assertIn("4/4、3/4、4/4、5/6", render(DIRECT, RUN))

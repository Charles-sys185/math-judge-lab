import copy
import json
from pathlib import Path
import unittest

from audit import RUN, run
from compare import compare, unpack
from report import render


ROOT = Path(__file__).resolve().parents[1]


class ExternalPredictionTests(unittest.TestCase):
    def setUp(self):
        source = (ROOT / "examples/pairs.jsonl").read_text(encoding="utf-8")
        self.rows = [json.loads(line) for line in source.splitlines()]

    def test_true_and_false_references(self):
        before, after = unpack(self.rows)
        self.assertEqual([r["gold"] for r in before[:4]], ["B", "A", "A", "B"])
        self.assertEqual([r["gold"] for r in before], [r["gold"] for r in after])

    def test_equal_aggregate_opposite_slices(self):
        scores = compare(*unpack(self.rows))
        self.assertEqual(scores["before"], scores["after"])
        self.assertEqual(scores["before"], dict(tasks=8, correct=5, FP=1, FN=2, fpr=.25, fnr=.5))
        self.assertEqual(scores["counts"], dict(fixed=1, retained=1, regressed=1, missed=1))
        self.assertEqual([t["net"] for t in scores["by_topic"]], [1, -1])
        self.assertEqual(scores["delta"], 0)

    def test_missing_or_invalid(self):
        for bad in ([], self.rows * 2, [None], [dict()]):
            with self.assertRaises(ValueError):
                compare(*unpack(bad))
        for key, value in (
            ("stem", " "), ("topic", None), ("truth", 1), ("truth", "false"),
            ("before", {"正确": "A"}), ("after", {"正确": "?", "错误": "B"}),
            ("before", {"正确": "A", "错误": "B", "extra": "B"}),
        ):
            with self.subTest(key=key, value=value):
                invalid = copy.deepcopy(self.rows)
                invalid[0][key] = value
                with self.assertRaises(ValueError):
                    unpack(invalid)

    def test_archived_predictions(self):
        tests = json.loads((RUN / "test.json").read_text(encoding="utf-8"))
        score = compare(tests["isolated"]["records"], tests["selected"]["records"])
        for key, value in run().items():
            self.assertEqual(score[key], value)
        self.assertEqual([r["net"] for r in score["by_topic"]], [1, 1, 1, -1])
        self.assertEqual((score["before"]["FN"], score["after"]["FP"]), (9, 7))


class ReportTests(unittest.TestCase):
    def test_archived_report(self):
        html = render(ROOT / "runs" / "20261214-131033", RUN)
        self.assertIn("70.8%", html)
        self.assertIn("0.727", html)
        self.assertEqual(html.count('<details id="fresh-'), 24)
        self.assertNotIn("<script", html)
        self.assertNotIn("<iframe", html)
        self.assertIn("fresh-03", html)
        self.assertIn("fresh-06", html)

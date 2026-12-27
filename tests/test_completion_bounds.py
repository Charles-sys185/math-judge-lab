"""Finite-population bounds. Check every possible observed pattern for one item."""
from collections import Counter
from itertools import product
from pathlib import Path
import tempfile
import unittest

from compare import compare_exports, completion_bounds, pair_status


DATA = Path(__file__).resolve().parents[1] / "examples"
MANIFEST = DATA / "manifest.jsonl"
BEFORE = DATA / "before.jsonl"
AFTER = DATA / "after.jsonl"


def brute_force(gold, pattern):
    # Complete each missing *call* with both binary actions. The code under test
    # works at the level of a pair, so this oracle has no shared scoring logic.
    choices = ["AB" if v == "?" else v for v in pattern]
    changes = [int(filled[2:] == gold) - int(filled[:2] == gold)
               for filled in product(*choices)]
    return min(changes), max(changes)


class CompletionTests(unittest.TestCase):
    def test_all_one_item_patterns_against_exhaustive_completions(self):
        for truth, gold in ((True, ("A", "B")), (False, ("B", "A"))):
            for pattern in product("AB?", repeat=4):
                with self.subTest(truth=truth, pattern=pattern):
                    counts = {}
                    for name, start in (("before", 0), ("after", 2)):
                        outputs = dict(zip(("正确", "错误"), pattern[start:start + 2]))
                        counts[name] = Counter([pair_status(truth, outputs)])
                    data = completion_bounds(counts)
                    self.assertEqual((data["net_min"], data["net_max"]),
                                     brute_force(gold, pattern))

    def test_reason_does_not_override_known_error(self):
        for failure in ("missing", "timeout", "invalid", "abstained"):
            self.assertEqual(pair_status(True, {"正确": failure, "错误": "A"}), "failed")
            self.assertEqual(pair_status(True, {"正确": failure, "错误": "B"}), "unknown")

    def test_fully_excluded_topic_remains_visible(self):
        report = compare_exports(MANIFEST, BEFORE, AFTER, allow_partial=True)
        self.assertEqual(report["delta"], 0)
        self.assertNotIn("推导", {row["topic"] for row in report["by_topic"]})
        bounds = report["completion_bounds"]
        self.assertEqual((bounds["delta_min"], bounds["delta_max"]), (-2 / 6, 1 / 6))
        topics = {row["topic"]: row for row in bounds["by_topic"]}
        self.assertEqual(topics["推导"]["stems"], 2)
        self.assertEqual(topics["推导"]["before"]["min_passed"], 1)
        self.assertEqual(topics["推导"]["after"]["unknown"], 2)
        self.assertEqual(report["excluded"][0]["pair_status"],
                         {"before": "passed", "after": "unknown"})
        for name in ("stems", "net_min", "net_max"):
            self.assertEqual(bounds[name], sum(row[name] for row in topics.values()))

    def test_complete_data_collapses_to_measured_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            def head(source, rows):
                p = Path(tmp) / source.name
                lines = source.read_text(encoding="utf-8").splitlines()[:rows]
                p.write_text("\n".join(lines) + "\n", encoding="utf-8")
                return p

            report = compare_exports(head(MANIFEST, 2), head(BEFORE, 4), head(AFTER, 4))
            self.assertEqual(report["delta"], 0.5)
            bounds = report["completion_bounds"]
            self.assertEqual(bounds["delta_min"], report["delta"])
            self.assertEqual(bounds["delta_max"], report["delta"])

    def test_reversing_systems_reflects_interval(self):
        ab = compare_exports(MANIFEST, BEFORE, AFTER, allow_partial=True)["completion_bounds"]
        ba = compare_exports(MANIFEST, AFTER, BEFORE, allow_partial=True)["completion_bounds"]
        self.assertEqual((ab["net_min"], ab["net_max"]), (-ba["net_max"], -ba["net_min"]))

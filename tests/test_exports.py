import json
from pathlib import Path
import tempfile
import unittest

from audit import RUN
from compare import compare, compare_exports, read_input


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
REF = EXAMPLES / "manifest.jsonl"
BEFORE = EXAMPLES / "before.jsonl"
AFTER = EXAMPLES / "after.jsonl"


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def write(self, path, rows):
        out = self.temp / path.name
        out.write_text("\n".join(rows) + "\n", encoding="utf-8-sig")
        return out

    def test_coverage_counts_and_reasons(self):
        scores = compare_exports(REF, BEFORE, AFTER, allow_partial=True)
        self.assertEqual(scores.pop("coverage"), dict(
            submitted_stems=6, paired_stems=4, paired_fraction=4/6,
            before=dict(complete_stems=5, failed_tasks={"missing": 2}),
            after=dict(complete_stems=4, failed_tasks={"missing": 2, "timeout": 1})))
        excluded = scores.pop("excluded")
        self.assertEqual([x["stem"] for x in excluded], ["demo-05", "demo-06"])
        self.assertEqual(excluded[0]["issues"],
                         [dict(system="after", initial="错误", reason="timeout")])
        self.assertEqual(len(excluded[1]["issues"]), 4)
        bounds = scores.pop("completion_bounds")
        self.assertEqual((bounds["stems"], bounds["net_min"], bounds["net_max"]),
                         (6, -2, 1))
        self.assertEqual(scores, read_input(EXAMPLES / "pairs.jsonl"))

    def test_missing_from_both_still_stops_default_scoring(self):
        with self.assertRaisesRegex(ValueError, "1/6 stems incomplete.*demo-06"):
            compare_exports(REF, BEFORE, BEFORE)

    def test_reordered_complete_input(self):
        rows = lambda path: path.read_text(encoding="utf-8").splitlines()
        result = compare_exports(self.write(REF, rows(REF)[:4]),
                                 self.write(BEFORE, rows(BEFORE)[:8]),
                                 self.write(AFTER, rows(AFTER)[:8]))
        self.assertEqual(result["coverage"]["paired_fraction"], 1)
        self.assertEqual(result["excluded"], [])
        self.assertEqual(result["counts"], read_input(EXAMPLES / "pairs.jsonl")["counts"])

    def test_action_regresses_even_when_pair_fails_twice(self):
        result = read_input(EXAMPLES / "pairs.jsonl")
        self.assertEqual(result["by_stem"][-1]["change"], "missed")
        changed = {r["id"]: (r["error"], r["change"]) for r in result["review"]}
        self.assertEqual(changed["demo-04-T"], ("FP", "regressed"))
        self.assertEqual(changed["demo-04-F"], ("FN", "persistent"))
        self.assertEqual(changed["demo-03-T"], ("FN", "regressed"))
        self.assertEqual(changed["demo-01-F"], ("FP", "fixed"))
        self.assertNotIn("demo-02-T", changed)

    def test_status_breakdown(self):
        data = AFTER.read_text(encoding="utf-8").splitlines()
        data[0] = data[0].replace('"B"', '"abstained"')
        data[1] = data[1].replace('"A"', '"invalid"')
        r = compare_exports(REF, BEFORE, self.write(AFTER, data), allow_partial=True)
        self.assertEqual(r["coverage"]["after"]["failed_tasks"],
                         dict(invalid=1, abstained=1, timeout=1, missing=2))
        self.assertEqual(r["stems"], 3)

    def test_no_common_pairs(self):
        empty = self.temp / "empty.jsonl"
        empty.touch()
        with self.assertRaisesRegex(ValueError, "no fully paired"):
            compare_exports(REF, BEFORE, empty, allow_partial=True)
        with self.assertRaisesRegex(ValueError, "empty manifest"):
            compare_exports(empty, BEFORE, AFTER, allow_partial=True)

    def test_malformed_exports_always_fail(self):
        before = BEFORE.read_text(encoding="utf-8").splitlines()
        manifest = REF.read_text(encoding="utf-8").splitlines()
        for bad in [before[0], before[0].replace("demo-01", "unknown"),
                    before[0].replace('"A"', '"unknown"'),
                    before[0].replace('"A"', 'null'),
                    before[0].replace('"A"', '"A","pred":"B"')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare_exports(REF, self.write(BEFORE, before+[bad]), AFTER, allow_partial=True)
        for bad in [manifest[0], manifest[0].replace("false", "0")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare_exports(self.write(REF, [bad, *manifest]), BEFORE, AFTER,
                                allow_partial=True)

    def test_archived_regressions_are_traceable(self):
        test = json.loads((RUN / "test.json").read_text(encoding="utf-8"))
        report = compare(test["isolated"]["records"], test["selected"]["records"])
        regressed = [r for r in report["review"] if r["change"] == "regressed"]
        self.assertEqual(len(regressed), 6)
        self.assertEqual(len({r["stem"] for r in regressed}), 3)
        self.assertEqual({r["error"] for r in regressed if r["stem"] == "fresh-06"},
                         {"FP", "FN"})

"""Verify that every headline number can be reconstructed from committed records."""

import json
from collections import Counter
from pathlib import Path
from unittest import TestCase

from bench.run import score
from bench.scifact import SHA
from delta.checks import checked

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ReportTests(TestCase):
    def test_scifact_summary(self):
        stats = read("docs/scifact.json")
        self.assertEqual(stats["archive_sha256"], SHA)
        self.assertEqual(stats["documents"], 5183)
        self.assertEqual(stats["queries_with_gold_evidence"], 188)
        self.assertEqual(stats["bm25"]["hit_counts"]["5"], 165)

    def test_paired_claim_results(self):
        runs = {"baseline": (20, 6), "qwen": (21, 9), "qwen-bm25": (21, 9)}
        for name, expected in runs.items():
            with self.subTest(name=name):
                report = read(f"bench/{name}.json")
                result = score([checked(c) for c in report["cases"]])
                self.assertEqual((result["correct"], result["both_correct"]), expected)

    def test_readme_figure(self):
        cases = read("bench/qwen.json")["cases"]
        scope = checked(next(c for c in cases if c["edit"] == "scope"))
        self.assertEqual(
            [(a["verdict"], a["evidence_id"]) for a in scope["answers"]],
            [("contradicted", "E24"), ("supported", "E23")],
        )

    def test_public_pilot(self):
        pilot = read("docs/pilot.json")
        self.assertEqual(pilot["archive_sha256"], SHA)
        rows = pilot["predictions"]
        self.assertEqual(len({r["claim_id"] for r in rows}), 12)
        self.assertEqual(
            Counter(r["gold"] for r in rows), {"supported": 6, "contradicted": 6}
        )
        for field, total in [("raw_verdict", "raw_correct"), ("verdict", "correct")]:
            self.assertEqual(
                sum(row[field] == row["gold"] for row in rows), pilot[total]
            )

    def test_pilot_metrics_in_readme(self):
        rows = read("docs/pilot.json")["predictions"]
        subset = [r for r in rows if r["gold"] == "contradicted"]
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for cases, metric in [(rows, "accuracy"), (subset, "contradiction recall")]:
            count = sum(r["verdict"] == r["gold"] for r in cases)
            self.assertIn(
                f"{count / len(cases):.1%} {metric} ({count}/{len(cases)})", readme
            )

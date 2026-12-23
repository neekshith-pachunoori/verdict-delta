import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from bench.cases import CASES, corpus
from bench.run import score
from delta.api import app
from delta.checks import checked
from delta.judge import NEI, SUPPORT, Decision, audit, judge, messages, schema, validate
from delta.retrieve import Passage, Search, index, read_file

client = TestClient(app)


class RetrievalTests(TestCase):
    def setUp(self):
        self.search = corpus()

    def test_swap_invariant(self):
        for _, a, b in CASES:
            for method in ("bm25", "char", "fusion"):
                pair = [a[0], b[0]]
                self.assertEqual(
                    self.search.shared(pair, method),
                    self.search.shared(pair[::-1], method),
                )

    def test_no_lexical_overlap(self):
        self.assertEqual(self.search.shared(["zqxkv"], "bm25"), [])

    def test_page_and_decimal(self):
        pages = read_file("demo.txt", b"Introduction.\fThe metric is 0.93. Other text.")
        rows = index([("demo", pages)])
        self.assertEqual((rows[1].page, rows[1].text), (2, "The metric is 0.93."))

    def test_scans(self):
        buf = BytesIO()
        w = PdfWriter()
        w.add_blank_page(width=100, height=100)
        w.write(buf)
        with self.assertRaisesRegex(ValueError, "OCR"):
            read_file("image.pdf", buf.getvalue())

    def test_ids_and_evidence(self):
        pool = {p.id for p in self.search.rows}
        for _, a, b in CASES:
            for _, label, ref in (a, b):
                self.assertTrue((label == NEI and not ref) or ref in pool)

    def test_short_query(self):
        self.assertEqual(self.search.shared(["an"], "char"), [])


class AdjudicationTests(TestCase):
    def setUp(self):
        self.rows = [Passage("E1", "paper", 1, "The result was 12%.")]

    def test_missing_citation(self):
        d = Decision(verdict=SUPPORT, reason="Test", evidence_id="E9")
        result = validate(d, "Claim", self.rows)
        self.assertEqual(result["verdict"], NEI)
        self.assertTrue(result["guard"])

    def test_unsupported_number(self):
        d = Decision(verdict=SUPPORT, reason="Test", evidence_id="E1")
        self.assertEqual(validate(d, "The result was 2%.", self.rows)["verdict"], NEI)

    def test_schema_and_instruction_separation(self):
        self.assertEqual(
            schema(self.rows)["properties"]["evidence_id"]["enum"], ["E1", "NONE"]
        )
        prompt = messages("untrusted", self.rows)
        self.assertNotIn("untrusted", prompt[0]["content"])
        self.assertEqual(
            json.loads(prompt[1]["content"])["evidence"]["E1"], self.rows[0].text
        )

    @patch("delta.judge.generate", return_value="bad JSON")
    def test_invalid_output(self, call):
        self.assertTrue(judge("claim", self.rows, "ollama")["invalid"])

    @patch(
        "delta.judge.generate",
        return_value='{"verdict":"supported","reason":"test","evidence_id":"E1"}',
    )
    def test_separate_calls_shared_pool(self, call):
        pair = ["The result was 12%.", "The result was 14%."]
        audit(Search(self.rows), pair)
        self.assertEqual([c.args[1] for c in call.call_args_list], pair)
        self.assertEqual(call.call_args_list[0].args[2], call.call_args_list[1].args[2])

    def test_conflicting_estimates(self):
        a, b = "They measured a score of 12%.", "They measured a score of 14%."
        search = Search(index([("A", [a]), ("B", [b])]))
        result = checked(audit(search, [a], "baseline"))
        self.assertEqual(result["answers"][0]["verdict"], NEI)

    def test_metric_does_not_change_condition(self):
        row = "At 24 hours, testing reduced error by 5%."
        search = Search(index([("test", [row])]))
        result = checked(audit(search, [row.replace("24", "72")], "baseline"))
        self.assertEqual(result["answers"][0]["verdict"], NEI)


class ApiTests(TestCase):
    def test_input_and_baseline(self):
        res = client.post(
            "/api/audit",
            files={"files": ("t.txt", b"A finding.\fBirds can fly.")},
            data={"claim": "Birds can fly.", "engine": "baseline"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["answers"][0]["verdict"], SUPPORT)
        self.assertEqual(res.json()["evidence"][0]["page"], 2)

    def test_invalid_document(self):
        res = client.post(
            "/api/audit", files={"files": ("t.pdf", b"bad")}, data={"claim": "C"}
        )
        self.assertEqual(res.status_code, 422)

    def test_invalid_claims(self):
        for data in (
            {"claim": " "},
            {"claim": "a", "variant": "a"},
            {"claim": "a" * 501},
            {"claim": "A"},
        ):
            self.assertEqual(client.post("/api/audit", data=data).status_code, 422)

    def test_replay_reproducibility(self):
        from delta.api import ROOT

        for file in (ROOT / "bench").glob("*.json"):
            run = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual(score(run["cases"]), run["metrics"])
            for case in run["cases"]:
                rows = corpus().shared(
                    [a["claim"] for a in case["answers"]], case["retriever"], case["k"]
                )
                self.assertEqual(
                    [p.text for p in rows], [r["text"] for r in case["evidence"]]
                )

    def test_all_replays(self):
        for method in ("fusion", "bm25", "small"):
            result = client.get("/api/replay", params={"method": method})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(len(result.json()["cases"]), 15)

    def test_demo_up_to_date(self):
        from bench.demo import build
        from delta.api import ROOT

        self.assertEqual(
            build(), (ROOT / "docs" / "demo.html").read_text(encoding="utf-8")
        )

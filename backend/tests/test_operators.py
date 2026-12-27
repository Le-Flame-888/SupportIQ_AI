import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.ingest import DraftError, ingest_from_sources_csv, validate_sources_csv
from app.main import app
from app.operators import resolve_operator
from app.retrieve import retrieve_chunks


class OperatorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sources.csv"
        self.path.with_name("faq.md").write_text("# FAQ\nSupport", encoding="utf-8")

    def registry(self, *operators):
        header = ["source_key", "title", "source_url", "raw_path", "doc_type",
                  "doc_version", "captured_at", "chunk_strategy"]
        row = ["faq", "FAQ", "https://example.org", "faq.md", "help_page",
               "v1", "2026-12-01", "headings"]
        with self.path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header + (["operator"] if operators else []))
            if not operators:
                writer.writerow(row)
            for operator in operators:
                writer.writerow([*row, operator])
        return validate_sources_csv(self.path)

    def test_legacy_registry_defaults_to_orange(self):
        self.assertEqual(self.registry()[0].operator, "orange")

    def test_registry_scopes_source_keys_and_rejects_all(self):
        sources = self.registry("", "inwi", "iam")
        self.assertEqual([s.operator for s in sources], ["orange", "inwi", "iam"])
        with self.assertRaisesRegex(ValueError, "Invalid operator"):
            self.registry("all")
        with self.assertRaisesRegex(ValueError, "Duplicate source_key"):
            self.registry("inwi", "inwi")

    @patch("app.ingest.upsert_document_and_chunks")
    def test_draft_version_blocks_iam_even_without_placeholder(self, upsert):
        self.registry("iam")
        self.path.write_text(self.path.read_text(encoding="utf-8").replace(",v1,", ",draft-v1,"),
                             encoding="utf-8")
        with self.assertRaisesRegex(DraftError, "draft-v1"):
            ingest_from_sources_csv(self.path, operator="iam")
        upsert.assert_not_called()

    def test_question_operator_detection(self):
        for question, expected in [
            ("Comment utiliser Orange Money ?", "orange"),
            ("Kifach nsift flous b inwi money?", "inwi"),
            ("How do I use MT Cash?", "iam"),
            ("خدمات اتصالات المغرب", "iam"),
            ("Comparer Orange Money et inwi", "all"),
            ("Comment retirer de l'argent ?", "all"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(resolve_operator(question), expected)
        self.assertEqual(resolve_operator("Orange Money?", "inwi"), "inwi")

    @patch("app.retrieve.embed_query", return_value=[1.0])
    @patch("app.retrieve.get_connection")
    def test_scope_precedes_ranking(self, connect, embed):
        execute = connect.return_value.__enter__.return_value.execute
        execute.return_value.fetchall.return_value = []
        for scope in ("orange", "inwi", "iam", None, "all", "auto"):
            with self.subTest(scope=scope):
                retrieve_chunks("test", **({} if scope == "orange" else {"operator": scope}))
                sql, params = execute.call_args.args
                self.assertIn("d.operator = c.operator", sql)
                self.assertIn("AS MATERIALIZED", sql)
                self.assertLess(sql.index("d.source_url) IN"), sql.index("<=>"))
                if scope in (None, "all", "auto"):
                    self.assertNotIn("operator", params)
                    self.assertEqual(set(params["ops"]), {"orange", "inwi", "iam"})
                    self.assertIn("PARTITION BY operator", sql)
                else:
                    self.assertEqual(params["operator"], scope)
                    self.assertLess(sql.index("c.operator = %(operator)s"), sql.index("<=>"))

    @patch("app.retrieve.embed_query", return_value=[1.0])
    @patch("app.retrieve.get_connection")
    def test_all_operators_balances_top_k(self, connect, embed):
        execute = connect.return_value.__enter__.return_value.execute

        def row(chunk_id, operator, similarity):
            key, url = {
                "orange": ("orange_money_cgu", "https://www.orange.ma/orangemoney"),
                "inwi": ("inwi_money_faq", "https://inwi.ma/fr/faq"),
                "iam": ("iam_mt_cash_faq", "https://www.mtcash.ma/contact/"),
            }[operator]
            return (chunk_id, 1, 0, "content", "model", 768, {}, key, operator,
                    url, "faq", "v2", None, {}, similarity, operator)

        execute.return_value.fetchall.return_value = [
            row(1, "orange", .99), row(2, "orange", .98),
            row(3, "inwi", .80), row(4, "iam", 1.0),
        ]
        for mode in ("all", "auto"):
            results = retrieve_chunks("compare", operator=mode, top_k=2)
            self.assertEqual([result["operator"] for result in results], ["iam", "orange"])

    @patch("app.retrieve.embed_query")
    def test_unknown_operator_rejected_before_embedding(self, embed):
        with self.assertRaises(ValueError):
            retrieve_chunks("test", operator="other")
        response = TestClient(app).post("/api/v1/ask", json={"question": "test", "operator": "other"})
        self.assertEqual(response.status_code, 422)
        embed.assert_not_called()

    @patch("app.answer.retrieve_chunks", return_value=[])
    def test_api_forwards_scope_through_generation(self, retrieve):
        client = TestClient(app)
        for payload in ({}, {"operator": "inwi"}, {"operator": "iam"},
                        {"operator": None}, {"operator": "all"}):
            response = client.post("/api/v1/ask", json={"question": "test", **payload})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["abstained"])
            self.assertEqual(retrieve.call_args.kwargs["operator"], payload.get("operator", "auto"))

    @patch("app.answer.retrieve_chunks", return_value=[])
    def test_api_detects_operator_from_question(self, retrieve):
        client = TestClient(app)
        for question, expected in [
            ("Orange Money withdrawal", "orange"),
            ("inwi money fees", "inwi"),
            ("MT Cash fees", "iam"),
            ("Compare Orange Money and MT Cash", "auto"),
        ]:
            with self.subTest(question=question):
                response = client.post("/api/v1/ask", json={"question": question})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(retrieve.call_args.kwargs["operator"], expected)

    @patch("app.answer._get_client")
    @patch("app.answer._generate_with_fallback")
    @patch("app.retrieve.embed_query", return_value=[1.0])
    @patch("app.retrieve.get_connection")
    def test_operator_citations_and_invalid_id_abstention(self, connect, embed, generate, client):
        execute = connect.return_value.__enter__.return_value.execute
        execute.return_value.fetchall.return_value = [
            (7, 2, 0, "text", "model", 1, {}, "inwi_money_faq", "FAQ", "https://inwi.ma/fr/faq",
             "help_page", "v1", "2026-12-01", {}, 0.95, "inwi")
        ]
        api = TestClient(app)
        for ids in ([7, 99], [99], []):
            generate.return_value = ("Answer", False if ids else None, ids, "model")
            result = api.post("/api/v1/ask", json={"question": "test", "operator": "inwi"}).json()
            self.assertEqual(result["abstained"], 7 not in ids)
            self.assertEqual([c["operator"] for c in result["citations"]],
                             ["inwi"] if 7 in ids else [])

    @patch("app.retrieve.embed_query", return_value=[1.0])
    @patch("app.retrieve.get_connection")
    def test_inwi_rejects_stale_and_foreign_rows_without_retry(self, connect, embed):
        execute = connect.return_value.__enter__.return_value.execute
        def row(op, url):
            return (7, 2, 0, "text", "model", 1, {}, "inwi_money_faq", "FAQ",
                    url, "help_page", "v2", "2026-12-26", {}, .9, op)
        execute.return_value.fetchall.return_value = [
            row("orange", "https://inwi.ma/fr/faq"),
            row("inwi", "https://inwimoney.ma/fr/faq"),
        ]
        self.assertEqual(retrieve_chunks("test", operator="inwi"), [])
        execute.assert_called_once()
        sql, params = execute.call_args.args
        self.assertLess(sql.index("d.source_url) IN"), sql.index("<=>"))
        self.assertEqual(params["urls"], ["https://inwi.ma/fr/faq"])
        self.assertEqual(params["operator"], "inwi")

    @patch("app.answer._get_client")
    @patch("app.answer.retrieve_chunks")
    def test_no_verified_inwi_evidence_abstains_before_generation(self, retrieve, client):
        retrieve.return_value = [
            dict(operator="orange", source_key="orange_money_faq", similarity=.99),
            dict(operator="inwi", source_key="inwi_money_faq", similarity=.99,
                 source_url="https://inwimoney.ma/fr/faq"),
        ]
        result = TestClient(app).post("/api/v1/ask", json={"question": "test", "operator": "inwi"})
        self.assertTrue(result.json()["abstained"])
        self.assertEqual(result.json()["citations"], [])
        client.assert_not_called()


class AutoRoutingTests(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)
        self.execute = self.enterContext(patch("app.retrieve.get_connection")).return_value.__enter__.return_value.execute
        self.enterContext(patch("app.retrieve.embed_query", return_value=[1.0]))
        self.enterContext(patch("app.answer._get_client"))
        self.generate = self.enterContext(patch("app.answer._generate_with_fallback"))
        self.orange = self.row(1, "orange", "orange_money_cgu", "https://www.orange.ma/orangemoney")
        self.inwi = self.row(2, "inwi", "inwi_money_faq", "https://inwi.ma/fr/faq")
        self.iam = self.row(3, "iam", "iam_mt_cash_faq", "https://www.mtcash.ma/contact/")

    @staticmethod
    def row(idx, op, key, url):
        return (idx, idx, 0, op, "model", 1, {}, key, "FAQ", url,
                "help_page", "v2", "2026-12-26", {}, .9, op)

    def ask(self, question, rows, **options):
        self.execute.return_value.fetchall.return_value = rows
        response = self.api.post("/api/v1/ask", json=dict(question=question, **options))
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_single_lock_and_manual_override(self):
        self.generate.return_value = ("OK", False, [1, 2], "test")
        for q in ("Flexi ?", "Inwi Money", "إنوي"):
            out = self.ask(q, [self.orange, self.inwi])
            self.assertEqual(out["detected_operator"], "inwi")
            self.assertEqual(self.execute.call_args.args[1]["operator"], "inwi")
            self.assertEqual([c["operator"] for c in out["citations"]], ["inwi"])
        out = self.ask("Inwi", [self.orange, self.inwi], operator="orange")
        self.assertEqual(out["operator_mode"], "manual")
        self.assertEqual(out["citations"][0]["operator"], "orange")

    def test_no_orange_fallback(self):
        stale = self.row(4, "inwi", "inwi_money_faq", "https://inwimoney.ma/fr/faq")
        out = self.ask("Inwi ?", [self.orange, stale], operator="all")
        self.assertTrue(out["abstained"])
        self.assertEqual(out["citations"], [])
        self.generate.assert_not_called()

    def test_iam_draft_blocks_single_and_comparison(self):
        from app import operators as ops_mod, retrieve as ret_mod
        without_iam = tuple(item for item in ops_mod.VERIFIED_SOURCES if item[0] != "iam")
        with (
            patch.object(ops_mod, "VERIFIED_SOURCES", without_iam),
            patch.object(ret_mod, "VERIFIED_SOURCES", without_iam),
        ):
            for q in ("Maroc Télécom", "IAM", "Inwi et MT Cash", "إنوي و إم تي كاش"):
                out = self.ask(q, [self.inwi, self.iam], operator="auto")
                self.assertIn("iam", out["detected_operators"])
                self.assertNotIn("iam", self.execute.call_args.args[1]["ops"])
                self.assertTrue(out["abstained"])
        self.generate.assert_not_called()

    def test_comparison_requires_both_citations(self):
        for ids in ([1, 2], [1]):
            self.generate.return_value = ("OK", False, ids, "test")
            out = self.ask("Orange Money vs Inwi", [self.orange, self.inwi, self.iam], top_k=1)
            sql, params = self.execute.call_args.args
            self.assertEqual(set(params["ops"]), {"orange", "inwi"})
            self.assertIn("PARTITION BY operator", sql)
            self.assertEqual(out["detected_operators"], ["orange", "inwi"])
            self.assertEqual(out["abstained"], len(ids) == 1)
            self.assertEqual([c["operator"] for c in out["citations"]],
                             ["orange", "inwi"] if len(ids) == 2 else [])

    def test_unbranded_only_verified_sources(self):
        self.generate.return_value = ("OK", False, [1, 2, 3], "test")
        out = self.ask("Comment payer ?", [self.orange, self.inwi, self.iam])
        self.assertEqual(out["detected_operators"], [])
        self.assertEqual([c["operator"] for c in out["citations"]], ["orange", "inwi", "iam"])

    def test_frontend_auto_payload_accepts_both_aliases(self):
        for mode in ("auto", "all"):
            with self.subTest(mode=mode):
                out = self.ask("Comment payer mon forfait Flexi ?", [self.orange],
                               language="fr", top_k=3, operator=mode)
                self.assertEqual(out["operator_mode"], "auto")
                self.assertEqual(out["detected_operator"], "inwi")
                self.assertEqual(self.execute.call_args.args[1]["operator"], "inwi")
                self.assertTrue(out["abstained"])
                self.assertEqual(out["citations"], [])
        self.generate.assert_not_called()

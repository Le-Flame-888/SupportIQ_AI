from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.answer import _looks_like_abstention, _parse_structured_reply
from app.ingest import (
    _is_metadata_preamble,
    chunk_by_articles,
    chunk_by_headings,
    validate_sources_csv,
)
from app.main import app
from app.reliability import (
    check_expected_facts_coverage,
    check_numeric_grounding,
    evaluate_record_reliability,
    extract_normalized_numbers,
)


class TestIngestChunking(unittest.TestCase):
    def test_metadata_preamble_detection(self) -> None:
        meta_only = "# Titre\n\nSource : https://example.com\nDate de capture : 2026-12-01"
        with_prose = "# Titre\n\nCe document décrit les règles applicables."
        self.assertTrue(_is_metadata_preamble(meta_only))
        self.assertFalse(_is_metadata_preamble(with_prose))

    def test_chunk_by_headings_skips_metadata_preamble(self) -> None:
        md = (
            "# Assistance\n\nSource: https://example.com\nDate copied: 2026-11-30\n\n"
            "## Section A\nContenu A\n\n## Section B\nContenu B"
        )
        chunks = chunk_by_headings(md)
        self.assertEqual([c["heading"] for c in chunks], ["Section A", "Section B"])

    def test_chunk_by_articles_extracts_labels(self) -> None:
        md = (
            "# CGU\n\nVersion : v2.0\n\n"
            "## ARTICLE 1 - PLAFONDS\nTexte 1\n\n"
            "## ARTICLE 2 - CODE\nTexte 2"
        )
        chunks = chunk_by_articles(md)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["heading"], "ARTICLE 1 - PLAFONDS")
        self.assertEqual(chunks[0]["article_label"], "1 - PLAFONDS")
        self.assertEqual(chunks[1]["article_label"], "2 - CODE")


class TestSourceRegistryValidation(unittest.TestCase):
    def _write_registry(self, root: Path, rows: list[dict[str, str]]) -> Path:
        csv_path = root / "sources.csv"
        columns = [
            "source_key",
            "title",
            "source_url",
            "raw_path",
            "doc_type",
            "doc_version",
            "captured_at",
            "chunk_strategy",
        ]
        with csv_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        return csv_path

    def _source_row(self, source_key: str = "orange_money_test") -> dict[str, str]:
        return {
            "source_key": source_key,
            "title": "Test source",
            "source_url": "https://example.com/help",
            "raw_path": "source.md",
            "doc_type": "operations",
            "doc_version": "v1",
            "captured_at": "2026-12-19",
            "chunk_strategy": "headings",
        }

    def test_validate_sources_csv_checks_metadata_and_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "source.md").write_text(
                "# Test source\n\n## Deposit\nSource content.\n",
                encoding="utf-8",
            )
            csv_path = self._write_registry(root, [self._source_row()])

            sources = validate_sources_csv(csv_path, root)

            self.assertEqual(len(sources), 1)
            self.assertEqual(sources[0].source_key, "orange_money_test")
            self.assertEqual(sources[0].chunk_count, 1)
            self.assertEqual(sources[0].raw_path, (root / "source.md").resolve())

    def test_validate_sources_csv_rejects_duplicate_source_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "source.md").write_text("## Source\nContent.\n", encoding="utf-8")
            csv_path = self._write_registry(
                root,
                [self._source_row(), self._source_row()],
            )

            with self.assertRaisesRegex(ValueError, "Duplicate source_key"):
                validate_sources_csv(csv_path, root)

    def test_validate_sources_csv_rejects_missing_files_and_invalid_dates(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            missing_file_csv = self._write_registry(root, [self._source_row()])
            with self.assertRaisesRegex(FileNotFoundError, "Raw source file"):
                validate_sources_csv(missing_file_csv, root)

            (root / "source.md").write_text("## Source\nContent.\n", encoding="utf-8")
            invalid_date_row = self._source_row()
            invalid_date_row["captured_at"] = "19/12/2026"
            invalid_date_csv = self._write_registry(root, [invalid_date_row])
            with self.assertRaisesRegex(ValueError, "Invalid captured_at date"):
                validate_sources_csv(invalid_date_csv, root)


class TestReliabilityMetrics(unittest.TestCase):
    def test_extract_numbers_ignores_dates_versions_and_arabizi(self) -> None:
        text = (
            "1. F 7alat 30/11/2026 wla v2.0, n9dr ntl3 mn 1 000 DH l 20 000 DH "
            "b 10% sur *3 20 DH."
        )
        nums = extract_normalized_numbers(text)
        self.assertEqual(nums, {"1000", "20000", "10", "3", "20"})

    def test_numeric_grounding_catches_hallucination(self) -> None:
        chunks = [{"chunk_id": 1, "content": "Plafond initial 1 000 DH, palier 4 000 DH."}]
        ok = check_numeric_grounding(
            "Le plafond initial est 1 000 DH.", chunks, question="Plafond initial ?"
        )
        bad = check_numeric_grounding(
            "Le plafond initial est 5 000 DH.", chunks, question="Plafond initial ?"
        )
        cited = check_numeric_grounding(
            "Le plafond initial est 1 000 DH [1] [chunk_id=1].", chunks, question="Plafond initial ?"
        )
        bad_cite = check_numeric_grounding(
            "Le plafond initial est 1 000 DH [999].", chunks, question="Plafond initial ?"
        )
        self.assertTrue(ok["numeric_grounded"])
        self.assertFalse(bad["numeric_grounded"])
        self.assertEqual(bad["ungrounded_numbers"], ["5000"])
        self.assertTrue(cited["numeric_grounded"])
        self.assertFalse(bad_cite["numeric_grounded"])
        self.assertEqual(bad_cite["ungrounded_numbers"], ["999"])

    def test_multilingual_fact_coverage_and_reliability(self) -> None:
        cov = check_expected_facts_coverage(
            "التحويل كيوصل فالحين وبلا رسوم مجانا",
            "Gratuit, réception en temps réel.",
        )
        self.assertEqual(cov["fact_coverage"], 1.0)

        rel = evaluate_record_reliability(
            question="Quel est le plafond ?",
            answer="Le plafond initial est 1 000 DH.",
            answerable=True,
            abstained=False,
            hit_at_3=True,
            citations=[{"chunk_id": 1, "source_title": "CGU"}],
            retrieved_chunks=[{"chunk_id": 1, "content": "Plafond initial 1 000 DH."}],
            expected_facts="1 000 DH",
            structural_citations=True,
        )
        self.assertTrue(rel["reliable"])
        self.assertFalse(rel["hallucination_suspected"])

    def test_cash_out_facts_accept_valid_darija_and_reject_amount_typo(self) -> None:
        expected = (
            "إحضار CIN؛ ذكر رقم الهاتف المرتبط بالحساب المراد الخصم منه؛ "
            "تحديد المبلغ المراد سحبه؛ تأكيد العملية باستخدام الرمز السري."
        )
        answer = (
            "قدم بطاقة التعريف الوطنية (CIN)، وأدلي برقم الهاتف المرتبط بالحساب، "
            "والقيمة المطلوبة، ثم أكّد العملية بالكود السري."
        )
        self.assertEqual(
            check_expected_facts_coverage(answer, expected)["fact_coverage"],
            1.0,
        )
        typo_answer = answer.replace("القيمة المطلوبة", "الملغ المرغوب فيه")
        self.assertEqual(
            check_expected_facts_coverage(typo_answer, expected)["fact_coverage"],
            0.75,
        )


class TestAnswerHelpers(unittest.TestCase):
    def test_parse_structured_reply(self) -> None:
        reply = _parse_structured_reply(
            '{"abstained": true, "answer": "Non disponible.", "used_chunk_ids": [1, 2]}'
        )
        self.assertTrue(reply.abstained)
        self.assertEqual(reply.used_chunk_ids, [])

        with self.assertRaises(ValueError):
            _parse_structured_reply('{"abstained": false, "answer": "   ", "used_chunk_ids": []}')

    def test_looks_like_abstention_multilingual(self) -> None:
        self.assertTrue(_looks_like_abstention("Cette information n'est pas disponible."))
        self.assertTrue(_looks_like_abstention("المعلومات غير متوفرة في الوثائق."))
        self.assertTrue(_looks_like_abstention("Samahni hadchi ma mtofrch."))
        self.assertFalse(_looks_like_abstention("C'est gratuit, ma kaynch l'frais."))


class TestFastAPIEndpoints(unittest.TestCase):
    def test_health_endpoint(self) -> None:
        class FakeCursor:
            def __init__(self, row):
                self._row = row

            def fetchone(self):
                return self._row

        class FakeConn:
            def execute(self, sql: str):
                return FakeCursor((1,))

        @contextmanager
        def fake_conn():
            yield FakeConn()

        with patch("app.main.get_connection", fake_conn):
            client = TestClient(app)
            root_resp = client.get("/")
            self.assertEqual(root_resp.status_code, 200)
            self.assertEqual(root_resp.json()["health"], "/health")
            resp = client.get("/health")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json(), {"status": "ok", "db": "connected", "pgvector": True})

    def test_ask_endpoint_exposes_abstained_and_citations(self) -> None:
        mocked_grounded = {
            "question": "Quel est le plafond initial ?",
            "answer": "Le plafond initial est de 1 000 DH.",
            "abstained": False,
            "model_used": "gemini-3.5-flash-lite",
            "citations": [
                {
                    "chunk_id": 31,
                    "heading": "ARTICLE 1 - PLAFONDS",
                    "source_title": "CGU Orange Money",
                    "source_url": "https://www.orange.ma/orangemoney",
                    "similarity": 0.8123,
                    "doc_type": "terms",
                    "doc_version": "v2.0",
                    "captured_at": "2026-12-01",
                }
            ],
        }
        mocked_abstained = {
            "question": "Crédit immobilier ?",
            "answer": "L'information demandée n'est pas disponible dans la documentation fournie.",
            "abstained": True,
            "model_used": "gemini-3.5-flash-lite",
            "citations": [],
        }

        client = TestClient(app)
        with patch("app.main.generate_answer", return_value=mocked_grounded):
            resp = client.post("/api/v1/ask", json={"question": "Quel est le plafond initial ?", "top_k": 3})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertFalse(data["abstained"])
            self.assertEqual(data["model_used"], "gemini-3.5-flash-lite")
            self.assertEqual(data["citations"][0]["doc_type"], "terms")

        with patch("app.main.generate_answer", return_value=mocked_abstained):
            resp = client.post("/api/v1/ask", json={"question": "Crédit immobilier ?"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["abstained"])
            self.assertEqual(data["citations"], [])


if __name__ == "__main__":
    unittest.main()

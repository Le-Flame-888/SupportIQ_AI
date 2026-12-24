import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from app import ingest
from scripts import evaluate


class IngestionControls(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.registry = self.root / "sources.csv"
        with self.registry.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["source_key", "title", "source_url", "raw_path", "doc_type",
                             "doc_version", "captured_at", "chunk_strategy", "operator"])
            for op in ("orange", "iam", "inwi"):
                writer.writerow(["faq", "FAQ", "https://example.org", f"{op}.md",
                                 "help_page", "v1", "2026-12-01", "headings", op])
                text = ingest.DRAFT_MARKER if op == "inwi" else op
                (self.root / f"{op}.md").write_text(f"## FAQ\n{text}", encoding="utf-8")

    @patch("app.ingest.upsert_document_and_chunks")
    def test_last_draft_blocks_entire_batch(self, upsert):
        for scope in ("all", "inwi"):
            with self.assertRaisesRegex(ingest.DraftError, "inwi.md"):
                ingest.ingest_from_sources_csv(self.registry, operator=scope)
        upsert.assert_not_called()

    @patch("app.ingest.upsert_document_and_chunks")
    def test_only_target_document_is_read_and_written(self, upsert):
        (self.root / "orange.md").unlink()
        ingest.ingest_from_sources_csv(self.registry, operator="iam")
        upsert.assert_called_once()
        self.assertEqual(upsert.call_args.kwargs["operator"], "iam")
        self.assertEqual(upsert.call_args.kwargs["raw_path"], self.root / "iam.md")

    @patch("app.ingest.genai.Client")
    @patch("app.ingest.get_connection")
    def test_direct_upsert_rejects_placeholder(self, connect, client):
        with self.assertRaises(ingest.DraftError):
            ingest.upsert_document_and_chunks(
                source_key="faq", title="FAQ", source_url=None,
                raw_path=self.root / "inwi.md", operator="inwi",
            )
        client.assert_not_called()
        connect.assert_not_called()

    @patch("app.ingest.ingest_from_sources_csv")
    def test_cli_drafts_are_validation_only(self, live):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            ingest.main(["--operator", "iam", "--allow-drafts"])
        self.assertEqual(error.exception.code, 2)
        output = io.StringIO()
        with redirect_stdout(output):
            ingest.main(["--operator", "iam", "--validate-only", "--allow-drafts"])
        self.assertEqual({row["operator"] for row in json.loads(output.getvalue())}, {"iam"})
        live.assert_not_called()
        with redirect_stdout(io.StringIO()):
            live.return_value = []
            ingest.main(["--operator", "inwi"])
        self.assertEqual(live.call_args.kwargs["operator"], "inwi")


class EvaluationControls(unittest.TestCase):
    @patch("scripts.evaluate.run_evaluation")
    def test_cli_selects_question_set(self, run):
        for args, operator, filename in [
            ([], "orange", "test_questions.csv"),
            (["--operator", "iam"], "iam", "test_questions_iam.csv"),
            (["--operator", "inwi"], "inwi", "test_questions_inwi.csv"),
        ]:
            evaluate.main(args)
            self.assertEqual(run.call_args.kwargs["operator"], operator)
            self.assertEqual(run.call_args.kwargs["csv_path"].name, filename)

    @patch("app.answer.generate_answer")
    def test_mismatched_fixture_and_evidence_rejected(self, generate):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            fixtures = evaluate.BACKEND_DIR.parent / "eval"
            with self.assertRaisesRegex(ValueError, "Question set"):
                evaluate.run_evaluation(fixtures / "test_questions.csv", dest, operator="iam")
            generate.assert_not_called()
            for field in ("retrieved_chunks", "citations"):
                generate.return_value = {field: [{"operator": "orange"}]}
                with self.assertRaisesRegex(ValueError, "outside operator"):
                    evaluate.run_evaluation(fixtures / "test_questions_iam.csv", dest,
                                            operator="iam", limit=1)
            self.assertEqual(list(dest.iterdir()), [])

    @patch("app.answer.generate_answer")
    def test_results_evidence_and_rescoring_are_isolated(self, generate):
        generate.return_value = dict(answer="", abstained=True, citations=[],
                                     used_chunk_ids=[], invalid_chunk_ids=[], model_used=None)
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            root = Path(folder)
            original = root / "eval_baseline.json"
            original.write_bytes(b"unchanged")
            for op, filename in evaluate.QUESTION_FILES.items():
                path = evaluate.run_evaluation(evaluate.BACKEND_DIR.parent / "eval" / filename,
                                               root, operator=op, limit=1)
                self.assertEqual(generate.call_args.kwargs["operator"], op)
                self.assertEqual(path.parent, root / op)
                for item in (path, evaluate._evidence_path(path)):
                    self.assertEqual(json.loads(item.read_text(encoding="utf-8"))["operator"], op)
                rescored = evaluate.rescore_saved_results(path, root, operator=op)
                self.assertEqual(rescored.parent, root / op)
                self.assertNotEqual(path, rescored)
            with self.assertRaisesRegex(ValueError, "Saved results"):
                evaluate.rescore_saved_results(path, root, operator="orange")
            self.assertEqual(original.read_bytes(), b"unchanged")

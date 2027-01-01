import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)
        self.retrieve = self.enterContext(patch("app.answer.retrieve_chunks"))
        self.retrieve.return_value = [dict(
            chunk_id=42, document_id=2, operator="inwi", source_key="inwi_money_faq",
            source_title="FAQ inwi", source_url="https://inwi.ma/fr/faq", doc_type="help_page",
            doc_version="v1", captured_at=None, similarity=.9, content="4 000 DH",
        )]
        client = self.enterContext(patch("app.answer._get_client"))
        self.generate = client.return_value.models.generate_content
        self.generate.return_value.text = json.dumps({
            "answer": "4 000 DH", "abstained": False, "used_chunk_ids": [42],
        })

    def ask(self, question="Quel plafond ?", **fields):
        return self.api.post("/api/v1/ask", json=dict(question=question, operator="inwi", **fields))

    def test_selected_language_reaches_gemini_and_preserves_citations(self):
        for lang, rule in [("arabizi", "caractères latins"), ("ar", "caractères arabes"),
                           ("fr", "français clair")]:
            with self.subTest(language=lang):
                response = self.ask("Quel plafond ?" if lang != "fr" else "ch7al ?", language=lang)
                self.assertEqual(response.status_code, 200)
                config = self.generate.call_args.kwargs["config"]
                self.assertIn(rule, config.system_instruction)
                self.assertIn("used_chunk_ids", config.system_instruction)
                self.assertIn("4 000 DH", self.generate.call_args.kwargs["contents"])
                result = response.json()
                self.assertEqual(result["answer"], "4 000 DH")
                cite, = result["citations"]
                self.assertEqual((cite["chunk_id"], cite["operator"], cite["source_title"]),
                                 (42, "inwi", "FAQ inwi"))

    def test_missing_and_null_follow_question(self):
        for fields in ({}, {"language": None}):
            self.assertEqual(self.ask("ch7al l plafond ?", **fields).status_code, 200)
            rule = self.generate.call_args.kwargs["config"].system_instruction
            self.assertIn("langue et le registre de la question", rule)
            self.assertIn("Arabizi", rule)

    def test_unknown_language_rejected_before_retrieval(self):
        for invalid in ("en", "ARABIZI", "", 1):
            self.assertEqual(self.ask(language=invalid).status_code, 422)
        self.retrieve.assert_not_called()

    def test_no_evidence_abstains_in_requested_script(self):
        self.retrieve.return_value = []
        for fields, fragment in [({}, "ma kaynach"), ({"language": "fr"}, "disponible"),
                                 ({"language": "ar"}, "الوثائق"), ({"language": "arabizi"}, "ma kaynach")]:
            result = self.ask("ch7al l plafond ?", **fields).json()
            self.assertTrue(result["abstained"])
            self.assertIn(fragment, result["answer"])
            self.assertEqual(result["citations"], [])
        self.generate.assert_not_called()

    def test_invalid_citations_and_empty_abstention_use_arabizi(self):
        for abstained in (True, False):
            self.generate.return_value.text = json.dumps({
                "answer": "" if abstained else "Unsupported", "abstained": abstained,
                "used_chunk_ids": [999],
            })
            result = self.ask(language="arabizi").json()
            self.assertTrue(result["abstained"])
            self.assertIn("ma kaynach", result["answer"])
            self.assertEqual(result["citations"], [])

    def test_mixed_script_retries_once_with_original_evidence(self):
        def reply(answer):
            return SimpleNamespace(text=json.dumps({
                "answer": answer, "abstained": False, "used_chunk_ids": [42],
            }))

        for fields, wrong, right in [
            ({}, "L plafond هو 4 000 DH", "L plafond howa 4 000 DH"),
            ({"language": "ar"}, "السقف 4 000 DH\n- Paliers disponibles", "السقف 4 000 DH"),
            (
                {"language": "ar"},
                "T9dar diri depu f point de vente agree MT Cash w SMS kay أكدي.",
                "تقدر دير الإيداع في نقطة بيع معتمدة MT Cash.",
            ),
        ]:
            self.generate.reset_mock()
            self.generate.side_effect = [reply(wrong), reply(right)]
            result = self.ask("ch7al l plafond ?", **fields).json()
            self.assertEqual(self.generate.call_count, 2)
            self.assertEqual(result["answer"], right)
            self.assertEqual(result["citations"][0]["chunk_id"], 42)

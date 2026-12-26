from io import BytesIO
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app import uploads
from app.main import app


def pdf_bytes(text=""):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F"): font})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F 12 Tf 10 100 Td ({text}) Tj ET".encode())
        page.replace_contents(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.store = uploads.SessionStore()
        self.enterContext(patch.object(uploads, "store", self.store))
        self.retrieve = self.enterContext(patch("app.answer.retrieve_chunks", return_value=[]))
        self.enterContext(patch("app.answer._get_client"))
        self.generate = self.enterContext(patch("app.answer._generate_with_fallback"))
        self.generate.return_value = ("OK", False, [-1], "test")

    def upload(self, file, key=None):
        return self.client.post("/api/v1/uploads", files={"file": file},
                                data={"session_id": key} if key else {})

    def pdf(self, text, key=None):
        response = self.upload((text + ".pdf", pdf_bytes(text), "application/pdf"), key)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["session_id"]

    def ask(self, key=None, operator="inwi"):
        return self.client.post("/api/v1/ask", json={
            "question": "test", "operator": operator, "session_id": key,
        })

    def test_sessions_do_not_share_documents_or_fall_back(self):
        a, b = self.pdf("alpha"), self.pdf("beta")
        self.assertNotEqual(a, b)
        self.assertEqual(self.pdf("gamma", a), a)
        for key, expected, forbidden in [(a, "alpha", "beta"), (b, "beta", "gamma")]:
            self.assertTrue(self.ask(key, "inwi").json()["abstained"])
            self.assertEqual(self.ask(key, "all").json()["citations"][0]["source_title"], expected + ".pdf")
            prompt = self.generate.call_args.args[1]
            self.assertIn(expected, prompt)
            self.assertNotIn(forbidden, prompt)
        self.assertTrue(self.ask().json()["abstained"])
        self.assertEqual(self.ask("a" * 43).status_code, 404)
        self.assertEqual(self.client.delete("/api/v1/uploads", headers={"X-Session-Id": a}).status_code, 204)
        self.assertEqual(self.ask(a).status_code, 404)
        self.assertEqual(self.ask(b).status_code, 200)

    def test_expired_session_rejected_and_cleaned(self):
        key = self.pdf("alpha")
        self.store.data[key].expires = 0
        self.store.cleanup()
        self.assertNotIn(key, self.store.data)
        self.assertEqual(self.ask(key).status_code, 404)
        self.retrieve.assert_not_called()

    def test_scanned_and_invalid_files(self):
        for file, status in [
            (("empty.pdf", b"", "application/pdf"), 400),
            (("scan.pdf", pdf_bytes(), "application/pdf"), 400),
            (("x.txt", b"text", "text/plain"), 415),
            (("fake.pdf", b"hello", "application/pdf"), 415),
            (("fake.png", b"hello", "image/png"), 415),
            (("big.pdf", b"x" * (uploads.MAX_BYTES + 1), "application/pdf"), 413),
            (("huge.pdf", b"x" * (uploads.MAX_BODY + 1), "application/pdf"), 413),
        ]:
            with self.subTest(name=file[0]):
                self.assertEqual(self.upload(file).status_code, status)
        self.assertFalse(self.store.data)

    @patch("app.uploads.transcribe", return_value="texte OCR")
    def test_images_and_mime_mismatch(self, ocr):
        for fmt, ext in [("PNG", "png"), ("JPEG", "jpg"), ("WEBP", "webp")]:
            buf = BytesIO()
            Image.new("RGB", (8, 8)).save(buf, fmt)
            result = self.upload(("scan." + ext, buf.getvalue(), "image/" + fmt.lower()))
            self.assertEqual(result.status_code, 201, result.text)
            self.assertEqual(self.store.read(result.json()["session_id"])[0]["content"], "texte OCR")
        self.assertEqual(self.upload(("fake.png", buf.getvalue(), "image/png")).status_code, 415)
        self.assertEqual(ocr.call_count, 3)

    def test_merged_citations_and_operator_scope(self):
        key = self.pdf("alpha")
        self.retrieve.return_value = [dict(
            chunk_id=7, document_id=2, source_key="orange_money_faq", source_title="FAQ",
            source_url="https://www.orange.ma/orangemoney/Les-ressources-pratiques/Besoin-d-aide",
            doc_type="help_page", doc_version="v1", captured_at=None,
            similarity=.8, content="Official", operator="orange",
        )]
        self.generate.return_value = ("OK", False, [7, -1, 999], "test")
        for op in ("orange", "all"):
            result = self.ask(key, op).json()
            prompt = self.generate.call_args.args[1]
            self.assertNotIn("[Extrait #", prompt)
            self.assertIn("chunk_id=7]", prompt)
            self.assertIn("chunk_id=-1]", prompt)
            self.assertEqual(self.retrieve.call_args.kwargs["operator"], op)
            self.assertEqual([(c["source_scope"], c["operator"]) for c in result["citations"]],
                             [("official", "orange"), ("session", None)])
            self.assertEqual(result["citations"][1]["heading"], "Page 1")
        self.generate.return_value = ("Bad", False, [-99], "test")
        self.assertTrue(self.ask(key).json()["abstained"])

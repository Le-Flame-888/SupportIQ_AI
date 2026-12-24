import base64
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.voice import MAX_BYTES


# Container prefixes for request/response contract tests, no recorded speech.
WAV = b"RIFF" + bytes(4) + b"WAVE" + bytes(40)
WEBM = b"\x1a\x45\xdf\xa3" + bytes(8) + b"webm"


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def record(self, name="q.webm", data=WEBM, mime="audio/webm", language="fr"):
        return self.client.post("/api/v1/voice/stt", files={"file": (name, data, mime)},
                                data={"language": language})

    @patch("app.voice.transcribe", return_value="ch7al l plafond ?")
    def test_browser_formats(self, transcribe):
        for name, data, mime, normalized in [
            ("q.webm", WEBM, "audio/webm;codecs=opus", "audio/webm"),
            ("q.ogg", b"OggS" + bytes(20), "audio/ogg", "audio/ogg"),
            ("q.mp3", b"ID3" + bytes(20), "audio/mp3", "audio/mpeg"),
            ("q.wav", WAV, "audio/wav", "audio/wav"),
            ("q.m4a", bytes(4) + b"ftyp" + bytes(16), "audio/mp4", "audio/m4a"),
        ]:
            with self.subTest(name=name):
                response = self.record(name, data, mime, "arabizi")
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["text"], "ch7al l plafond ?")
                self.assertEqual(response.headers["cache-control"], "no-store")
                transcribe.assert_called_with(data, normalized, "arabizi")

    @patch("app.voice.transcribe")
    def test_invalid_audio_never_sent(self, provider):
        self.assertEqual(self.record(data=b"").status_code, 400)
        self.assertEqual(self.record(data=WAV).status_code, 415)
        self.assertEqual(self.record(name="x.exe").status_code, 415)
        self.assertEqual(self.record(mime="text/plain").status_code, 415)
        self.assertEqual(self.record(language="en").status_code, 422)
        self.assertEqual(self.record(data=WEBM + bytes(MAX_BYTES)).status_code, 413)
        self.assertEqual(self.record(data=WEBM + bytes(MAX_BYTES + 20000)).status_code, 413)
        provider.assert_not_called()

    @patch("app.voice.genai.Client")
    def test_transcription_prompt_and_no_speech(self, client):
        generate = client.return_value.__enter__.return_value.models.generate_content
        generate.return_value.text = '{"text": "  "}'
        self.assertEqual(self.record(language="ar").status_code, 422)
        self.assertIn("écriture arabe", generate.call_args.kwargs["contents"][1])
        generate.return_value.text = '{"text": "Bonjour"}'
        self.assertEqual(self.record().json(), {"text": "Bonjour"})

    @patch("app.voice.synthesize")
    def test_tts_input_validation(self, provider):
        for payload in ({"text": " "}, {"text": "a" * 5001}, {"text": "x", "language": "en"}, {}):
            self.assertEqual(self.client.post("/api/v1/voice/tts", json=payload).status_code, 422)
        provider.assert_not_called()

    @patch("app.voice.httpx.post")
    def test_read_aloud_languages_and_audio_contract(self, post):
        post.return_value.json.return_value = {"steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": base64.b64encode(WAV).decode()},
        ]}]}
        for lang, hint in [("fr", "français"), ("ar", "écriture arabe"), ("arabizi", "Arabizi")]:
            response = self.client.post("/api/v1/voice/tts", json={"text": "1 000 DH", "language": lang})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-type"], "audio/wav")
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.content, WAV)
            payload = post.call_args.kwargs["json"]
            self.assertFalse(payload["store"])
            part = payload["input"][0]["content"][0]
            self.assertEqual(part["text"], "1 000 DH")
            self.assertIn(hint, part["annotations"][0]["style"])

    @patch("app.voice.transcribe", side_effect=httpx.TimeoutException("private"))
    @patch("app.voice.synthesize", side_effect=RuntimeError("private"))
    def test_provider_errors_are_masked(self, synthesize, transcribe):
        response = self.client.post("/api/v1/voice/tts", json={"text": "test"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("private", response.text)
        response = self.record()
        self.assertEqual(response.status_code, 504)
        self.assertNotIn("private", response.text)

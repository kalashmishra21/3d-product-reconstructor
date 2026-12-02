"""GPU-independent authentication, request, and manifest tests."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from contract import MAX_IMAGE_BYTES, authorize, authorize_request, build_readiness, validate_image_bytes  # noqa: E402
EXPECTED_SHA = "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee"


class ContractTests(unittest.TestCase):
    def test_bearer_auth(self):
        token = "t" * 48
        self.assertTrue(authorize(f"Bearer {token}", token))
        self.assertTrue(authorize(f"bearer {token}", token))
        self.assertFalse(authorize(None, token))
        self.assertFalse(authorize(f"Bearer {token}x", token))
        self.assertFalse(authorize(f"Bearer {token}", "short"))

    def test_separate_worker_header_with_hf_bearer(self):
        worker = "w" * 48
        self.assertTrue(authorize_request({"authorization": "Bearer hf-user-token", "x-pixel3mesh-token": worker}, worker))
        self.assertFalse(authorize_request({"authorization": f"Bearer {worker}", "x-pixel3mesh-token": "wrong"}, worker))
        self.assertTrue(authorize_request({"authorization": f"Bearer {worker}"}, worker))

    def test_signatures_and_octet_stream(self):
        samples = [
            (b"\xff\xd8\xff" + b"x" * 16, "image/jpeg", "JPEG"),
            (b"\x89PNG\r\n\x1a\n" + b"x" * 16, "application/octet-stream", "PNG"),
            (b"RIFF" + b"xxxx" + b"WEBP" + b"x" * 8, "image/webp", "WEBP"),
        ]
        for body, mime, expected in samples:
            with self.subTest(expected=expected):
                self.assertEqual(validate_image_bytes(body, mime), expected)

    def test_bad_format_and_mime_mismatch(self):
        with self.assertRaisesRegex(ValueError, "content_type_mismatch"):
            validate_image_bytes(b"\xff\xd8\xffx", "image/png")
        with self.assertRaisesRegex(ValueError, "unsupported_image_format"):
            validate_image_bytes(b"not image", "application/octet-stream")

    def test_size_limits(self):
        with self.assertRaisesRegex(ValueError, "empty_image"):
            validate_image_bytes(b"", "application/octet-stream")
        with self.assertRaisesRegex(ValueError, "image_too_large"):
            validate_image_bytes(b"x" * (MAX_IMAGE_BYTES + 1), "application/octet-stream")

    def test_readiness_contract(self):
        self.assertEqual(build_readiness(True, 9.5), {
            "ok": True, "ready": True, "model": "TripoSR",
            "checkpoint_sha256": EXPECTED_SHA, "device": "cuda", "model_init_ms": 9.5,
        })
        self.assertFalse(build_readiness(False, 0)["ready"])

    def test_manifest_values(self):
        manifest = json.loads((HERE / "model_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["checkpoint_bytes"], 1677246742)
        self.assertEqual(manifest["checkpoint_sha256"], EXPECTED_SHA)
        self.assertEqual(manifest["runtime"]["python"], "3.10.13")
        self.assertEqual(manifest["runtime"]["torch"], "2.8.0")
        self.assertEqual(manifest["runtime"]["transformers"], "4.35.0")
        self.assertEqual(manifest["runtime"]["tokenizers"], "0.14.1")
        self.assertEqual(manifest["runtime"]["huggingface_hub"], "0.17.3")
        self.assertEqual(manifest["runtime"]["gradio"], "4.7.1")
        self.assertEqual(manifest["inference"]["mesh_resolution"], 256)
        self.assertEqual(manifest["inference"]["renderer_chunk_size"], 8192)
        self.assertEqual(manifest["inference"]["foreground_resize"], 0.85)
        self.assertEqual(manifest["inference"]["background_color"], 0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)

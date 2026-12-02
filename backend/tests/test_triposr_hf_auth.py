"""Render-to-ZeroGPU credential separation regression tests."""
from __future__ import annotations

from io import BytesIO
import json

import app.triposr_inference as inference


class FakeResponse:
    headers = {"Content-Encoding": "identity"}

    def __init__(self):
        self.body = BytesIO(json.dumps({"ok": True, "ready": True}).encode())

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def geturl(self):
        return "https://worker.example/ready"

    def read(self, size=-1):
        return self.body.read(size)


class FakeOpener:
    def __init__(self):
        self.request = None

    def open(self, request, timeout):
        self.request = request
        assert timeout == 240
        return FakeResponse()


def setup(monkeypatch, *, hf_token=""):
    monkeypatch.setenv("TRIPOSR_REMOTE_URL", "https://worker.example")
    monkeypatch.setenv("TRIPOSR_REMOTE_TOKEN", "worker-secret-" + "w" * 40)
    if hf_token:
        monkeypatch.setenv("TRIPOSR_REMOTE_HF_TOKEN", hf_token)
    else:
        monkeypatch.delenv("TRIPOSR_REMOTE_HF_TOKEN", raising=False)
    opener = FakeOpener()
    monkeypatch.setattr(inference.urllib.request, "build_opener", lambda *_args: opener)
    return opener


def test_zerogpu_uses_hf_auth_and_separate_worker_secret(monkeypatch):
    opener = setup(monkeypatch, hf_token="hf-read-only-" + "h" * 40)

    assert inference.worker._remote_request("ready")["ready"] is True

    assert opener.request.get_header("Authorization") == "Bearer hf-read-only-" + "h" * 40
    assert opener.request.get_header("X-pixel3mesh-token") == "worker-secret-" + "w" * 40


def test_colab_legacy_single_bearer_contract_is_preserved(monkeypatch):
    opener = setup(monkeypatch)

    assert inference.worker._remote_request("ready")["ready"] is True

    assert opener.request.get_header("Authorization") == "Bearer worker-secret-" + "w" * 40
    assert opener.request.get_header("X-pixel3mesh-token") is None


def test_inference_sends_raw_image_with_both_zero_gpu_credentials(monkeypatch):
    opener = setup(monkeypatch, hf_token="hf-read-only-" + "h" * 40)

    inference.worker._remote_request("infer", b"image-bytes")

    assert opener.request.get_method() == "POST"
    assert opener.request.data == b"image-bytes"
    assert opener.request.get_header("Content-type") == "application/octet-stream"
    assert opener.request.get_header("Authorization") == "Bearer hf-read-only-" + "h" * 40
    assert opener.request.get_header("X-pixel3mesh-token") == "worker-secret-" + "w" * 40


def test_short_hf_token_is_rejected_before_request(monkeypatch):
    opener = setup(monkeypatch, hf_token="short")

    try:
        inference.worker._remote_request("ready")
    except inference.TripoSRUnavailable as error:
        assert "Hugging Face authentication" in str(error)
    else:
        raise AssertionError("Short Hugging Face token was accepted")

    assert opener.request is None

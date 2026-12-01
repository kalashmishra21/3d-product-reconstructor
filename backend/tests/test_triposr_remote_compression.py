"""Regression coverage for bounded compressed remote mesh responses."""

from __future__ import annotations

from io import BytesIO
import gzip
import json

import pytest
from fastapi import HTTPException

import app.triposr_inference as inference


class FakeResponse:
    def __init__(self, body: bytes, encoding: str = "identity") -> None:
        self._body = BytesIO(body)
        self.headers = {"Content-Encoding": encoding}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def geturl(self) -> str:
        return "https://worker.example/infer"

    def read(self, size: int = -1) -> bytes:
        return self._body.read(size)


class FakeOpener:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.request = None

    def open(self, request, timeout: float):
        self.request = request
        assert timeout == 240
        return self.response


def configure_remote(monkeypatch, body: bytes, encoding: str = "identity") -> FakeOpener:
    monkeypatch.setenv("TRIPOSR_REMOTE_URL", "https://worker.example")
    monkeypatch.setenv("TRIPOSR_REMOTE_TOKEN", "x" * 48)
    opener = FakeOpener(FakeResponse(body, encoding))
    monkeypatch.setattr(inference.urllib.request, "build_opener", lambda *_args: opener)
    return opener


def test_remote_worker_decodes_gzip_json_and_keeps_request_contract(monkeypatch):
    expected = {"ok": True, "prediction": {"vertices": [[0.0, 1.0, 2.0]]}}
    compressed = gzip.compress(json.dumps(expected).encode("utf-8"))
    opener = configure_remote(monkeypatch, compressed, "gzip")

    result = inference.worker._remote_request("infer", b"image-bytes")

    assert result == expected
    assert opener.request.get_header("Accept-encoding") == "gzip"
    assert opener.request.data == b"image-bytes"


def test_remote_worker_rejects_gzip_expansion_above_response_limit(monkeypatch):
    monkeypatch.setattr(inference, "MAX_REMOTE_RESPONSE_BYTES", 64)
    compressed = gzip.compress(json.dumps({"ok": True, "padding": "x" * 100}).encode("utf-8"))
    configure_remote(monkeypatch, compressed, "gzip")

    with pytest.raises(inference.TripoSRUnavailable, match="size limit"):
        inference.worker._remote_request("infer", b"image-bytes")


def test_remote_worker_rejects_unsupported_content_encoding(monkeypatch):
    body = json.dumps({"ok": True}).encode("utf-8")
    configure_remote(monkeypatch, body, "br")

    with pytest.raises(inference.TripoSRUnavailable, match="unsupported encoding"):
        inference.worker._remote_request("ready")


@pytest.mark.parametrize("damage", ["truncated", "corrupt"])
def test_invalid_gzip_readiness_returns_unavailable(monkeypatch, damage):
    compressed = gzip.compress(bytes(500))
    if damage == "truncated":
        body = compressed[:-8]
    else:
        corrupted = bytearray(compressed)
        corrupted[12] = 255
        body = bytes(corrupted)
    configure_remote(monkeypatch, body, "gzip")

    with pytest.raises(HTTPException) as raised:
        inference.readiness(user={"sub": "test-user"})

    assert raised.value.status_code == 503

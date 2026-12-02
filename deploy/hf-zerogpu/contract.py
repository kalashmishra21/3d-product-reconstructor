"""Dependency-free helpers for authenticated Render-compatible requests."""
from __future__ import annotations
import hmac
from typing import Final

MAX_IMAGE_BYTES: Final = 10 * 1024 * 1024
MAX_IMAGE_PIXELS: Final = 25_000_000
MAX_RESPONSE_BYTES: Final = 64 * 1024 * 1024
SUPPORTED: Final = {
    "image/jpeg": ("JPEG", b"\xff\xd8\xff"),
    "image/png": ("PNG", b"\x89PNG\r\n\x1a\n"),
    "image/webp": ("WEBP", b"RIFF"),
}


def authorize(header: str | None, expected_token: str) -> bool:
    if len(expected_token) < 32 or not header:
        return False
    scheme, separator, supplied = header.partition(" ")
    return bool(separator and scheme.lower() == "bearer" and supplied and
                hmac.compare_digest(supplied.encode(), expected_token.encode()))


def authorize_request(headers: dict[str, str], expected_token: str) -> bool:
    """Accept the legacy bearer or a separate worker header beside HF auth."""
    service_token = headers.get("x-pixel3mesh-token")
    auth_header = f"Bearer {service_token}" if service_token else headers.get("authorization")
    return authorize(auth_header, expected_token)


def validate_image_bytes(data: bytes, content_type: str | None) -> str:
    if not data:
        raise ValueError("empty_image")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("image_too_large")
    declared = (content_type or "").lower().split(";", 1)[0].strip()
    if declared and declared not in ("application/octet-stream", *SUPPORTED):
        raise ValueError("unsupported_content_type")
    for mime, (fmt, signature) in SUPPORTED.items():
        matches = (len(data) >= 12 and data.startswith(signature) and data[8:12] == b"WEBP") if fmt == "WEBP" else data.startswith(signature)
        if matches:
            if declared.startswith("image/") and declared != mime:
                raise ValueError("content_type_mismatch")
            return fmt
    raise ValueError("unsupported_image_format")


def build_readiness(initialized: bool, model_init_ms: float) -> dict:
    return {
        "ok": True, "ready": bool(initialized), "model": "TripoSR",
        "checkpoint_sha256": "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee",
        "device": "cuda", "model_init_ms": round(float(model_init_ms), 1),
    }

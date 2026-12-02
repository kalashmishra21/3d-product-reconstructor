"""One-shot authenticated inference capture with atomic response persistence.

Secrets are read only from the process environment and never printed. The raw
response stays as .partial until it is fully received and geometry validates.
This script intentionally does not retry POST requests because retries spend
additional ZeroGPU quota.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


URL = "https://kalashmishra21-pixel3mesh-inference.hf.space/infer"
MAX_RESPONSE_BYTES = 64 * 1024 * 1024


def validate(payload: dict) -> dict:
    prediction = payload.get("prediction")
    if payload.get("ok") is not True or not isinstance(prediction, dict):
        raise ValueError("response_contract_invalid")
    vertices = prediction.get("vertices")
    faces = prediction.get("faces")
    colors = prediction.get("vertex_colors")
    if prediction.get("schema_version") != 3:
        raise ValueError("unsupported_geometry_schema")
    if not isinstance(vertices, list) or not vertices or not isinstance(faces, list) or not faces:
        raise ValueError("empty_geometry")
    if not isinstance(colors, list) or len(colors) != len(vertices):
        raise ValueError("vertex_color_count_mismatch")
    if any(len(row) != 3 or not all(math.isfinite(float(n)) for n in row) for row in vertices):
        raise ValueError("invalid_vertices")
    if any(len(row) != 3 or any(type(i) is not int or i < 0 or i >= len(vertices) for i in row) for row in faces):
        raise ValueError("invalid_face_indices")
    if any(len(row) < 3 or any(type(n) is not int or not 0 <= n <= 255 for n in row) for row in colors):
        raise ValueError("invalid_vertex_colors")
    summary = {
        "model": prediction.get("model"),
        "schema_version": prediction["schema_version"],
        "vertices": len(vertices),
        "faces": len(faces),
        "colors": len(colors),
        "preprocessing_ms": prediction.get("preprocessing_ms"),
        "inference_and_extraction_ms": prediction.get("inference_and_extraction_ms"),
        "model_init_ms": prediction.get("model_init_ms"),
        "gpu_name": prediction.get("gpu_name"),
        "gpu_total_memory_mb": prediction.get("gpu_total_memory_mb"),
        "gpu_peak_allocated_mb": prediction.get("gpu_peak_allocated_mb"),
        "gpu_peak_reserved_mb": prediction.get("gpu_peak_reserved_mb"),
        "bounds_min": [min(float(v[i]) for v in vertices) for i in range(3)],
        "bounds_max": [max(float(v[i]) for v in vertices) for i in range(3)],
    }
    return summary


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: capture_inference.py IMAGE_PATH OUTPUT_JSON", file=sys.stderr)
        return 2
    service_token = os.environ.get("PIXEL3MESH_WORKER_TOKEN", "")
    if len(service_token) < 32:
        print("missing_worker_token", file=sys.stderr)
        return 2
    from huggingface_hub import get_token

    hf_token = get_token()
    if not hf_token or len(hf_token) < 32:
        print("missing_huggingface_token", file=sys.stderr)
        return 2
    image_path = Path(sys.argv[1]).resolve(strict=True)
    output_path = Path(sys.argv[2]).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = output_path.with_suffix(output_path.suffix + ".partial")
    report_path = output_path.with_suffix(output_path.suffix + ".report.json")
    headers = {
        "Authorization": f"Bearer {hf_token}",
        "X-Pixel3Mesh-Token": service_token,
        "Content-Type": "application/octet-stream",
        "Content-Length": str(image_path.stat().st_size),
    }
    started = time.perf_counter()
    digest = hashlib.sha256()
    total = 0
    request = urllib.request.Request(URL, data=image_path.read_bytes(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=900) as response, partial_path.open("wb") as target:
            if response.status != 200:
                raise RuntimeError(f"inference_http_{response.status}")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_RESPONSE_BYTES:
                    raise ValueError("response_too_large")
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            os.fsync(target.fileno())
        raw = partial_path.read_bytes()
        payload = json.loads(raw)
        summary = validate(payload)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        os.replace(partial_path, output_path)
        report = {
            "status": "complete",
            "http_status": 200,
            "total_client_ms": round((time.perf_counter() - started) * 1000, 1),
            "response_bytes": total,
            "response_sha256": digest.hexdigest(),
            "output": str(output_path),
            **summary,
        }
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, separators=(",", ":")))
        return 0
    except urllib.error.HTTPError as exc:
        print(f"inference_http_{exc.code}", file=sys.stderr)
        return 1
    except Exception as exc:
        # Keep the partial file for diagnosis/recovery; never retry inference.
        print(f"capture_failed:{type(exc).__name__}:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

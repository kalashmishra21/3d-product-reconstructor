"""Gradio Server with authenticated Render-compatible inference endpoints."""
from __future__ import annotations
import os

# Import before Gradio/PyTorch so ZeroGPU installs CUDA emulation first.
import spaces

import hashlib
import json
import logging
import re
import shutil
import sys
import tarfile
import tempfile
import threading
import urllib.request
import warnings
from io import BytesIO
from pathlib import Path, PurePosixPath

import gradio as gr
import torch
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from huggingface_hub import hf_hub_download
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from contract import (
    MAX_IMAGE_BYTES,
    MAX_IMAGE_PIXELS,
    MAX_RESPONSE_BYTES,
    authorize_request,
    build_readiness,
    validate_image_bytes,
)

ROOT = Path(os.environ.get("TRIPOSR_ROOT", "/tmp/pixel3mesh-triposr")).resolve()
MODEL_REPO = "stabilityai/TripoSR"
MODEL_REVISION = "5b521936b01fbe1890f6f9baed0254ab6351c04a"
UPSTREAM_REVISION = "107cefdc244c39106fa830359024f6a2f1c78871"
CHECKPOINT_SHA256 = "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee"
CHECKPOINT_BYTES = 1677246742
CONFIG_SHA256 = "74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62"
U2NETP_SHA256 = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
U2NETP_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx"
TOKEN = os.environ.get("TRIPOSR_REMOTE_TOKEN", "")
MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024
GPU_DURATION = 90

if len(TOKEN) < 32:
    raise RuntimeError("TRIPOSR_REMOTE_TOKEN Space secret must be configured (32+ characters).")
if (sys.version_info.major, sys.version_info.minor, sys.version_info.micro) != (3, 10, 13):
    raise RuntimeError(f"Unsupported ZeroGPU Python runtime: {sys.version}")
torch_version = re.match(r"^(\d+)\.(\d+)", torch.__version__)
if not torch_version or tuple(map(int, torch_version.groups())) < (2, 8):
    raise RuntimeError(f"Unsupported ZeroGPU PyTorch runtime: {torch.__version__}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_limited(url: str, destination: Path, max_bytes: int) -> None:
    partial = destination.with_suffix(destination.suffix + ".partial")
    try:
        with urllib.request.urlopen(url, timeout=90) as response, partial.open("wb") as output:
            length = response.headers.get("Content-Length")
            if length and int(length) > max_bytes:
                raise RuntimeError("Pinned artifact exceeds download limit")
            total = 0
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise RuntimeError("Artifact exceeded download limit")
                output.write(chunk)
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def ensure_upstream() -> None:
    upstream = ROOT / "upstream"
    marker = upstream / "REVISION.txt"
    if marker.is_file() and marker.read_text(encoding="utf-8").strip() == UPSTREAM_REVISION:
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    archive = ROOT / "upstream.tar.gz"
    if not archive.is_file():
        download_limited(
            f"https://codeload.github.com/VAST-AI-Research/TripoSR/legacy.tar.gz/{UPSTREAM_REVISION}",
            archive,
            MAX_DOWNLOAD_BYTES,
        )
    staging = ROOT / "upstream.staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    with tarfile.open(archive, "r:gz") as bundle:
        for member in bundle.getmembers():
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2 or ".." in parts or parts[0].startswith("/"):
                continue
            if parts[1] == "tsr":
                relative = PurePosixPath(*parts[1:])
                target = staging.joinpath(*relative.parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = bundle.extractfile(member)
                    if source is None:
                        raise RuntimeError("Cannot read pinned upstream source")
                    with source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)
            elif parts[1] == "LICENSE" and member.isfile():
                source = bundle.extractfile(member)
                if source is not None:
                    with source, (ROOT / "UPSTREAM_LICENSE").open("wb") as output:
                        shutil.copyfileobj(source, output)
    if not (staging / "tsr" / "system.py").is_file():
        raise RuntimeError("Pinned upstream source has no tsr/system.py")
    (staging / "REVISION.txt").write_text(UPSTREAM_REVISION + "\n", encoding="utf-8")
    if upstream.exists():
        shutil.rmtree(upstream)
    staging.replace(upstream)


def prepare_artifacts() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    checkpoint = Path(
        hf_hub_download(repo_id=MODEL_REPO, filename="model.ckpt", revision=MODEL_REVISION)
    )
    config = Path(
        hf_hub_download(repo_id=MODEL_REPO, filename="config.yaml", revision=MODEL_REVISION)
    )
    if checkpoint.stat().st_size != CHECKPOINT_BYTES or sha256_file(checkpoint) != CHECKPOINT_SHA256:
        raise RuntimeError("Official checkpoint size or SHA-256 verification failed")
    if sha256_file(config) != CONFIG_SHA256:
        raise RuntimeError("Official model config SHA-256 verification failed")

    model_dir = ROOT / "model"
    if model_dir.is_symlink() or model_dir.is_file():
        model_dir.unlink()
    elif model_dir.exists():
        shutil.rmtree(model_dir)
    model_dir.symlink_to(checkpoint.parent, target_is_directory=True)

    inference_dir = ROOT / "inference"
    inference_dir.mkdir(parents=True, exist_ok=True)
    os.environ["U2NET_HOME"] = str(inference_dir)
    background = inference_dir / "u2netp.onnx"
    if not background.exists():
        download_limited(U2NETP_URL, background, 100 * 1024 * 1024)
    if sha256_file(background) != U2NETP_SHA256:
        raise RuntimeError("U2NETP SHA-256 verification failed")

    compat_dir = ROOT / "compat"
    compat_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "compat" / "torchmcubes.py", compat_dir / "torchmcubes.py")
    ensure_upstream()
    os.environ["TRIPOSR_ROOT"] = str(ROOT)
    os.environ["TRIPOSR_CHECKPOINT_SHA256"] = CHECKPOINT_SHA256
    os.environ["TRIPOSR_DEVICE"] = "cuda"
    os.environ["TRIPOSR_RESOLUTION"] = "256"


prepare_artifacts()
sys.path.insert(0, str(ROOT / "upstream"))
import triposr_worker as worker

MODEL_INIT_MS = worker.load_model_once()
if worker.DEVICE != "cuda" or worker.RESOLUTION != 256:
    raise RuntimeError("Worker settings differ from the verified manifest")

demo = gr.Blocks(title="Pixel3Mesh Inference")
with demo:
    gr.Markdown("# Pixel3Mesh Inference")
    gr.Markdown("Authenticated image reconstruction API. Use the protected `/ready` and `/infer` endpoints.")
api = FastAPI(title="Pixel3Mesh Inference API")
inference_lock = threading.Lock()


def authenticate(request: Request | gr.Request) -> None:
    headers = getattr(request, "headers", {}) or {}
    if not authorize_request(headers, TOKEN):
        raise HTTPException(status_code=401, detail="Invalid inference authorization.")


def decode_image(data: bytes, image_format: str) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format != image_format:
                    raise HTTPException(status_code=415, detail="Image format does not match its bytes.")
                width, height = image.size
                if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                    raise HTTPException(status_code=413, detail="Image exceeds the 25-megapixel limit.")
                if getattr(image, "n_frames", 1) > 1:
                    raise HTTPException(status_code=415, detail="Animated images are not supported.")
                image.load()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(status_code=422, detail="Unable to decode image.") from exc


def run_gpu(image_png: bytes, preprocessing_ms: float) -> dict:
    with inference_lock:
        return infer_gpu(image_png, preprocessing_ms)


@spaces.GPU(duration=GPU_DURATION)
def infer_gpu(image_png: bytes, preprocessing_ms: float) -> dict:
    """Run verified scene inference, density extraction, and vertex colors."""
    return worker.infer_preprocessed(image_png, preprocessing_ms)


@api.get("/ready")
async def ready(request: Request) -> dict:
    """Check model readiness without consuming an inference allocation."""
    authenticate(request)
    return build_readiness(MODEL_INIT_MS >= 0, MODEL_INIT_MS)


@api.post("/infer")
async def infer(request: Request) -> Response:
    """Keep the existing Render raw-image request contract."""
    authenticate(request)
    length = request.headers.get("content-length")
    if length:
        try:
            if int(length) > MAX_IMAGE_BYTES:
                raise HTTPException(status_code=413, detail="Image exceeds 10 MB.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length.") from exc

    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds 10 MB.")
    data = bytes(body)
    try:
        image_format = validate_image_bytes(data, request.headers.get("content-type"))
        decode_image(data, image_format)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WebP are supported.") from exc

    try:
        with tempfile.TemporaryDirectory(prefix="pixel3mesh-") as folder:
            path = Path(folder) / {"JPEG": "input.jpg", "PNG": "input.png", "WEBP": "input.webp"}[image_format]
            path.write_bytes(data)
            processed, preprocessing_ms = await run_in_threadpool(worker.preprocess_image, path)
        prediction = await run_in_threadpool(run_gpu, processed, preprocessing_ms)
        payload = {"ok": True, "prediction": prediction}
        encoded = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > MAX_RESPONSE_BYTES:
            raise HTTPException(status_code=502, detail="Generated mesh exceeds response-size limit.")
        return Response(content=encoded, media_type="application/json")
    except HTTPException:
        raise
    except Exception as exc:
        logging.getLogger("pixel3mesh.inference").error(
            "ZeroGPU inference request failed (%s)", type(exc).__name__
        )
        raise HTTPException(status_code=502, detail="Inference did not produce a valid mesh.") from exc


app = gr.mount_gradio_app(api, demo, path="/")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=7860)

"""ZeroGPU adapter based on the existing verified inference worker."""
from __future__ import annotations
import hashlib
import io
import os
import sys
import time
from pathlib import Path

ROOT = Path(os.environ["TRIPOSR_ROOT"]).resolve()
CHECKPOINT = ROOT / "model" / "model.ckpt"
EXPECTED_SHA256 = os.environ["TRIPOSR_CHECKPOINT_SHA256"]
DEVICE = os.environ.get("TRIPOSR_DEVICE", "cuda")
RESOLUTION = int(os.environ.get("TRIPOSR_RESOLUTION", "256"))
MODEL = None
REMBG_SESSION = None
MODEL_INIT_MS = 0.0


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_model_once() -> float:
    """Verify checkpoint and strictly load unchanged weights at startup."""
    global MODEL, REMBG_SESSION, MODEL_INIT_MS
    if MODEL is not None:
        return MODEL_INIT_MS
    if not CHECKPOINT.is_file() or sha256_file(CHECKPOINT) != EXPECTED_SHA256:
        raise RuntimeError("checkpoint missing or SHA-256 mismatch")
    if DEVICE != "cuda":
        raise RuntimeError("ZeroGPU requires cuda")
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("ZeroGPU CUDA emulation is unavailable")
    sys.path.insert(0, str(ROOT / "compat"))
    sys.path.insert(0, str(ROOT / "upstream"))
    os.environ["U2NET_HOME"] = str(ROOT / "inference")
    started = time.perf_counter()
    from tsr.system import TSR
    import rembg
    model = TSR.from_pretrained(str(ROOT / "model"), config_name="config.yaml", weight_name="model.ckpt")
    model.eval().to("cuda")
    model.renderer.set_chunk_size(8192)
    session = rembg.new_session("u2netp", providers=["CPUExecutionProvider"])
    MODEL, REMBG_SESSION = model, session
    MODEL_INIT_MS = round((time.perf_counter() - started) * 1000, 1)
    return MODEL_INIT_MS


def preprocess_image(image_path: Path) -> tuple[bytes, float]:
    """Use the verified U2NETP/resize/gray-composite pipeline on CPU."""
    load_model_once()
    import numpy as np
    from PIL import Image
    from tsr.utils import remove_background, resize_foreground
    started = time.perf_counter()
    with Image.open(image_path) as source:
        original = source.convert("RGB")
    foreground = remove_background(original, REMBG_SESSION)
    foreground = resize_foreground(foreground, 0.85)
    rgba = np.asarray(foreground, dtype=np.float32) / 255.0
    rgb = rgba[:, :, :3] * rgba[:, :, 3:4] + (1.0 - rgba[:, :, 3:4]) * 0.5
    processed = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    output = io.BytesIO()
    processed.save(output, format="PNG")
    return output.getvalue(), round((time.perf_counter() - started) * 1000, 1)


def infer_preprocessed(image_png: bytes, preprocessing_ms: float) -> dict:
    """Run unchanged scene prediction, mesh extraction, and vertex-color query."""
    init_ms = load_model_once()
    import numpy as np
    import torch
    from PIL import Image
    started = time.perf_counter()
    with Image.open(io.BytesIO(image_png)) as source:
        processed = source.convert("RGB")
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    with torch.inference_mode():
        scene = MODEL([processed], device="cuda")
        torch.cuda.synchronize()
        meshes = MODEL.extract_mesh(scene, True, resolution=RESOLUTION)
        torch.cuda.synchronize()
    inference_ms = round((time.perf_counter() - started) * 1000, 1)
    mesh = meshes[0]
    vertices = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    colors = np.asarray(mesh.visual.vertex_colors, dtype=np.uint8)
    if vertices.ndim != 2 or vertices.shape[1] != 3 or not len(vertices):
        raise ValueError("model returned empty or malformed vertices")
    if faces.ndim != 2 or faces.shape[1] != 3 or not len(faces):
        raise ValueError("model returned empty or malformed faces")
    if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= len(vertices):
        raise ValueError("model returned invalid geometry")
    if colors.shape[0] != vertices.shape[0] or colors.shape[1] < 3:
        raise ValueError("model returned incompatible vertex colors")
    return {
        "schema_version": 3, "status": "complete", "model": "TripoSR",
        "engine": "stabilityai/TripoSR", "model_version": EXPECTED_SHA256,
        "output_type": "colored_triangle_mesh", "vertices_count": int(vertices.shape[0]),
        "faces_count": int(faces.shape[0]),
        "latency_ms": round(preprocessing_ms + inference_ms, 1),
        "preprocessing_ms": preprocessing_ms, "inference_and_extraction_ms": inference_ms,
        "model_init_ms": init_ms,
        "gpu_name": torch.cuda.get_device_name(torch.cuda.current_device()),
        "gpu_total_memory_mb": round(
            torch.cuda.get_device_properties(torch.cuda.current_device()).total_memory / (1024 * 1024), 1
        ),
        "gpu_peak_allocated_mb": round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1),
        "gpu_peak_reserved_mb": round(torch.cuda.max_memory_reserved() / (1024 * 1024), 1),
        "resolution": RESOLUTION, "vertices": vertices.tolist(), "faces": faces.tolist(),
        "vertex_colors": colors[:, :4].tolist(),
    }

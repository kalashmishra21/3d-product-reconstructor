---
title: Pixel3Mesh Inference
emoji: "🧊"
colorFrom: indigo
colorTo: pink
sdk: gradio
sdk_version: 4.7.1
python_version: 3.10.13
app_file: app.py
license: mit
short_description: Authenticated single-image 3D reconstruction
startup_duration_timeout: 1h
---

# Pixel3Mesh Inference

Isolated Gradio ZeroGPU service using the verified pretrained TripoSR model. Architecture, weights, preprocessing, U2NETP background removal, renderer chunk size (8192), mesh resolution (256), vertex-color query, and CPU marching-cubes adapter remain unchanged. Only runtime dependencies change to the supported Python 3.10.13 / PyTorch 2.8.0 / torchvision 0.23.0 environment.

This Space requests zero-a10g. CPU image validation and U2NETP preprocessing run outside the GPU allocation. Model weights load once at startup. Inference is serialized. Gradio 4.7.1 is pinned because later Gradio releases require newer `huggingface-hub` versions that conflict with the verified Transformers 4.35.0 / Tokenizers 0.14 dependency range.

## Render API contract

- GET /ready with Authorization: Bearer token returns ok, ready, model, checkpoint SHA, device, and initialization timing; it does not use GPU.
- POST /infer with the same bearer header accepts raw JPEG/PNG/WebP bytes as application/octet-stream and returns {"ok":true,"prediction":{...}} with the existing schema v3 geometry/color payload.
- Requests are limited to 10 MiB / 25 megapixels. Invalid auth is rejected before inference.
- For authenticated ZeroGPU quota attribution from an API client, send the Hugging Face access token as `Authorization: Bearer ...` and this service's token as `X-Pixel3Mesh-Token`. The legacy Render contract that uses only the service token in `Authorization` remains accepted, but uses IP-based quota fallback; production Render is not connected by this deployment.

The Gradio page documents the service; `/ready` and `/infer` are the protected API. Do not connect Render until standalone GPU inference passes and you separately approve the connection.

## Secret and deployment

In Space Settings → Variables and secrets, create a Secret named TRIPOSR_REMOTE_TOKEN (32+ high-entropy characters). The app fails closed if missing. Do not commit or print it. Do not change Render in this task.

Upload this directory with the authenticated HF CLI:

    hf upload kalashmishra21/Pixel3Mesh-Inference . . --repo-type space

At startup, pinned upstream code, config/checkpoint, and U2NETP are downloaded and SHA-verified. The checkpoint is 1,677,246,742 bytes; SHA-256 `429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee`. No weights or credentials are in Git.

Free Space disk is ephemeral: a fresh container downloads the artifacts again. No paid storage/hardware is configured. Current eligible personal Free ZeroGPU quota is published as 5 minutes per 24-hour period. Keep tests minimal and see current official ZeroGPU docs.

## Pause and restart

    hf spaces pause kalashmishra21/Pixel3Mesh-Inference
    hf spaces restart kalashmishra21/Pixel3Mesh-Inference

Pause stops the Space. Restart fetches and verifies the pinned artifacts again. See model_manifest.json and NOTICE.md for exact provenance.

# Colab inference guide

The current application uses the official pretrained [TripoSR](https://github.com/VAST-AI-Research/TripoSR) engine and [Stability AI weights](https://huggingface.co/stabilityai/TripoSR). These weights were not trained by Pixel3Mesh. The future CNN mesh model in [the training notebook](../notebooks/Pixel3Mesh_Training.ipynb) is a separate, untrained teaching template.

## What is saved

The verified bundle is `MyDrive/Pixel3Mesh_TripoSR_FINAL/`. Its `model/model.ckpt` is a PyTorch state dictionary (1,677,246,742 bytes; 1,677.25 MB or 1,599.55 MiB), SHA-256 `429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee`. `model/config.yaml`, `upstream/`, `compat/`, `inference/run_inference.py`, `inference/u2netp.onnx`, and `requirements-lock.txt` are also required. Do not commit the weights.

The configuration uses a DINO ViT image tokenizer, triplane tokenizer, 16-layer transformer, triplane upsampler, NeRF-style decoder and density-to-mesh extraction. The saved compatibility adapter uses CPU marching cubes; neural inference and vertex-color prediction run on the T4. U2NETP removes the photograph background. At 256 extraction resolution, the earlier ten-photo run recorded up to about 2,506.5 MiB allocated and 3,242 MiB reserved GPU memory; the live 128-resolution Speaker run reported 3,146 ms for model processing. The temporary free tunnel made its total browser response much slower.

## Run one photograph in Colab

1. Open the existing shared Colab notebook and choose a T4 runtime. Run `nvidia-smi` to confirm it is attached.
2. Mount Drive with `from google.colab import drive; drive.mount('/content/drive')`. Authorize with the account that can see the bundle.
3. In a Colab shell cell, restore the saved environment:
   ```bash
   uv python install 3.10
   uv venv --python 3.10 /content/triposr-venv
   uv pip install --python /content/triposr-venv/bin/python --index-url https://download.pytorch.org/whl/cu121 'torch==2.1.2+cu121' 'torchvision==0.16.2+cu121'
   uv pip install --python /content/triposr-venv/bin/python --no-deps -r /content/drive/MyDrive/Pixel3Mesh_TripoSR_FINAL/requirements-lock.txt
   uv pip check --python /content/triposr-venv/bin/python
   ```
4. Run:
   ```bash
   /content/triposr-venv/bin/python /content/drive/MyDrive/Pixel3Mesh_TripoSR_FINAL/inference/run_inference.py /content/product.jpg --output /content/pixel3mesh-result --device cuda --resolution 256
   ```
   Replace `/content/product.jpg` with your own licensed photograph. The script verifies the checkpoint hash, prepares the foreground, runs inference, and writes `prediction.obj`, `prediction.glb`, `input_preprocessed.png`, and `metrics.json`. It does not use source geometry or ground truth.

## Reconnect the local website later

The website API uses a separate authenticated HTTP worker. Its bearer token is generated locally, passed only through process environments, and checked by hash in Colab. The temporary tunnel URL changes whenever the Colab runtime or tunnel restarts. Start the worker from the verified bundle, establish a private HTTPS tunnel to its loopback port, update the ignored local launcher with the new URL, restart the API, and run the authenticated readiness check before uploading. Keep the worker token out of notebooks, chat, frontend variables, and Git. Free development tunnels can throttle large meshes. For stable hosting use the prepared Modal deployment after account billing approval; Colab is not permanent hosting.

If readiness fails, verify the T4 runtime, Drive mount, worker process, tunnel URL, API process, and matching authorization hash in that order. A green API health check alone does not prove the GPU worker is reachable.

# Pixel3Mesh: viva explanation

**Pixel3Mesh** is an application for exploring an approximate 3D shape from one product photograph. A shopper can upload a photo, inspect a generated mesh from several angles, and export OBJ or GLB. This is useful because a flat product photo hides the sides and back.

## How an image becomes a mesh

The website checks the image and the signed-in session. The inference service isolates the foreground, extracts visual features, predicts a 3D density and color field, then turns that field into a triangle mesh. The browser centers the result and lets the user rotate and zoom it. This is an estimate: hidden surfaces can be wrong, and a busy background can confuse the result.

A **vertex** is one 3D point, such as a corner of a chair seat. A **face** connects three vertices into a triangle. Many connected faces make a **mesh**. OBJ and GLB are file formats that store a mesh; GLB can also carry colors or other scene data.

## Training versus inference

**Training** changes model weights using many images and matching ground-truth 3D shapes. A validation set of different object identities checks whether the model generalizes. **Inference** holds weights fixed and predicts a mesh for a new image. Uploading a photo to the current website is inference, not training.

The current live engine is official pretrained TripoSR, integrated into Pixel3Mesh with authentication, private history, a viewer, and exports. Its weights came from Stability AI; they were **not** trained by this project. Historical Pixel2Mesh research code and the custom six-category baseline remain preserved separately. The future [Pixel3Mesh CNN training notebook](../notebooks/Pixel3Mesh_Training.ipynb) explains a small mesh-deformation model but does not contain trained weights or results.

Google Colab T4 provides a CUDA GPU and enough memory for the current model during development. The verified checkpoint is about 1.68 GB; a previous 256-resolution real-photo run peaked at about 2.5 GiB allocated GPU memory. Local development currently uses a temporary authenticated tunnel from the API to Colab. That tunnel can be slow and expires; permanent cloud inference has not been claimed.

## What works and what remains

The local signed-in browser completed a real Speaker upload, displayed the generated mesh, and produced OBJ and GLB exports. The saved ten-category real-photo review shows that shape quality varies: lamps, chairs, handbags, and speakers were recognizable; shoes and watches were weak in the reviewed views. The ten category names are product focus areas, not a promise that each has been trained or will reconstruct well.

Future work includes a larger licensed dataset of distinct objects, correct image/3D coordinate alignment, training and validating the planned CNN model, stronger hidden-surface predictions, improved textures, and stable GPU hosting. Never use a saved gallery mesh as the answer to a new upload.

For exact Colab commands and model provenance, see the [inference guide](colab-inference-guide.md).

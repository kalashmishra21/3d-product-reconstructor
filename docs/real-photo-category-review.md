# Real product photograph review

Ten licensed Wikimedia Commons product photographs were processed with the official pretrained checkpoint on a Tesla T4 in the earlier saved run at `/content/drive/MyDrive/Pixel3Mesh_ProductPhotoReview_20261201/fresh_inference_20261201_verified`. A local copy is under `Downloads/Pixel3Mesh_ProductPhoto_Review_20261201/Inference_Results/`; it is excluded from this repository. Each record in that copy contains the source page, author, license, image, rendered views, OBJ, GLB, and metrics. This is a sample review, not category-specific training or a general accuracy benchmark.

I rechecked the saved outputs on 1 December 2026: all ten OBJ vertex/face counts matched the metrics, all ten GLB files had a valid glTF 2 header and matching byte length, and the input photograph and comparison image were present. The times below are **GPU inference plus mesh extraction**, not total browser response times. The latter were not recorded for the saved batch. A separate authenticated browser Speaker upload in this session took 174.4 seconds end to end because the temporary free tunnel throttled transfer; its 128-resolution output had 13,188 vertices and 26,372 faces, appeared in Three.js, and produced OBJ/GLB exports.

| Photo category | Saved inference | GPU model + extraction | Vertices | Faces | OBJ/GLB integrity | Browser preview in this session | Visual review |
|---|---|---:|---:|---:|---|---|---|
| Shoes | Pass | 4.920 s | 50,066 | 100,092 | Pass | Not rerun | Weak: paired shoes merge into a lumpy form; laces and separation are poor. |
| Smartphones | Pass | 4.275 s | 37,568 | 75,132 | Pass | Not rerun | Approximate flat folio shape; phone/case details are lost. |
| Headphones | Pass | 4.005 s | 31,072 | 62,140 | Pass | Not rerun | Recognizable earcups and band, but proportions and cable are distorted. |
| Speakers | Pass | 4.101 s | 44,952 | 89,900 | Pass | Pass, separate live 128-resolution request | Rounded speaker body recognizable; fine grille detail is weak. |
| Lamps | Pass | 4.453 s | 22,750 | 45,484 | Pass | Not rerun | Lamp head, stem and base recognizable; cable/details incomplete. |
| Handbags | Pass | 3.750 s | 40,048 | 80,096 | Pass | Not rerun | Bag and handles recognizable; surface detail is coarse. |
| Backpacks | Pass | 3.828 s | 73,258 | 146,520 | Pass | Not rerun | Bag body present, but opening/straps and silhouette are distorted. |
| Watches | Pass | 3.691 s | 28,640 | 57,268 | Pass | Not rerun | Poor: grass/background dominates and watch structure is not recognizable. |
| Mugs | Pass | 3.662 s | 28,931 | 57,862 | Pass | Not rerun | Cup and handle partly recognizable; rim/handle geometry is distorted. |
| Chairs | Pass | 4.018 s | 35,119 | 70,250 | Pass | Not rerun | Back, seat and legs recognizable; thin parts remain fragile. |

At 256 resolution the recorded peak GPU allocation was 2,506.5 MiB and peak reservation 3,242.0 MiB. This table does not establish accuracy on unseen product types or guarantee useful results for every photo. The authenticated browser preview and downloads were directly verified for Speaker only.

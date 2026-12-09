# Third-Party License Checkpoints

This is an engineering inventory, not legal advice. Recheck exact installed artifacts and transitive dependencies before distribution or production deployment.

| Component | Prototype version | Declared license / source | Deployment action |
|---|---:|---|---|
| Ultralytics and YOLO11n | 8.3.40 / official pretrained weight | AGPL-3.0 by default; Ultralytics offers Enterprise terms: <https://www.ultralytics.com/license> | **Blocking legal review for a proprietary Sun Group system.** Either comply with AGPL-3.0 obligations or obtain appropriate commercial terms. |
| PyTorch | 2.5.1 | BSD-style license: <https://github.com/pytorch/pytorch/blob/main/LICENSE> | Retain notices and review bundled third-party notices. |
| torchvision | 0.20.1 | BSD-3-Clause repository license | Retain notices and review model/data licenses separately. |
| OpenCV | 4.10.0 | Apache-2.0 for OpenCV 4.5+: <https://opencv.org/license/> | Retain notices and review codec/patent implications on the deployment platform. |
| NumPy | 2.0.2 | BSD-3-Clause | Retain notices. |
| PyYAML | 6.0.4 | MIT | Retain notice. |
| lapx | 0.13.1 | Check installed distribution metadata and repository license | Record exact notice in the production bill of materials. |

The YouTube sample is a separate copyrighted work; software/model licenses do not grant permission to download or process it.

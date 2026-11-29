# Dedicated plate detection for authorized still images

This modal tool is launched from NUMBER PLATE INSPECTION in the normal
operations console. Select Authorized still image after disconnecting video
and stopping YOLO and Florence. Open one consented image or a synthetic
fixture and click Locate candidates. It uses the dedicated local YOLOv8
weights, not the upstream video/OCR/tracking scripts. No automatic OCR,
tracking, history or CSV export is added. It does not accept the live feed.

Upstream reference:
https://github.com/Muhammad-Zeerak-Khan/Automatic-License-Plate-Recognition-using-YOLOv8
Revision: c4928a4f8c4ed92a225ee5da963e27f7947ce212
The repository is MIT-licensed; the supplied weights are third-party
artifacts and have not been independently audited or tested. The upstream
scripts are not copied. Only load model weights from a source you trust.

From the project root on Windows CMD, if you trust these weights:
    curl.exe -fL "https://raw.githubusercontent.com/Muhammad-Zeerak-Khan/Automatic-License-Plate-Recognition-using-YOLOv8/c4928a4f8c4ed92a225ee5da963e27f7947ce212/license_plate_detector.pt" -o license_plate_detector.pt

Do not install the upstream requirements or downgrade Ultralytics.
The project already ignores .pt files. Run:
    .venv\Scripts\python.exe -m unittest test_dedicated_plate_inspector test_plate_inspection -v
    call "Run Integrated Flight Monitor.bat"

GUI, model compatibility and actual GPU inference remain unverified.

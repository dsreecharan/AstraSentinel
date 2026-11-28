# AstraSentinel Phase II — perception experiment

This branch preserves the RTMP server, FFmpeg decoder, shared latest-frame buffer and GPU settings. Existing YOLO11 profiles continue to work without downloads.

## Live profiles

- People + vehicles / People only / All COCO objects: existing modes.
- Traffic + infrastructure: adds traffic lights, stop signs, hydrants, parking meters and benches.
- Infrastructure only, Public safety objects (adds common bags and animals), Animals: predefined COCO subsets.
- Experimental traffic + hazards: uses YOLO-World v2 small instead of YOLO11 (not both simultaneously). Includes prompts for auto rickshaw, van, ambulance, fire engine, traffic cone, road barricade, road debris, fallen tree, fire, smoke and flooded road. These are unvalidated observations, not incident determinations.

Selecting the experimental profile selects the World model, 640 inference size, FP32 and a 5 FPS default. The worker caps experimental inference at 10 FPS. Stop AI before switching. Switching back restores YOLO11s; adjust the other settings manually. First use may download the World and CLIP weights and require optional CLIP dependencies. Do not upgrade the existing CUDA torch installation just to try this model.

Preflight on Windows from D:\FlightMonitor:
```cmd
.venv\Scripts\python.exe -c "import numpy as np; from ultralytics import YOLOWorld; m=YOLOWorld('yolov8s-worldv2.pt'); m.set_classes(['car','traffic cone','smoke']); m.predict(np.zeros((720,1280,3),dtype=np.uint8),device=0,imgsz=640,verbose=False); print(m.predictor.device)"
```
If this fails, keep using YOLO11 and collect the error. See https://docs.ultralytics.com/models/yolo-world/.

## Controlled plate demonstration (separate from live video)

No live plate OCR, registration tracking, vehicle-owner identification or plate database. Use only synthetic fixtures or individually authorized local test images. Localization is an experimental open-vocabulary prompt, NOT a validated plate-specific model. No output files are saved by the script; the terminal can display candidates. Text is never treated as verified.

Synthetic fixture test (no model download):
```cmd
.venv\Scripts\python.exe plate_demo.py --synthetic
```

Optional OCR requires Tesseract installed and on PATH with English data. See https://tesseract-ocr.github.io/tessdoc/Downloads.html. Verify with tesseract --version. No additional Python OCR package required.
```cmd
.venv\Scripts\python.exe plate_demo.py --synthetic --ocr
```

One authorized still, localization only (downloads World/CLIP on first use if absent):
```cmd
.venv\Scripts\python.exe plate_demo.py --image "D:\test\consented_vehicle.jpg" --authorized
```
Add --ocr only for a controlled test with permission. The program rejects small crops and low OCR word scores, but these heuristics do not guarantee legibility or accuracy. Original 720p live imagery may not resolve plates. No upscaling or inferred characters. Use original high-resolution controlled stills.

## Tests
```cmd
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console test_perception_profiles -v
```
New tests cover profile mapping, model switch, FPS cap, crop geometry and OCR parsing. They do not validate World or OCR accuracy, live drone performance, or Windows GPU compatibility. Run them before merging. No geospatial coordinates or identities are inferred.

## Combined perception

Select **Combined traffic + hazards**. The primary COCO public-safety profile runs at the selected FPS cap (default 15), while World runs at up to 5 FPS, serially on the same worker and the exact same source frame. World runs in FP32 at no more than 960 inference size. The primary model remains selectable. No secondary boxes are reused on later frames; expect the experimental labels to appear only on World-processed frames. The console displays source labels, current-frame per-model prediction timings and whether World ran. Same-label overlapping cross-model boxes are suppressed in favor of the COCO result; distinct labels may overlap and counts are candidate boxes, not unique physical entities. A World initialization or inference failure leaves COCO running, with an explicit warning; restart AI to retry. Single-model profiles remain available. No extra model weights or pip installs are needed if World preflight already passed.

Additional tests:
```cmd
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console test_perception_profiles test_perception_fusion -v
```

The scheduler polling delay is reduced, but FFmpeg timestamp behavior is intentionally unchanged pending separate reproduction of duplicate DTS warnings. Combined inference and sustained live performance still require Windows hardware validation.

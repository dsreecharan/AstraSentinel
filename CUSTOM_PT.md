# Local custom PyTorch model

Place a trusted Ultralytics detection checkpoint named trained.pt in the
project root. Select it in the model dropdown. The initial settings are
People + vehicles, 640, 10 FPS cap, FP32; the existing compute choice is kept.
Only explicit general road-object class names are accepted; a subset of
classes is supported. Unknown categories or tasks fail at startup.

The custom model is labeled Custom PT, never COCO. It is intended for
visual object detection; coverage-based session totals do not treat it as
a validated COCO model. Existing official model choices remain unchanged.

Do not load unknown or untrusted PyTorch checkpoints: model deserialization
may execute code. The UI prompts for source trust before loading.
No automatic downloads or new package requirements were introduced.

Run:
    .venv\Scripts\python.exe -m unittest test_custom_pt test_integrated_detection -v

The user's local trained.pt was not available for testing, so actual
checkpoint compatibility and performance remain unverified.

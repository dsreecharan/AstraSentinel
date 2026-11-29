# Open Images V7 local weight

Place the trusted official yolov8x-oiv7.pt checkpoint in the project root.
Select it from MODEL. Defaults: 640 input, 10 FPS cap, FP32; current compute
selection is retained. The existing People + vehicles profile is selected
automatically and other class profiles are disabled for this weight.

Open Images V7 has a different taxonomy from COCO. The loader resolves
the general road-object class indices by checkpoint name, normalizes case,
filters inference to those indices, and refuses unexpected output classes.
No face, body-part, plate or identification classes are enabled. Source
is Open Images V7, not COCO; coverage-based session totals do not assume
COCO equivalence. The rest of the models, including trained.pt, are unchanged.

Use only trusted checkpoint files; PyTorch deserialization may execute code.
No automatic download for this local checkpoint, no new dependencies.
Reference: https://docs.ultralytics.com/datasets/detect/open-images-v7/

Test:
    .venv\Scripts\python.exe -m unittest test_open_images_pt test_custom_pt test_integrated_detection -v

Actual local weight and GPU/GUI runtime have not been tested.

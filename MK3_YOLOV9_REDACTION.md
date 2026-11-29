# YOLOv9-S redaction preview

The file yolo-v9-trained.onnx was identified by the user as the upstream
open-image-models YOLOv9-S 608 license plate end-to-end export, not a car model.
The model dropdown now launches a dedicated CPU ONNX Runtime preview.
Reference: https://github.com/ankandrew/open-image-models

This is best-effort plate redaction, not ANPR or guaranteed anonymization.
It exports no plate locations, OCR, tracking, or registration records.
Only an opaque-masked image is returned, with no raw frame bytes in its result.
The selected mode shows no raw fallback on model failure or stale results,
and disables snapshots, Florence and target testing. Other raw feed modes
remain unchanged. Existing raw video is not automatically anonymized.
No new dependencies beyond existing OpenCV, NumPy, Pillow and ONNX Runtime.
The original filename and exact expected byte length are retained; length
and tensor shape checks are not a cryptographic identity verification.
No source from the upstream library was copied; the implementation follows
its documented RGB letterbox and end-to-end tensor convention.

Run:
    .venv\Scripts\python.exe -m unittest test_plate_redaction_onnx test_custom_vehicle_onnx -v
    call "Run Integrated Flight Monitor.bat"
Select yolo-v9-trained.onnx and Start AI detection. CPU FP32, input 608.
The actual ONNX file and workstation GUI were not available for testing.

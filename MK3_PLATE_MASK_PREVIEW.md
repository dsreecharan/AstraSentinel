# Experimental Florence-2 plate-mask preview

This branch changes the secondary worker to generate opaque candidate masks in
the existing Combined sample view. YOLO, raw and AI overlay views, session
watermarks and CSV reporting are unchanged. The live worker still receives only
64 x 36 RGB samples and emits fixed-label candidate rectangles, not OCR or
registration identifiers. The existing sampling interval and frame freshness
rules remain unchanged. No new dependencies.

This is not a reliable anonymization tool: raw and AI overlay views are
unmasked, and the combined view can miss plates, mask unrelated objects or fall
back to an unmasked frame. Do not rely on it to sanitize footage or snapshots.
No change to recording is made.

The workstation benchmark on 11 generated full-size fixtures reported 7 TP,
5 FP, 0 FN, median matched IoU 0.972, median latency 141.1 ms and 628.48 MiB
peak allocated VRAM. All five negative scenes returned candidates. These
numbers do not establish accuracy on coarse live frames. The preview is
experimental; validate using fictional or controlled consented scenes.

Run on Windows, from the project root:

```cmd
.venv\Scripts\python.exe -m unittest test_florence_overlay -v
.venv\Scripts\python.exe -m unittest discover -v
call "Run Integrated Flight Monitor.bat"
```

Enable YOLO and Florence-2, then select Combined sample. Verify sample
freshness, UI responsiveness, unchanged CSV behavior, and stop/disconnect.
GPU and full application validation remain pending.

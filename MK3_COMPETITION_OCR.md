# Competition controlled OCR demonstration

This update adds a Compare fictional OCR action to the existing Plate
Inspector. Close the live console to avoid GPU contention; launch
"Run Plate Inspector.bat", select Synthetic fixture, then Compare
fictional OCR. The action regenerates the fixed fictional DEMO 1234
crop in the existing isolated VLM environment and displays Tesseract
and Florence outputs, inference times, reference matches and agreement
or abstention. The existing device choice applies to Florence.
No external image pixels are passed to this new worker. No recordings,
history, model downloads, or live inference integration are added.
The known crop is deliberately not an automatic localization result.

The existing plate_model_lab.py already supports controlled synthetic
evaluation of a trusted local checkpoint. No new checkpoint was
selected, licensed, installed or validated in this commit. Physical
plate localization and a complete ANPR system remain unresolved.
Do not present this demo as automatic plate detection.

Expected regression count: 111 (106+5), pending Windows testing.
The new tests cover formatting and the fixed worker command, not
actual model execution. The existing live console is unchanged.

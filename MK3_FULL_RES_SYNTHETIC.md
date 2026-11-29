# Full-resolution Florence-2 synthetic demonstration

Launch `Run Synthetic Demo.bat` from the project root. This is the existing
AstraSentinel synthetic console, not the standalone Plate Inspector. Connect
the generated feed, start YOLO, start Florence-2, and select Combined sample.
The Florence status displays Input: 1280 x 720 in this mode.

The synthetic scene has a moving illustrated car and a fictional DEMO 1234
plate. Both the feed and the Florence subprocess generate the same scene
from its sequence number. The demo worker receives only that number (8 bytes),
not camera pixels, image files, or network input. Geometry is mapped from the
full-size demo image to the associated sampled frame.

Normal `Run Integrated Flight Monitor.bat` still uses its fixed 64 x 36
worker and existing experimental candidate masks. No OCR or identifier
extraction is added. Neither mode guarantees redaction. YOLO may not detect
the illustrated car; synthetic localization and simultaneous GPU performance
are not established by the unit tests. Model processor resizing may differ from
the source resolution. The existing sample cadence and expiry are unchanged.

Run:
```cmd
.venv\Scripts\python.exe -m unittest test_synthetic_florence test_florence_overlay -v
.venv\Scripts\python.exe -m unittest discover -v
call "Run Synthetic Demo.bat"
```

Windows, actual CUDA inference and full regression validation remain pending.

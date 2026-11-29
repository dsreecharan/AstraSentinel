# Manual still-image inspection

Close the live console and launch "Run Plate Inspector.bat". Open one
individually consented local still image (or the synthetic fixture).
Drag one rectangle over the intended region. The display maps selection
coordinates back to original pixels; the existing quality screen still
applies. Read selected crop runs Tesseract, Compare OCR runs both
engines for a manually selected region or the built-in fixture. The
batch launcher adds the standard installed Tesseract directory if
present. No global PATH or installation changes.

The existing isolated VLM process receives only the manually chosen
crop in memory, with bounded single PNG input. No live feed, batch
processing, tracking, automatic saving or history. Results are
unverified; engine agreement is not confirmation. The synthetic fixture
comparison retains its known reference. The selected crop comparison
does not have ground truth. Florence starts per comparison, so cold
inference overhead remains. No new model or package is required.

The existing automatic locator remains experimental and unchanged.
Manual selection bypasses it; it does not solve automatic plate
localization. No changes to the main Flight Monitor or recordings.
Expected 118 tests (111+7); the new tests cover coordinate mapping and
output validation, not actual Tk or OCR integration. Windows testing
is pending.

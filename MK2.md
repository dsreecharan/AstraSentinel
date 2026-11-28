# MK-II — Controlled plate inspection

An independent desktop inspection tool for synthetic fixtures or individually consented local stills. MK-I's live perception engine, video reader and server are unchanged. No live registration recognition, batch scanning, watchlists, owner identification, automatic export or persistent recognition history.

## Start

Close the MK-I console before testing GPU localization to avoid unnecessary GPU contention.

```cmd
"Run Plate Inspector.bat"
```

1. Select Synthetic fixture. The known crop is marked on a synthetic scene; this tests quality checks, not model localization.
2. Select Read selected crop (OCR) if Tesseract is available.
3. For an individually consented still, select Open consented image and confirm permission.
4. Select Locate candidates to evaluate the existing YOLO-World license plate prompt. Choose one candidate from the dropdown and inspect the original crop.
5. Clear the result when finished.

The locator is an experimental baseline, not a specialized plate-trained detector. It reuses the already downloaded YOLO-World weights and CLIP dependencies. Select CPU explicitly if required. The OCR stage is on demand and uses the existing Tesseract integration. No new Python dependencies.

## OCR

Install Tesseract for Windows with English trained data using the [installation documentation](https://tesseract-ocr.github.io/tessdoc/Downloads.html), add its executable directory to PATH and reopen CMD.

```cmd
where tesseract
tesseract --version
tesseract --list-langs
```

English language data is listed as eng. Use the synthetic fixture before any consented test image. Localization model confidence and OCR word confidence are separate and are not calibrated probabilities.

## Quality checks

Original crop must be at least 100 x 24 pixels. The tool checks original-pixel contrast, mean brightness and Laplacian variance (edge-detail heuristic). These conservative initial thresholds are not validated accuracy measures. It does not infer missing characters, enhance resolution or perform perspective rectification. The inspection preview is not used for OCR. Dark nighttime or distant plates may be unreadable.

## Tests

```cmd
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console test_perception_profiles test_perception_fusion test_plate_inspection -v
```

Seven new tests exercise fixture geometry, quality screening, candidate normalization and image loading. Run on Windows before merging. Real localization accuracy, OCR output and GUI responsiveness require hardware validation. The separate tool is not a production recognition system.

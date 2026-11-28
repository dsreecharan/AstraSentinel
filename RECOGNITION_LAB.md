# Comparative synthetic recognition benchmark

This benchmark only uses the existing generated fictional DEMO 1234 fixtures. No file inputs, public-road video, camera, tracking, or live integration. It evaluates recognition on identical known crops, not localization. The negative scene is excluded because it has no reference text; the shared existing quality screen rejects tiny or otherwise ineligible crops for both engines. No guessed characters or automated verification. No dependency changes.

Run in CMD from the repository, with the live console closed:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
set "PATH=C:\Program Files\Tesseract-OCR;%PATH%"
.venv-vlm\Scripts\python.exe recognition_lab.py
```

The Florence model is loaded from the previously verified cache, with native Transformers and safetensors. No downloads are attempted. Use --cpu for explicit CPU evaluation. The Tesseract process uses the existing grayscale preprocessing and minimum word score threshold; Florence uses its standard image processor. Both receive the same original crop before their own preprocessing. Initialization and one warm-up per engine are excluded from individual timings; Tesseract timings include subprocess startup and Florence timings include synchronization. No equivalent Florence word confidence is assumed.

Exact match ignores case and repeated whitespace. CER is total character edit distance divided by total normalized reference characters, including spaces; missing readings are counted as deletions. A returned incorrect reading is not a success. Report the common quality-screen exclusions separately. Agreement is not evidence of correctness and can be wrong for both engines. Disagreement or missing readings are reported as abstentions in the synthetic experiment, not as an operational recognition policy. The fixed six positive fixtures share one text string and cannot establish general OCR accuracy. Localization and specialized checkpoint evaluation remain unresolved.

Six unit tests cover edit distance, normalization, metric denominators, missing readings and disagreement. These tests do not execute either AI engine.

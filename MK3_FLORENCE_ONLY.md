# Florence-only controlled inspector

The active Plate Inspector uses one Read with Florence-2 button for
the existing manually selected consented still crop or known fictional
fixture. The existing input size, original-pixel quality checks and
offline isolated model settings remain unchanged. No automatic
recognition, live feed integration, history or recording is added.
The output is explicitly unverified and requires manual review.
Independent dual-engine agreement is no longer available.

The launcher no longer adds Tesseract to PATH. Historical comparison
laboratories and parsing tests are retained for reproducibility; running
those old comparison commands would require reinstalling Tesseract.
The historical manual format_comparison helper remains for its tests.
No changes to the live Flight Monitor or recording system.
The Florence worker starts per request as before; latency and accuracy
are not improved by this dependency removal.

Expected regression count: 121 (118+3), pending workstation validation.
The three new tests validate output formatting, not actual OCR or Tk.

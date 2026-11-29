# MK-III — Inline Florence environmental overlay

Replaces the separate Scene Context window with Start Florence-2 /
Stop Florence-2 controls above the main canvas and a Combined sample
view. Start the existing YOLO detector first, then enable Florence
explicitly. The raw and normal AI overlay modes remain available.
Both workers run independently; the combined view is sampled, not a
30 FPS Florence detector. Each Florence request uses the raw pixels
from the exact latest completed YOLO result, reduced to 64x36 before
leaving the main process. The parent retains only the latest result
and at most one in-flight/latest sampled frame, no history or queue.
The existing pinned cached Florence model runs the documented
object detection task (<OD>) in the isolated .venv-vlm process.
The parser permits only broad environmental labels and valid coarse
boxes, capped at 16; no OCR, identifiers, free-form labels or captions.
Coarse resolution reduces detail but is not a guarantee of anonymity.
The purple boxes are experimental unverified candidates with no
fabricated confidence scores.

The combined sample shows the exact annotated YOLO frame used for
the Florence inference, not a newer live frame. It is held only while
fresh (up to 3 seconds from receipt, and while current feed is fresh
and reader attempt matches); otherwise the canvas falls back to normal
YOLO output or raw video. The frame age and COMBINED SAMPLE label
distinguish it from continuous preview. Inline frame counts refer to
the displayed YOLO boxes, not the extra environmental candidates.
Primary AI FPS continues to measure the primary worker. Session
sampling remains independent of the combined view and uses the
latest normal detector results. Existing aggregate MP4/CSV recording,
folder naming, automatic saving, and controls are unchanged. The
ordinary manual snapshot retains its previous behavior of saving the
displayed image. No Florence detections are automatically recorded.

One request at a time, at least two seconds between submissions,
startup timeout 90s, request timeout 15s. Stop AI, stop Florence,
disconnect or close terminate the worker. No model downloads or new
packages. The old popup code and tests are replaced by the inline
overlay module and twelve tests (eight previous tests removed).
Expected 101 tests given the previous expected 97-test suite.
Unit tests exercise allowlist, geometry, stale rejection, protocol
and rendering, not actual Florence inference or Tk. Validate using a
controlled non-identifying scene; accuracy of coarse environmental
boxes and simultaneous GPU performance are unverified. Do not treat
this as an incident or safety determination system.

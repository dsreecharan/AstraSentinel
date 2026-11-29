# Live preview responsiveness and vehicle masks

Use the normal Run Integrated Flight Monitor.bat launcher. Combined sample
retains exact frame association, but no longer holds a sample older than
one second from frame receipt. It may fall back to ordinary AI/raw display
as before. The Florence status still reports its actual input size, 64 x 36
in normal live mode. The full-resolution synthetic demo remains separate.

Vehicle masks is an optional preview mode that blacks out entire detected
vehicle boxes using the existing YOLO output. It does not locate or read
registration identifiers. It uses the latest valid annotated result and
does not intentionally fall back to raw video when AI is stale, stopped,
or configured to exclude vehicles. No new model or dependency is added.
This is not guaranteed redaction: a missed or partial detection can
leave identifying details visible. Other views remain unmasked. Snapshot
saving in this mode prompts the operator about possible misses. CSV
recording and watermark behavior are unchanged.

Test:
    .venv\Scripts\python.exe -m unittest test_vehicle_privacy -v
    .venv\Scripts\python.exe -m unittest discover -v

Windows GUI and actual GPU timing still require validation.

# Recording modes

Normal Flight Monitor: Record CSV saves the timeline automatically.
The final session summary and folder naming remain unchanged. No new
generated dashboard MP4 is produced, and no source video is saved.
Legacy replay rendering code remains for historical tests.

Run Synthetic Demo.bat opens the same console with a generated moving
illustration instead of the RTMP reader. Connect video starts the
generated scene; no aircraft, network video, or external files are
accepted. The normal AI controls remain available; actual detections
on illustrative scenes are not guaranteed. The demo's title and feed
label distinguish it from aircraft footage.

Record Application (Demo) starts CSV and window-only MP4 recording.
Pillow captures the owned foreground window; FFmpeg encodes H.264
at 1280x720, padded to preserve aspect ratio, nominal 10 FPS, no audio.
No desktop capture fallback. If focus is lost/minimized the recording
fails closed and CSV is saved; incomplete video may be discarded.
Fullscreen transitions are disabled during recording/finalization.
Keep the demo window foreground, avoid overlapping windows or dialogs,
and stop before leaving it. Capture throughput and MP4 duration may
differ from wall-clock duration if capture/encoding is slow.
The visible feed watermark is included when rendered. Existing archive
naming and summary CSV are retained. No new packages on the existing
Windows Pillow 12 environment. Do not use this demo as field evidence.

Expected 130 tests (126+4), pending local regression, actual Windows
capture and encoding acceptance. New tests exercise synthetic frame
generation, fixed output size, no network reader and CSV-only normal
recording; they do not execute native window capture.

# MK-III — Preview layout and responsiveness

Workstation screenshots of 34fb9c2 show decoder 30.6–31.2 FPS,
primary AI 10.8–16.1 FPS, Florence request 172–188 ms, displayed
sample local age 360–907 ms. These are instantaneous screenshots,
not a controlled throughput comparison. The major display defect
is that Start Florence forced Combined sample mode, which deliberately
held an analyzed frame between requests.

This change preserves the selected Raw video or AI overlay view
when starting background Florence. Combined sample remains an explicit
opt-in inspection view and can still appear stepped. It shows exact-frame
environmental predictions, never old boxes on a new frame. Florence
requests are limited to one every five seconds (previously two),
no queue, same coarse input and allowlist. GPU contention may remain;
no concurrent performance improvement is claimed without measurement.

Record and Florence controls move to the left sidebar, the full storage
path appears in a read-only entry, diagnostics logs collapse by default,
and the central canvas uses the available space with aspect-ratio fit.
F11, Feed fullscreen or double-click opens a feed-only fullscreen
canvas; Escape, F11 or double-click returns. Only the selected canvas
is updated; no second decoder or model instance. Fullscreen preserves
the selected viewing mode and may upscale, without stretching/cropping.
Recording/session handling is unchanged. Manual snapshot behavior
remains unchanged. No new packages.

Expected tests: 106 (101+5), pending Windows regression and GUI checks.
Compare normal AI overlay with Florence off/on, record status and
folder finalization, resize and fullscreen enter/exit. At small window
heights sidebar space may be tight; verify at actual display scaling.
The combined sample is not a smooth live view. Actual GPU contention,
display FPS and environmental accuracy are still unmeasured.

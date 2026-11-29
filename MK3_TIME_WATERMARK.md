# MK-III — PC time watermark

The existing feed canvas displays a bottom-right PC timestamp with
numeric timezone offset, elapsed session duration and (while recording)
elapsed recording duration. Raw, AI and combined sampled views and
feed-only fullscreen use the same watermark. The timestamp estimates
local frame receipt time from the session's initial PC wall clock and
monotonic elapsed time. It is not camera capture time or DJI telemetry.
Clock corrections during a session do not alter this anchor. Sampled
frames keep their own time rather than appearing newer than they are.
The display hides the watermark when no active frame exists or the
image is too small. Canvas overlays do not change source pixels,
model inputs, existing manual snapshot behavior, or video aspect ratio.

The existing aggregate analytics MP4 displays the saved report sample
timestamp and elapsed session/recording duration in its header. The
timeline CSV adds recording_sample_local with numeric offset, retaining
recording_sample_utc and existing duration fields. Historical reports
without the local field fall back to UTC. Report times are sampled at
recording, not at later encoding. The MP4 still contains generated
aggregate dashboards only, not camera footage. No new frame retention,
identifiers, models or dependencies.

Expected regression count: 126 (121+5). New pure tests verify time
formatting and session/recording boundaries; actual Windows canvas
layout, fullscreen, MP4 encoding and runtime performance need validation.

# MK-III — Single-window observations

The separate MK-III Observations button and window are no longer opened
by the Operations Console. The main console shows two compact read-only
rows under the performance metrics: frame-level road vehicle,
infrastructure and environmental hazard candidates, plus session duration
and aggregate human/road vehicle observations with sample counts.

N/A means unavailable/not evaluated; zero means evaluated with no returned
candidates. Partial vocabulary is shown explicitly. Frame summaries are
hidden for stale, disconnected or raw-video views. Session totals remain
available independently of presentation and retain the last ended session
until a new one begins. They count sampled repeated observations, not
unique people or vehicles. No new inference, tracking, identities, or
recorded fields are added. Detailed existing reporting remains in the
automatic CSV files. The former awareness_panel.py is retained as legacy
source, but is no longer imported or instantiated by the main console.

Record analytics / Stop recording, automatic session folder creation,
MP4 and CSV saving, and folder path status remain unchanged. No changes
to Florence, the video decoder, YOLO, or dependency environments.

Run the existing unittest discovery command. Expected 97 tests (92+5),
pending Windows validation. Verify layout at the actual screen size,
raw/AI view transitions, disconnect and new-session reset. The new unit
tests cover display formatting, not Tk or live video acceptance.

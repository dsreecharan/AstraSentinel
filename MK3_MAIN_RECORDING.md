# MK-III — Automatic recording and main console status

Record analytics / Stop recording remains in the main console. No manual
folder export, session-summary copy, freeze frame or frozen-count review
controls remain in the interface. The ordinary displayed snapshot button,
publishing URL copy and diagnostic copy remain available. The existing
aggregate reference-review data schema and lower-level tests are retained
for compatibility, but the review workflow is no longer exposed.

The recorder already saves automatically under the repository recordings
directory. Starting fresh video creates an ACTIVE session directory.
Stopping recording writes recNNN_timeline.csv and recNNN.mp4 automatically
and does not disconnect video. The final whole-session summary CSV and
timestamped folder/file names are produced on disconnect, reader restart,
or normal console close. Multiple recordings remain in that session folder.
There is no second copy or destination chooser. The main recording strip
reports the current or most recently recorded folder path, including its
updated path after finalization, and encoding/finalization errors.
The aggregate MP4 contains dashboard snapshots only, not source footage.
No changes to the existing archive, encoder, AI engines or dependencies.

The obsolete manual-copy helper and its nine tests are removed from this
branch; they remain available in the parent commit. Eight new status tests
replace them, so expected regression count is 92 (93-9+8). Validate with
the normal unittest discovery command on Windows. Actual live recording
and final folder display still require acceptance testing.

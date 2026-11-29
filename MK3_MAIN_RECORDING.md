# MK-III — Main console recording and folder export

The main console now has Record analytics / Stop recording above the
video. Export folder appears only after the latest segment finishes
encoding successfully and all required files exist. The observations
window retains counts and status but no longer duplicates the controls.

Existing session folder creation, automatic summary on disconnect,
timestamps, segment numbering and final archive naming are unchanged.
Stop recording does not disconnect video. Choose a destination parent
folder via Export folder; the program creates a timestamped subfolder
with the latest completed analytics MP4, timeline CSV and summary CSV
from the last recorded aggregate snapshot. The originals stay in their
automatic session archive. Summary counters are session-wide as of the
last recording snapshot, not distinct entities or segment-only totals.
The copy contains only these three known generated artifacts, not
arbitrary files in the session directory. No original drone footage,
audio, identifiers or new Florence output are recorded by this feature.

The export action is hidden during recording, encoding or archive
finalization. A new recording replaces the latest export selection;
older segments remain in their automatic archives. The last recorded
archive remains selectable after disconnect or a new unrecorded session.
Export refuses an existing destination or a destination inside its source
archive. Copy failure removes the newly created incomplete folder where
possible and preserves the originals. Export is a local synchronous file
copy and may briefly block the interface for slow destinations.
If finalization fails, the normal recovery folder remains on disk and
export is unavailable. No new packages.

Run the existing regression suite; expected 93 tests (84+9). The new
tests exercise gating, copying, metadata, no overwrite, final folder
paths and failure handling with temporary dummy files. Windows UI,
actual MP4 encoding and export acceptance remain to be verified.

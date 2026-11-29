"""Pure UI status for the existing automatic aggregate recording archive."""
from session_archive import ARCHIVE_ROOT


def recording_note(current, last_recorded, live, error=''):
    if error:
        return error
    archive = last_recorded or current
    if archive is None:
        return ('Ready when session folder is available' if live else 'Connect video to record') + '\nStorage: ' + str(ARCHIVE_ROOT)
    recorder = archive.recorder
    if archive.finished:
        status = archive.status
        if status.startswith('Session saved:'):
            status = 'Session saved | ' + recorder.status
    elif recorder.active or recorder.recording_index:
        status = recorder.status
    else:
        status = 'Ready to record analytics' if live else 'Waiting for video'
    # The automatic archive's path changes only after final folder rename.
    # Keep actual path visible even on an encoding or finalization error.
    return status + '\nFolder: ' + str(archive.path)

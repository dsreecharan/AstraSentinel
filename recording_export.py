"""Copy only a completed aggregate analytics segment; never copy source footage."""
from datetime import datetime
from pathlib import Path
import shutil
from session_reporting import write_csv


def completed_files(archive):
    if archive is None:
        return None
    rec=archive.recorder
    if rec.active or (rec.worker and rec.worker.is_alive()) or not rec.rows:
        return None
    if archive.worker and archive.worker.is_alive():
        return None
    if archive.finished and not archive.status.startswith('Session saved:'):
        return None
    idx=rec.recording_index
    if idx < 1 or rec.session_id!=archive.session_id:
        return None
    name=f'rec{idx:03d}'
    if rec.metadata.get('recording_report_file')!=name+'.mp4':
        return None
    if not rec.metadata.get('recording_stop_utc'):
        return None
    prefix=archive.path.name+'_' if archive.finished else ''
    files=(archive.path/(prefix+name+'.mp4'),archive.path/(prefix+name+'_timeline.csv'))
    if not all(p.is_file() and not p.is_symlink() and p.stat().st_size>0 for p in files):
        return None
    return files


def export_ready(archive):
    try:
        return completed_files(archive) is not None
    except OSError:
        return False


def export_stem(archive):
    rec=archive.recorder
    start=datetime.fromisoformat(rec.metadata['recording_start_utc']).astimezone()
    end=datetime.fromisoformat(rec.metadata['recording_stop_utc']).astimezone()
    seconds=int(max(0,rec.metadata['recording_duration_seconds']))
    h,rest=divmod(seconds,3600)
    m,s=divmod(rest,60)
    return (f'{start:%Y-%m-%d_%H-%M-%S}_to_{end:%Y-%m-%d_%H-%M-%S}'
            f'_dur-{h:02d}h{m:02d}m{s:02d}s_{archive.session_id[:8]}_rec{rec.recording_index:03d}')


def export_recording(archive,parent):
    files=completed_files(archive)
    if files is None:
        raise RuntimeError('No completed analytics recording available.')
    parent=Path(parent).resolve()
    source=archive.path.resolve()
    if parent==source or source in parent.parents:
        raise ValueError('Choose a destination outside the source session folder.')
    stem=export_stem(archive)
    target=parent/stem
    target.mkdir(exist_ok=False)
    try:
        mp4=target/(stem+'.mp4')
        timeline=target/(stem+'_timeline.csv')
        shutil.copy2(files[0],mp4)
        shutil.copy2(files[1],timeline)
        # Last captured aggregate row is the recording-stop snapshot, not
        # the later final session summary if the stream continues.
        row=dict(archive.recorder.rows[-1])
        row.update(archive.recorder.metadata)
        row.update(recording_report_file=mp4.name,recording_status='Saved',
                   archive_folder=stem,export_scope='latest recording segment; session counters as of last snapshot')
        write_csv(target/(stem+'_summary.csv'),[row])
        return target
    except Exception:
        # Only remove the directory just created by this call.
        shutil.rmtree(target,ignore_errors=True)
        raise

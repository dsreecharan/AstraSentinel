"""One local archive per session; aggregate CSV and optional generated replay only."""
from pathlib import Path
import re
import threading

from session_reporting import ReportRecorder, write_csv


ARCHIVE_ROOT=Path(__file__).resolve().parent/'recordings'
SEGMENT=re.compile(r'rec\d{3,}(_timeline\.csv|\.mp4)')


def session_stem(session):
    if session.active or session.ended_wall is None:
        raise ValueError('Session must have ended before final naming.')
    start=session.started_wall.astimezone()
    stop=session.ended_wall.astimezone()
    seconds=int(max(0,session.ended-session.started))
    hours,rest=divmod(seconds,3600)
    minutes,seconds=divmod(rest,60)
    return (f'{start:%Y-%m-%d_%H-%M-%S}_to_{stop:%Y-%m-%d_%H-%M-%S}'
            f'_dur-{hours:02d}h{minutes:02d}m{seconds:02d}s_{session.session_id[:8]}')


class SessionArchive:
    """Stable staging directory while running, renamed after all writers finish."""
    def __init__(self,session,root=ARCHIVE_ROOT,recorder_factory=ReportRecorder):
        self.root=Path(root)
        self.session_id=session.session_id
        self.path=self.root/('ACTIVE_'+session.started_wall.astimezone().strftime('%Y-%m-%d_%H-%M-%S')+'_'+self.session_id)
        self.root.mkdir(parents=True,exist_ok=True)
        self.path.mkdir(exist_ok=False)
        self.recorder=recorder_factory()
        self.status='Session folder: '+self.path.name
        self.worker=None
        self.finished=False

    def save_active(self,session,now):
        if self.finished or not session.active or session.session_id!=self.session_id:
            raise ValueError('Session already ended; use the final archive.')
        path=self.path/'summary.csv'
        write_csv(path,[self.recorder.export_row(session,now)])
        return path

    def finish(self,session,now):
        if self.finished:
            return
        if session.active or session.session_id!=self.session_id:
            raise ValueError('Expected the ended session belonging to this archive.')
        self.recorder.stop(session,now)
        row=self.recorder.export_row(session,now)
        stem=session_stem(session)
        stage=self.path
        destination=self.root/stem
        # Write a recoverable final-count summary before waiting for encoding.
        # The later writer refreshes recording metadata after encoding completes.
        try:
            write_csv(stage/'summary.csv',[row])
        except OSError as exc:
            self.status='Archive summary write failed: '+str(exc)
        self.finished=True
        self.status='Finalizing session folder'
        recorder=self.recorder
        def work():
            try:
                if recorder.worker is not None:
                    recorder.worker.join()
                if destination.exists():
                    raise FileExistsError(str(destination))
                if recorder.session_id==self.session_id:
                    row.update(recorder.metadata)
                    if row.get('recording_report_file'):
                        row['recording_report_file']=stem+'_'+row['recording_report_file']
                    row['recording_status']=recorder.status
                else:
                    row['recording_status']='Not requested'
                row['archive_folder']=stem
                # Rename only known generated artifacts; never move an open encoder file.
                for path in stage.iterdir():
                    if path.is_file() and SEGMENT.fullmatch(path.name):
                        path.rename(stage/(stem+'_'+path.name))
                write_csv(stage/(stem+'_summary.csv'),[row])
                if (stage/'summary.csv').exists():
                    (stage/'summary.csv').unlink()
                stage.rename(destination)
                self.path=destination
                self.status='Session saved: '+str(destination)
            except Exception as exc:
                self.status='Archive finalization failed; files remain in '+str(stage)+': '+str(exc)
        self.worker=threading.Thread(target=work,daemon=False)
        self.worker.start()

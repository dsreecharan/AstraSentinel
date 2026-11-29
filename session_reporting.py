"""Explicit aggregate CSV export and generated analytics replay (no camera frames)."""
import csv
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time

from PIL import Image, ImageDraw, ImageFont
from time_watermark import report_lines

MAX_SECONDS=3600
WIDTH,HEIGHT=960,540


def utc_now():
    return datetime.now(timezone.utc)


def iso(value):
    return value.isoformat(timespec='seconds') if value is not None else None


def session_row(session,now):
    if session.started is None:
        raise ValueError('No session has started.')
    start=session.started_wall
    stop=session.ended_wall
    local_start=start.astimezone()
    local_stop=stop.astimezone() if stop else None
    row=dict(session_id=session.session_id,status='active' if session.active else 'ended',
             reader_attempt=session.attempt,start_utc=iso(start),stop_utc=iso(stop),
             start_local=iso(local_start),stop_local=iso(local_stop),
             start_date=local_start.date().isoformat(),start_time=local_start.timetz().isoformat(timespec='seconds'),
             stop_date=local_stop.date().isoformat() if local_stop else None,
             stop_time=local_stop.timetz().isoformat(timespec='seconds') if local_stop else None,
             duration_seconds=round(max(0,(now if session.active else session.ended)-session.started),3),
             end_reason=session.reason or None,sample_interval_seconds=1,
             count_basis='sampled candidate observations; not unique objects')
    for prefix,tally,review in [('human',session.people,session.people_review),
                                ('vehicle',session.vehicles,session.vehicle_review)]:
        row.update({prefix+'_observations':tally.total if tally.samples else None,
                    prefix+'_peak':tally.peak if tally.samples else None,
                    prefix+'_mean_per_sample':round(tally.total/tally.samples,3) if tally.samples else None,
                    prefix+'_evaluated_samples':tally.samples,
                    prefix+'_partial_vocabulary_samples':tally.partial,
                    prefix+'_reviewed_frames':review.frames,
                    prefix+'_review_reference':review.reference if review.frames else None,
                    prefix+'_review_predicted':review.predicted if review.frames else None,
                    prefix+'_review_absolute_error':review.absolute_error if review.frames else None,
                    prefix+'_review_error_percent':round(100*review.absolute_error/review.reference,3) if review.reference else None,
                    prefix+'_review_mae':round(review.absolute_error/review.frames,3) if review.frames else None})
    row['vehicle_review_scope']='cars motorcycles buses trucks bicycles only'
    return row


def write_csv(path,rows):
    if not rows:
        raise ValueError('No data to export.')
    path=Path(path)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8-sig',newline='',dir=path.parent,delete=False) as f:
            tmp=Path(f.name)
            writer=csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        tmp.replace(path)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def dashboard(row):
    # Never accepts or reads a camera image.
    image=Image.new('RGB',(WIDTH,HEIGHT),'#101720')
    draw=ImageDraw.Draw(image)
    def text(x,y,value,size=24,color='#e9eff6'):
        try: font=ImageFont.truetype('arial.ttf',size)
        except OSError: font=ImageFont.load_default(size=size)
        draw.text((x,y),str(value),font=font,fill=color)
    def val(k):
        v=row.get(k)
        return 'N/A' if v is None else str(v)
    text(32,24,'ASTRASENTINEL / AGGREGATE SESSION REPLAY',30,'#59d7b0')
    # Recorded sample time, never encoding/playback time.
    for y,line in zip((70,102),report_lines(row)):
        try: font=ImageFont.truetype('arial.ttf',20)
        except OSError: font=ImageFont.load_default(size=20)
        draw.text((928,y),line,font=font,fill='#e9eff6',anchor='ra')
    for x,prefix,label in [(32,'human','HUMAN OBSERVATIONS'),(496,'vehicle','VEHICLE OBSERVATIONS')]:
        draw.rounded_rectangle((x,154,x+432,340),radius=15,fill='#1a2532')
        text(x+16,170,label,22,'#a0afbf')
        text(x+16,207,val(prefix+'_observations'),48)
        text(x+16,278,'Peak '+val(prefix+'_peak')+'   Samples '+val(prefix+'_evaluated_samples'),20)
        text(x+16,310,'Mean '+val(prefix+'_mean_per_sample')+' / sample',19)
    text(32,364,'Reviewed count error: human '+val('human_review_error_percent')+' | base vehicle '+val('vehicle_review_error_percent')+' (%)',19)
    text(32,395,'Vehicle partial-coverage samples: '+val('vehicle_partial_vocabulary_samples'),19)
    text(32,429,'Status: '+val('status')+' | '+val('end_reason'),19)
    text(32,470,'Sampled observations, not unique entities. No camera footage or identities.',19,'#ffc582')
    text(32,498,'Review error applies only to manually reviewed frames. Timeline may have gaps.',17,'#a0afbf')
    return image


def encode_replay(exe,path,rows):
    """Encode a generated report slide per recorded snapshot; not source footage."""
    partial=path.with_name(path.stem+'.partial.mp4')
    try:
        with tempfile.TemporaryFile() as err:
            proc=subprocess.Popen([exe,'-hide_banner','-loglevel','error','-n','-f','rawvideo',
                '-pix_fmt','rgb24','-s',f'{WIDTH}x{HEIGHT}','-r','1','-i','pipe:0',
                '-an','-c:v','libx264','-preset','fast','-crf','23','-pix_fmt','yuv420p',
                '-movflags','+faststart',str(partial)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                for row in rows:
                    proc.stdin.write(dashboard(row).tobytes())
                proc.stdin.close()
                if proc.wait(timeout=60)!=0:
                    raise RuntimeError('FFmpeg could not encode the analytics replay.')
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                if not proc.stdin.closed:
                    proc.stdin.close()
        partial.replace(path)
    finally:
        if partial.exists():
            partial.unlink()


class ReportRecorder:
    """Opt-in aggregate snapshots, bounded to one hour. No footage input."""
    def __init__(self):
        self.active=False
        self.worker=None
        self.status='Not recording'
        self.rows=[]
        self.metadata={}
        self.session_id=None
        self.recording_index=0

    def start(self,session,now,folder):
        if self.active or (self.worker and self.worker.is_alive()):
            raise RuntimeError('Recording or finalization already active.')
        if not session.active:
            raise ValueError('Connect fresh video first.')
        exe=shutil.which('ffmpeg')
        if not exe:
            raise RuntimeError('FFmpeg not on PATH.')
        self.exe=exe
        self.recording_index+=1
        self.folder=Path(folder)
        self.session_id=session.session_id
        self.started=now
        self.next_sample=now
        self.rows=[]
        self.metadata={'recording_start_utc':iso(utc_now()),'recording_stop_utc':None,
                       'recording_duration_seconds':None,'recording_report_file':None,
                       'recording_snapshot_count':0,'recording_segment':self.recording_index}
        self.active=True
        self.status='Recording aggregate replay'
        self.tick(session,now)

    def tick(self,session,now):
        if not self.active:
            return
        if not session.active or session.session_id!=self.session_id or now-self.started>=MAX_SECONDS:
            self.stop(session,now)
            return
        if now>=self.next_sample:
            self.capture(session,now)
            self.next_sample=now+1

    def capture(self,session,now):
        row=session_row(session,now)
        stamp=utc_now()
        row.update(recording_sample_utc=iso(stamp),recording_sample_local=iso(stamp.astimezone()),
                   recording_elapsed_seconds=round(now-self.started,3))
        self.rows.append(row)

    def stop(self,session,now):
        if not self.active:
            return
        self.active=False
        if session.session_id==self.session_id:
            self.capture(session,now)
        rows=self.rows
        name=f'rec{self.recording_index:03d}'
        path=self.folder/(name+'.mp4')
        csv_path=self.folder/(name+'_timeline.csv')
        self.metadata.update(recording_stop_utc=iso(utc_now()),recording_duration_seconds=round(max(0,now-self.started),3),
                             recording_snapshot_count=len(rows))
        self.status='Finalizing analytics replay'
        def work():
            try:
                write_csv(csv_path,rows)
                encode_replay(self.exe,path,rows)
                self.metadata['recording_report_file']=path.name
                self.status='Saved: '+path.name
            except Exception as exc:
                self.status='Recording export failed: '+str(exc)
        self.worker=threading.Thread(target=work,daemon=False)
        self.worker.start()

    def export_row(self,session,now):
        row=session_row(session,now)
        keys=('recording_start_utc','recording_stop_utc','recording_duration_seconds','recording_report_file','recording_snapshot_count','recording_segment')
        row.update({k:self.metadata.get(k) if self.session_id==session.session_id else None for k in keys})
        return row

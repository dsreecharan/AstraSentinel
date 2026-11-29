"""PC-clock watermark formatting. No aircraft timestamps or telemetry."""
from datetime import datetime,timedelta


def elapsed(seconds):
    seconds=int(max(0,seconds))
    hours,rest=divmod(seconds,3600)
    minutes,seconds=divmod(rest,60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def clock(stamp):
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError('Timezone-aware timestamp required.')
    return stamp.strftime('%Y-%m-%d %H:%M:%S %z')


def preview_lines(session,recorder,received):
    if not session.active or session.started is None or session.started_wall is None:
        return ()
    # The reader stores local monotonic receive time, not camera capture time.
    delta=received-session.started
    stamp=(session.started_wall+timedelta(seconds=delta)).astimezone()
    lines=['PC '+clock(stamp),'SESSION '+elapsed(delta)]
    if (recorder.active and recorder.session_id==session.session_id
            and received>=recorder.started):
        lines.append('REC '+elapsed(received-recorder.started))
    return tuple(lines)


def report_lines(row):
    # Prefer the local offset preserved at recording time. Older rows use UTC.
    stamp=datetime.fromisoformat(row.get('recording_sample_local') or row['recording_sample_utc'])
    return ('PC REPORT '+clock(stamp),
            'SESSION '+elapsed(row['duration_seconds'])+'  |  REC '+elapsed(row['recording_elapsed_seconds']))

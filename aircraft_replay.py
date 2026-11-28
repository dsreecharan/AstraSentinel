"""Read-only historical aircraft instrument replay, without geographic tracks."""
from bisect import bisect_right
import csv
from dataclasses import dataclass
from pathlib import Path
import math
from statistics import median
from telemetry_quality import number, MAX_ROWS

CHANNELS={
    'OSD.height':('Relative height','m'),
    'OSD.vpsHeight':('VPS height','m'),
    'OSD.altitude':('Reported altitude','m'),
    'OSD.pitch':('Aircraft pitch','deg'),
    'OSD.roll':('Aircraft roll','deg'),
    'OSD.yaw':('Aircraft yaw','deg'),
    'GIMBAL.pitch':('Gimbal pitch','deg'),
    'GIMBAL.roll':('Gimbal roll','deg'),
    'GIMBAL.yaw':('Gimbal yaw','deg'),
    'OSD.gpsNum':('GPS satellites',''),
    'OSD.gpsLevel':('GPS level',''),
    'BATTERY.chargeLevel':('Battery charge','%'),
    'BATTERY.temperature':('Battery temperature','C'),
    'RC.downlinkSignal':('Downlink signal',''),
    'RC.uplinkSignal':('Uplink signal',''),
}


@dataclass(frozen=True)
class Replay:
    times: tuple
    columns: dict
    all_zero: frozenset
    interval: float | None

    @property
    def duration(self):
        return self.times[-1]

    def index(self,seconds):
        if not math.isfinite(seconds):
            raise ValueError('Invalid replay time')
        return max(0,min(len(self.times)-1,bisect_right(self.times,seconds)-1))

    def sample(self,seconds):
        i=self.index(seconds)
        # Do not present a held reading as current across a large timing gap.
        if seconds-self.times[i]>max(.25,3*(self.interval or .1)):
            return None
        return {key:values[i] for key,values in self.columns.items()}


def load_replay(path):
    times=[]
    cols={k:[] for k in CHANNELS}
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if 'OSD.flyTime' not in (reader.fieldnames or ()):
            raise ValueError('Missing OSD.flyTime column.')
        for row in reader:
            if len(times)>=MAX_ROWS:
                raise ValueError('Log exceeds replay row limit.')
            t=number(row.get('OSD.flyTime'))
            if t is None or t<0 or (times and t<=times[-1]):
                raise ValueError('Flight time must be finite, nonnegative and strictly increasing. Audit log first.')
            times.append(t)
            for key in cols:
                cols[key].append(number(row.get(key)))
    if not times:
        raise ValueError('No telemetry samples.')
    dt=[b-a for a,b in zip(times,times[1:])]
    zero=frozenset(k for k,v in cols.items() if any(x is not None for x in v)
                   and all(x is None or x==0 for x in v))
    return Replay(tuple(t-times[0] for t in times),{k:tuple(v) for k,v in cols.items()},zero,
                  median(dt) if dt else None)


def display_value(replay,key,sample):
    val=sample.get(key) if sample is not None else None
    if val is None:
        return 'N/A'
    unit=CHANNELS[key][1]
    suffix=' (unverified all-zero)' if key in replay.all_zero else ''
    if key=='BATTERY.chargeLevel' and val==0 and not suffix:
        suffix=' (verify zero)'
    if key=='OSD.height' and val<0:
        suffix=' (relative)'
    return f'{val:.2f} {unit}'.strip()+suffix


def chart_segments(replay,key,budget=1000):
    """Bound plotted points, preserving gap and angular-wrap breaks."""
    values=replay.columns[key]
    step=max(1,math.ceil(len(values)/budget))
    segments=[]
    segment=[]
    previous=None
    for i,v in enumerate(values):
        gap=i>0 and replay.times[i]-replay.times[i-1]>max(.25,3*(replay.interval or .1))
        wrap=key.endswith('.yaw') and previous is not None and v is not None and abs(v-previous)>180
        if v is None or gap or wrap:
            if segment:
                segments.append(segment)
                segment=[]
        if v is not None and (i%step==0 or i==len(values)-1):
            segment.append((replay.times[i],v))
        previous=v
    if segment:
        segments.append(segment)
    return segments

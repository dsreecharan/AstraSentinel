"""Offline aircraft-log quality audit. No coordinates, identifiers or raw rows exported."""
import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import median, mean

FIELDS=('OSD.flyTime','OSD.height','OSD.vpsHeight','OSD.altitude',
        'OSD.pitch','OSD.roll','OSD.yaw','GIMBAL.pitch','GIMBAL.roll','GIMBAL.yaw',
        'OSD.gpsNum','OSD.gpsLevel','BATTERY.chargeLevel','BATTERY.temperature')
MAX_ROWS=250000


def number(value):
    try:
        x=float(value)
        return x if math.isfinite(x) else None
    except (TypeError,ValueError):
        return None


def timestamp(value):
    try:
        dt=datetime.fromisoformat(value.replace('Z','+00:00'))
        return dt.timestamp() if dt.tzinfo is not None else None
    except (AttributeError,ValueError,OverflowError,OSError):
        return None


def timing(values):
    intervals=[b-a for a,b in zip(values,values[1:]) if a is not None and b is not None]
    positive=[d for d in intervals if d>0]
    typical=median(positive) if positive else None
    return dict(valid_samples=sum(v is not None for v in values),
                adjacent_pairs=len(intervals),duplicates=intervals.count(0),
                backwards=sum(d<0 for d in intervals),
                median_interval_s=round(typical,6) if typical is not None else None,
                median_rate_hz=round(1/typical,3) if typical else None,
                max_positive_gap_s=round(max(positive),6) if positive else None,
                gaps_over_twice_median=sum(d>2*typical+1e-8 for d in positive) if typical else None)


def angular_difference(a,b):
    return (a-b+180)%360-180


def stats(values,angular=False):
    valid=[x for x in values if x is not None]
    result=dict(valid=len(valid),missing_or_invalid=len(values)-len(valid),
                zeros=valid.count(0),constant=len(set(valid))==1 if valid else None,
                all_zero=bool(valid) and all(x==0 for x in valid))
    if not valid:
        return result
    result.update(minimum=min(valid),maximum=max(valid))
    if angular:
        c=mean(math.cos(math.radians(x)) for x in valid)
        s=mean(math.sin(math.radians(x)) for x in valid)
        strength=math.hypot(c,s)
        result.update(circular_mean_deg=round(math.degrees(math.atan2(s,c)),3) if strength>1e-8 else None,
                      circular_concentration=round(strength,5))
    else:
        result['mean']=round(mean(valid),5)
    return result


def audit(rows,headers):
    headers=set(headers or ())
    fields={p:[number(r.get(p)) for r in rows] for p in FIELDS}
    fly=fields['OSD.flyTime']
    wall=[timestamp(r.get('CUSTOM.dateTime')) for r in rows]
    yaw_delta=[angular_difference(g,a) if g is not None and a is not None else None
               for a,g in zip(fields['OSD.yaw'],fields['GIMBAL.yaw'])]
    lat=[number(r.get('OSD.latitude')) for r in rows]
    lon=[number(r.get('OSD.longitude')) for r in rows]
    # Only a field completeness result; never return coordinates or their ranges.
    coord_valid=sum(a is not None and b is not None and -90<=a<=90 and -180<=b<=180
                    and (a,b)!=(0,0) for a,b in zip(lat,lon))
    warnings=[]
    for p,values in fields.items():
        if p not in headers:
            warnings.append(p+': absent column')
        elif values and all(v is None for v in values):
            warnings.append(p+': no finite numeric samples')
        elif values and all(v==0 for v in values):
            warnings.append(p+': all zero; verify actual sensor value vs decoder default')
    if any(v is not None and v<0 for v in fields['OSD.height']):
        warnings.append('Negative relative height: do not interpret as terrain clearance')
    if any(v==0 for v in fields['BATTERY.chargeLevel']):
        warnings.append('Zero battery charge samples: verify initialization and battery state')
    return dict(samples=len(rows),fields={p:dict(present=p in headers,**stats(v,p.endswith('.yaw')))
                   for p,v in fields.items()},
                flight_clock=timing(fly),wall_clock=timing(wall),
                gps_coordinate_pairs_plausible=coord_valid,
                gps_note='Range/nonzero check only; not GPS accuracy or fix validation.',
                yaw_difference=stats(yaw_delta,True),
                warnings=warnings,
                limitations=['Historical log only; no live telemetry or video synchronization.',
                             'Angular units assumed degrees and flyTime assumed seconds; verify decoder conventions.',
                             'Similar yaw values do not establish the gimbal reference frame.',
                             'Wall clock requires explicit timezone; naive timestamps are rejected.',
                             'No flight location, absolute timestamps, raw samples or identifiers exported.'])


def read_audit(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        rows=[]
        for r in reader:
            if len(rows)>=MAX_ROWS:
                raise ValueError('Record exceeds laboratory limit of 250000 rows.')
            rows.append(r)
        if not rows:
            raise ValueError('CSV contains no data rows.')
        return audit(rows,reader.fieldnames)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=json.dumps(read_audit(args.csv),indent=2,allow_nan=False)
    if args.output:
        if args.output.resolve()==args.csv.resolve():
            parser.error('Output must not overwrite input.')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open('x',encoding='utf-8') as f:
            f.write(result+'\n')
    print(result)


if __name__=='__main__':
    main()

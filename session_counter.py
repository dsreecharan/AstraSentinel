"""Volatile, sampled aggregate session statistics; no tracking or identity data."""
from dataclasses import dataclass
from situational_awareness import evaluated_labels, VEHICLES
from perception_fusion import valid_detection


@dataclass
class Tally:
    samples: int = 0
    total: int = 0
    peak: int = 0

    def add(self,n):
        self.samples+=1
        self.total+=n
        self.peak=max(self.peak,n)


class SessionCounter:
    def __init__(self):
        self.active=False
        self.attempt=None
        self.started=None
        self.ended=None
        self.reason=''
        self.next_sample=0.
        self.last_sequence=-1
        self.people=Tally()
        self.vehicles=Tally()

    def finish(self,now,reason):
        if self.active:
            self.active=False
            self.ended=max(self.started,now)
            self.reason=reason

    def update(self,now,live,attempt,result,profile,stream_open=True):
        """Start on first fresh video; end on reader loss or attempt change.
        A temporary stale frame pauses sampling; UI view does not affect collection.
        result must be a fresh, current-reader AI result or None.
        """
        if self.active and (not stream_open or self.attempt!=attempt):
            self.finish(now,'Stream ended or reader restarted')
        if live and stream_open and not self.active:
            self.active=True
            self.attempt=attempt
            self.started=now
            self.ended=None
            self.reason=''
            self.next_sample=now
            self.last_sequence=-1
            self.people=Tally()
            self.vehicles=Tally()
        if not (self.active and live and stream_open and result is not None):
            return
        if (result.attempt!=self.attempt or result.sequence<=self.last_sequence
                or not 0<=now-result.received<=1.0 or now<self.next_sample):
            return
        engines,covered=evaluated_labels(result,profile)
        if not covered.intersection(VEHICLES|{'person'}):
            return
        self.last_sequence=result.sequence
        self.next_sample=now+1.0
        valid=[d for d in result.detections if d.source in engines
               and d.label in covered and valid_detection(d)]
        if 'person' in covered:
            self.people.add(sum(d.label=='person' for d in valid))
        if covered.intersection(VEHICLES):
            self.vehicles.add(sum(d.label in VEHICLES for d in valid))

    def report(self,now):
        if self.started is None:
            return 'SESSION TOTALS | Waiting for fresh video\nNo samples yet.'
        duration=max(0,(now if self.active else self.ended)-self.started)
        state='Active' if self.active else 'Ended: '+self.reason
        lines=[f'SESSION TOTALS | {state} | {int(duration)} s']
        for name,t in [('Humans',self.people),('Road vehicles',self.vehicles)]:
            if not t.samples:
                lines.append(f'{name}: not evaluated')
            else:
                lines.append(f'{name}: {t.total} observations | peak {t.peak} | {t.samples} samples')
        lines.append('Sampled at most once/sec. Repeated appearances count again; not unique totals.')
        return '\n'.join(lines)

"""Volatile, sampled aggregate session statistics; no tracking or identity data."""
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from situational_awareness import evaluated_labels, VEHICLES
from perception_fusion import valid_detection

BASE_VEHICLES = frozenset(('car','motorcycle','bus','truck','bicycle'))


@dataclass
class Tally:
    samples: int = 0
    total: int = 0
    peak: int = 0
    partial: int = 0

    def add(self,n,partial=False):
        self.partial+=int(partial)
        self.samples+=1
        self.total+=n
        self.peak=max(self.peak,n)


@dataclass
class CountReview:
    frames: int = 0
    reference: int = 0
    predicted: int = 0
    absolute_error: int = 0
    last_sequence: int = -1

    def add(self,sequence,predicted,reference):
        if sequence<=self.last_sequence or type(reference) is not int or reference<0:
            return False
        self.frames+=1
        self.reference+=reference
        self.predicted+=predicted
        self.absolute_error+=abs(predicted-reference)
        self.last_sequence=sequence
        return True

    def report(self):
        if not self.frames:
            return 'N/A (no reviewed frames)'
        rate=f'{100*self.absolute_error/self.reference:.1f}%' if self.reference else 'N/A (zero reference total)'
        return f'{rate} | MAE {self.absolute_error/self.frames:.2f}/frame | {self.frames} reviewed | reference {self.reference}, predicted {self.predicted}'


def review_candidates(result,profile):
    """Count only categories for which the complete review vocabulary ran."""
    engines,covered=evaluated_labels(result,profile)
    valid=[d for d in result.detections if d.source in engines and d.label in covered and valid_detection(d)]
    return (sum(d.label=='person' for d in valid) if 'person' in covered else None,
            sum(d.label in BASE_VEHICLES for d in valid) if BASE_VEHICLES <= covered else None)


class SessionCounter:
    def __init__(self):
        self.active=False
        self.session_id=None
        self.started_wall=None
        self.ended_wall=None
        self.attempt=None
        self.started=None
        self.ended=None
        self.reason=''
        self.next_sample=0.
        self.last_sequence=-1
        self.people=Tally()
        self.vehicles=Tally()
        self.people_review=CountReview()
        self.vehicle_review=CountReview()

    def finish(self,now,reason):
        if self.active:
            self.active=False
            self.ended=max(self.started,now)
            self.reason=reason
            self.ended_wall=datetime.now(timezone.utc)

    def update(self,now,live,attempt,result,profile,stream_open=True):
        """Start on first fresh video; end on reader loss or attempt change.
        A temporary stale frame pauses sampling; UI view does not affect collection.
        result must be a fresh, current-reader AI result or None.
        """
        if self.active and (not stream_open or self.attempt!=attempt):
            self.finish(now,'Stream ended or reader restarted')
        if live and stream_open and not self.active:
            self.active=True
            self.session_id=uuid4().hex
            self.started_wall=datetime.now(timezone.utc)
            self.ended_wall=None
            self.attempt=attempt
            self.started=now
            self.ended=None
            self.reason=''
            self.next_sample=now
            self.last_sequence=-1
            self.people=Tally()
            self.vehicles=Tally()
            self.people_review=CountReview()
            self.vehicle_review=CountReview()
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
            self.vehicles.add(sum(d.label in VEHICLES for d in valid),partial=not VEHICLES<=covered)

    def review(self,result,profile,people=None,vehicles=None):
        if not self.active or result is None or result.attempt!=self.attempt or result.received<self.started-1:
            return False
        p,v=review_candidates(result,profile)
        changed=False
        if p is not None and people is not None:
            changed=self.people_review.add(result.sequence,p,people) or changed
        if v is not None and vehicles is not None:
            changed=self.vehicle_review.add(result.sequence,v,vehicles) or changed
        return changed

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
                lines.append(f'{name}: {t.total} observations | peak {t.peak} | mean {t.total/t.samples:.1f}/sample | {t.samples} samples')
                if t.partial:
                    lines.append(f'  Partial vocabulary: {t.partial}/{t.samples} samples')
        lines.append('Reviewed count error (not detector FP/FN):')
        lines.append('Humans: '+self.people_review.report())
        lines.append('Base road vehicles: '+self.vehicle_review.report())
        lines.append('Sampled at most once/sec. Repeated appearances count again; not unique totals.')
        return '\n'.join(lines)

"""Compact read-only display of existing anonymous aggregate observations."""
from situational_awareness import display_summary


def frame_text(result,profile,live,overlay):
    summary,status=display_summary(result,profile,live,False,overlay)
    if summary is None:
        return 'Frame observations | '+status
    parts=[]
    for title,group in zip(('Road vehicles','Infrastructure','Hazards'),summary.groups):
        value='N/A' if group.count is None else str(group.count)
        if group.count is not None and group.coverage=='partial vocabulary':
            value+=' (partial)'
        parts.append(title+' '+value)
    return 'Frame candidates | '+'  |  '.join(parts)+'\n'+summary.hazard_note


def session_text(session,now):
    if session.started is None:
        return 'Session totals | Waiting for fresh video'
    seconds=int(max(0,(now if session.active else session.ended)-session.started))
    h,rest=divmod(seconds,3600)
    m,s=divmod(rest,60)
    def fmt(tally):
        if not tally.samples:
            return 'N/A'
        return f'{tally.total} ({tally.samples} samples'+(
            f', {tally.partial} partial' if tally.partial else '')+')'
    state='Active' if session.active else 'Ended'
    return (f'Session {state} | {h:02d}:{m:02d}:{s:02d} | '
            f'Human {fmt(session.people)} | Road vehicle {fmt(session.vehicles)}'
            '\nSampled candidate observations, not unique entities.')

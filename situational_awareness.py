"""Frame-local anonymous environmental summaries, without tracking or history."""
from collections import Counter
from dataclasses import dataclass
from perception_profiles import PROFILES, WORLD_PROFILE, FUSION_PROFILE, WORLD_PROMPTS
from perception_fusion import valid_detection

VEHICLES = frozenset(('car','motorcycle','bus','truck','bicycle','auto rickshaw','van','ambulance','fire engine'))
INFRA = frozenset(('traffic light','stop sign','fire hydrant','parking meter','bench','traffic cone','road barricade'))
HAZARDS = frozenset(('fire','smoke','road debris','fallen tree','flooded road'))
WORLD_NAMES = frozenset(WORLD_PROMPTS)
GROUPS = (('Road vehicle candidates',VEHICLES),('Infrastructure candidates',INFRA),
          ('Environmental hazard candidates',HAZARDS))


@dataclass(frozen=True)
class Group:
    name: str
    count: int | None
    labels: tuple
    coverage: str


@dataclass(frozen=True)
class Summary:
    groups: tuple
    engines: tuple
    hazard_note: str


def summarize(result, profile):
    """Summarize only classes actually evaluated on this frame.

    Counts describe candidate boxes, not unique vehicles or verified events.
    None means not evaluated. No absence of hazards is inferred from zero.
    """
    if result is None:
        return None
    engines=tuple(name for name,_ in result.model_times)
    covered=set()
    if 'COCO' in engines:
        primary='Public safety objects' if profile==FUSION_PROFILE else profile
        if primary in PROFILES:
            wanted=PROFILES[primary]
            # For All COCO, these are the relevant classes known to be present.
            covered.update((VEHICLES|INFRA)-{'auto rickshaw','van','ambulance','fire engine','traffic cone','road barricade'} if wanted is None else wanted)
    if 'World' in engines and profile in (WORLD_PROFILE,FUSION_PROFILE):
        covered.update(WORLD_NAMES)
    counts=Counter(d.label for d in result.detections
                   if d.source in engines and d.label in covered and valid_detection(d))
    groups=[]
    for name,labels in GROUPS:
        available=labels & covered
        observed=tuple(sorted((label,counts[label]) for label in available if counts[label]))
        groups.append(Group(name,sum(n for _,n in observed) if available else None,
                            observed,'full configured vocabulary' if available==labels else
                            'partial vocabulary' if available else 'not evaluated'))
    hazard=groups[-1]
    if hazard.count is None:
        note='Hazard vocabulary was not evaluated on this frame.'
    elif hazard.count:
        note='Environmental candidates present. Human review required.'
    else:
        note='No hazard candidates returned; this does not establish safe conditions.'
    return Summary(tuple(groups),engines,note)


def display_summary(result, profile, live, frozen, overlay):
    """Never show live summaries for frozen, raw, disconnected or stale views."""
    if frozen:
        return None,'Paused — frozen frame.'
    if not live:
        return None,'Unavailable — no fresh annotated frame.'
    if not overlay:
        return None,'Paused — select AI overlay.'
    if result is None:
        return None,'Waiting for fresh AI output.'
    summary=summarize(result,profile)
    if not summary.engines:
        return None,'Unavailable — model coverage unknown.'
    return summary,'Current annotated frame only.'

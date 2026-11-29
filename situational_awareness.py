"""Frame-local anonymous environmental summaries, without tracking or history."""
from collections import Counter
from dataclasses import dataclass
from perception_profiles import PROFILES, ROAD_CLASSES, WORLD_PROFILE, FUSION_PROFILE, WORLD_PROMPTS
from perception_fusion import valid_detection

VEHICLES = frozenset(('car', 'motorcycle', 'bus', 'truck', 'bicycle', 'auto rickshaw', 'van', 'ambulance', 'fire engine'))
PLATES = frozenset(('vehicle registration plate', 'license_plate'))
INFRA = frozenset(('traffic light', 'stop sign', 'fire hydrant', 'parking meter', 'bench', 'traffic cone', 'road barricade'))
HAZARDS = frozenset(('fire', 'smoke', 'road debris', 'fallen tree', 'flooded road'))
WORLD_NAMES = frozenset(WORLD_PROMPTS)
GROUPS = (
    ('Road vehicle candidates', VEHICLES),
    ('Number plate candidates', PLATES),
    ('Infrastructure candidates', INFRA),
    ('Environmental hazard candidates', HAZARDS),
)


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


def evaluated_labels(result, profile):
    engines = tuple(name for name, _ in result.model_times)
    covered = set()
    if 'COCO' in engines:
        primary = 'Public safety objects' if profile == FUSION_PROFILE else profile
        if primary in PROFILES:
            wanted = PROFILES[primary]
            # For All COCO, these are the relevant classes known to be present.
            covered.update((VEHICLES | INFRA | {'person'}) - {'auto rickshaw', 'van', 'ambulance', 'fire engine', 'traffic cone', 'road barricade'} if wanted is None else wanted)
    if 'OIV7' in engines or 'Custom' in engines:
        covered.update(ROAD_CLASSES)
    if 'World' in engines and profile in (WORLD_PROFILE, FUSION_PROFILE):
        covered.update(WORLD_NAMES)
    return engines, covered


def summarize(result, profile):
    """Frame-local candidate counts; None means not evaluated."""
    if result is None:
        return None
    engines, covered = evaluated_labels(result, profile)
    counts = Counter(
        d.label for d in result.detections
        if d.source in engines and d.label in covered and valid_detection(d)
    )
    groups = []
    for name, labels in GROUPS:
        available = labels & covered
        observed = tuple(sorted((label, counts[label]) for label in available if counts[label]))
        groups.append(
            Group(
                name,
                sum(n for _, n in observed) if available else None,
                observed,
                'full configured vocabulary' if available == labels else
                'partial vocabulary' if available else 'not evaluated',
            )
        )
    hazard = groups[-1]
    if hazard.count is None:
        note = 'Hazard vocabulary was not evaluated on this frame.'
    elif hazard.count:
        note = 'Environmental candidates present. Human review required.'
    else:
        note = 'No hazard candidates returned; this does not establish safe conditions.'
    return Summary(tuple(groups), engines, note)


def display_summary(result, profile, live, frozen, overlay):
    """Never show live summaries for frozen, raw, disconnected or stale views."""
    if frozen:
        return None, 'Paused — frozen frame.'
    if not live:
        return None, 'Unavailable — no fresh annotated frame.'
    if not overlay:
        return None, 'Paused — select AI overlay.'
    if result is None:
        return None, 'Waiting for fresh AI output.'
    summary = summarize(result, profile)
    if not summary.engines:
        return None, 'Unavailable — model coverage unknown.'
    return summary, 'Current annotated frame only.'
"""Operational detection profiles. Labels are observations, not incident verdicts."""
BASE_ROAD = frozenset(('person', 'bicycle', 'car', 'motorcycle', 'bus', 'truck', 'train', 'boat', 'airplane'))
PLATES = frozenset(('vehicle registration plate', 'license_plate'))
INFRASTRUCTURE = frozenset(('traffic light', 'stop sign', 'fire hydrant', 'parking meter', 'bench'))
PERSONAL = frozenset(('backpack', 'handbag', 'suitcase', 'umbrella', 'bottle', 'cell phone'))
ANIMALS = frozenset(('dog', 'cow', 'horse', 'cat', 'sheep', 'bird'))
ALL_COCO = 'All COCO objects'
WORLD_PROFILE = 'Experimental traffic + hazards'
FUSION_PROFILE = 'Combined traffic + hazards'
WORLD_MODEL = 'yolov8s-worldv2.pt'
WORLD_PROMPTS = ('person', 'car', 'motorcycle', 'bus', 'truck', 'bicycle',
                 'auto rickshaw', 'van', 'ambulance', 'fire engine',
                 'traffic cone', 'road barricade', 'traffic light', 'stop sign',
                 'road debris', 'fallen tree', 'fire', 'smoke', 'flooded road')
ROAD_CLASSES = BASE_ROAD | frozenset(('auto rickshaw', 'van', 'ambulance', 'fire engine')) | PLATES
PROFILES = {
    'People + vehicles': BASE_ROAD,
    'People only': frozenset(('person',)),
    'Traffic + infrastructure': BASE_ROAD | INFRASTRUCTURE,
    'Infrastructure only': INFRASTRUCTURE,
    'Public safety objects': BASE_ROAD | INFRASTRUCTURE | PERSONAL | ANIMALS,
    'Animals': ANIMALS,
    ALL_COCO: None,
}
PROFILE_OPTIONS = tuple(PROFILES) + (WORLD_PROFILE, FUSION_PROFILE)


def class_ids(names, profile):
    """Resolve by name, not assumed COCO numeric IDs. Fail closed on mismatch."""
    if profile not in PROFILES:
        raise ValueError(f'Unknown COCO profile: {profile}')
    wanted = PROFILES[profile]
    if wanted is None:
        return None
    mapping = names if isinstance(names, dict) else dict(enumerate(names))
    present = set(mapping.values())
    missing = wanted - present
    if missing:
        raise ValueError('Model lacks profile classes: ' + ', '.join(sorted(missing)))
    return [int(i) for i, name in mapping.items() if name in wanted]


def model_for_profile(model, profile):
    if profile == WORLD_PROFILE:
        return WORLD_MODEL
    if profile == FUSION_PROFILE:
        return 'yolo11s.pt' if model == WORLD_MODEL else model
    if profile not in PROFILES:
        raise ValueError(f'Unknown profile: {profile}')
    return 'yolo11s.pt' if model == WORLD_MODEL else model


def fps_for_profile(fps, profile):
    return min(fps, 10) if profile == WORLD_PROFILE else fps
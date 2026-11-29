"""Validation for an explicitly selected, trusted local detection checkpoint."""
from perception_profiles import ROAD_CLASSES

CUSTOM_PT = 'trained.pt'
CUSTOM_PROFILE = 'People + vehicles'


def validated_names(names):
    """No guessed labels, implicit numeric mappings or identifier classes."""
    if isinstance(names, (list, tuple)):
        names = dict(enumerate(names))
    if not isinstance(names, dict) or not names:
        raise ValueError('trained.pt requires explicit class metadata.')
    result = {}
    for key, label in names.items():
        if type(key) is not int or key < 0:
            raise ValueError('Invalid checkpoint class index.')
        if not isinstance(label, str):
            raise ValueError('trained.pt must contain only general people/vehicle detection categories.')
        normalized = label.strip().casefold()
        if normalized not in ROAD_CLASSES:
            raise ValueError('trained.pt must contain only general people/vehicle detection categories.')
        result[key] = normalized
    if set(result) != set(range(len(result))) or len(set(result.values())) != len(result):
        raise ValueError('Class indices must be contiguous and names unique.')
    return result
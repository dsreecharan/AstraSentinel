"""Frame-local fusion and secondary inference cadence; no cached boxes or identities."""
import math


def box_iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0, x2-x1) * max(0, y2-y1)
    area_a = max(0, a[2]-a[0]) * max(0, a[3]-a[1])
    area_b = max(0, b[2]-b[0]) * max(0, b[3]-b[1])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def valid_detection(d):
    return (len(d.box) == 4 and all(math.isfinite(x) for x in d.box)
            and d.box[2] > d.box[0] and d.box[3] > d.box[1]
            and math.isfinite(d.confidence) and 0 <= d.confidence <= 1)


def fuse(primary, secondary, threshold=0.5):
    """Prefer primary for overlapping equal-label boxes across models.

    Scores from different models are not calibrated against one another.
    Different labels are retained as separate candidates, not verified entities.
    """
    first = tuple(d for d in primary if valid_detection(d))
    second = tuple(d for d in secondary if valid_detection(d))
    return first + tuple(d for d in second if not any(
        p.label == d.label and box_iou(p.box, d.box) >= threshold for p in first))


class Cadence:
    def __init__(self, fps):
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError('Secondary FPS must be positive')
        self.period = 1.0 / fps
        self.next_due = None

    def due(self, now):
        if self.next_due is None or now >= self.next_due:
            self.next_due = now + self.period
            return True
        return False

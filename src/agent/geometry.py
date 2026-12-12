from __future__ import annotations

from .models import Label


def iou(left: Label | None, right: Label | None) -> float | None:
    if left is None or right is None:
        return None
    ax1, ay1, ax2, ay2 = left.coordinates
    bx1, by1, bx2, by2 = right.coordinates
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    intersection = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    left_area = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    right_area = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = left_area + right_area - intersection
    if union <= 0:
        return None
    return round(max(0.0, min(1.0, intersection / union)), 6)


def aspect_ratio(label: Label | None) -> float | None:
    if label is None:
        return None
    x1, y1, x2, y2 = label.coordinates
    width, height = x2 - x1, y2 - y1
    if width <= 0 or height <= 0:
        return None
    return round(width / height, 6)

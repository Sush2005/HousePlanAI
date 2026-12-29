"""Macro IoU between predicted and ground-truth room sets, matching the metric
the T2D paper reports (54.34 for their Seq2Seq+boundary baseline) so your
results are directly comparable.

Rooms are matched by type first (greedy, highest-IoU-first within each type),
since diffusion output has no inherent room ordering — this mirrors how the
T2D paper's own evaluation handles the set-vs-sequence mismatch.
"""
from __future__ import annotations

from utils.vectorize import RoomBox


def box_iou(a: RoomBox, b: RoomBox) -> float:
    ax0, ax1 = a.center_x - a.width / 2, a.center_x + a.width / 2
    ay0, ay1 = a.center_y - a.height / 2, a.center_y + a.height / 2
    bx0, bx1 = b.center_x - b.width / 2, b.center_x + b.width / 2
    by0, by1 = b.center_y - b.height / 2, b.center_y + b.height / 2

    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    area_a = a.width * a.height
    area_b = b.width * b.height
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def macro_iou(pred_rooms: list[RoomBox], gt_rooms: list[RoomBox]) -> float:
    """Per-room-type average IoU, then averaged across types present in
    ground truth (unmatched predicted/gt rooms count as 0 IoU)."""
    types = sorted({r.room_type for r in gt_rooms} | {r.room_type for r in pred_rooms})
    if not types:
        return 0.0

    per_type_scores = []
    for t in types:
        gt_t = [r for r in gt_rooms if r.room_type == t]
        pred_t = [r for r in pred_rooms if r.room_type == t]
        if not gt_t:
            continue
        used = set()
        scores = []
        for g in gt_t:
            best_iou, best_j = 0.0, -1
            for j, p in enumerate(pred_t):
                if j in used:
                    continue
                iou = box_iou(g, p)
                if iou > best_iou:
                    best_iou, best_j = iou, j
            if best_j >= 0:
                used.add(best_j)
            scores.append(best_iou)
        per_type_scores.append(sum(scores) / len(scores))

    return sum(per_type_scores) / len(per_type_scores) if per_type_scores else 0.0


"""
Hard Relationship Enforcement V1
================================

Purpose
-------
Deterministically preserve explicit user-requested spatial
relationships after learned V2.1 geometry refinement.

Supported hard relations:
    - access
    - connected

The module moves room CENTERS only.

It does NOT modify:
    - width
    - height
    - orientation
    - room type
    - semantic vector
    - padding
    - model weights

Strategy
--------
For every violated ACCESS / CONNECTED relationship:

1. Prefer moving the smaller endpoint room.
2. Generate candidate positions around all four sides of
   the target room.
3. Require candidate relationship gap <= threshold.
4. Require candidate to remain inside normalized plot.
5. Reject candidates that create a NEW overlap pair.
6. Select the valid candidate requiring minimum movement.
7. If the smaller room has no valid candidate, try moving
   the other endpoint.
8. Repeat deterministically until stable or max passes.

Important
---------
Existing bbox overlaps are allowed because the V2.1
representation uses room bounding boxes and such overlaps
already occur in refined layouts.

The enforcement stage prevents NEW overlap pairs relative
to its input geometry.
"""

import math
import numpy as np
import torch


TARGET_GAP = 0.019
HARD_THRESHOLD = 0.0200001
OVERLAP_EPS = 1e-8
SIDE_SAMPLES = 41
MAX_PASSES = 10


# ============================================================
# BASIC GEOMETRY
# ============================================================

def _rect(layout, slot):

    return {
        "cx": float(layout[0, slot, 0]),
        "cy": float(layout[0, slot, 1]),
        "w": float(layout[0, slot, 2]),
        "h": float(layout[0, slot, 3]),
    }


def _bounds(room):

    return (
        room["cx"] - room["w"] / 2.0,
        room["cy"] - room["h"] / 2.0,
        room["cx"] + room["w"] / 2.0,
        room["cy"] + room["h"] / 2.0,
    )


def _gap(a, b):

    ax1, ay1, ax2, ay2 = _bounds(a)
    bx1, by1, bx2, by2 = _bounds(b)

    dx = max(
        bx1 - ax2,
        ax1 - bx2,
        0.0,
    )

    dy = max(
        by1 - ay2,
        ay1 - by2,
        0.0,
    )

    return math.hypot(
        dx,
        dy,
    )


def _overlap(a, b):

    ax1, ay1, ax2, ay2 = _bounds(a)
    bx1, by1, bx2, by2 = _bounds(b)

    overlap_x = max(
        0.0,
        min(ax2, bx2)
        -
        max(ax1, bx1),
    )

    overlap_y = max(
        0.0,
        min(ay2, by2)
        -
        max(ay1, by1),
    )

    return (
        overlap_x
        *
        overlap_y
    )


def _inside_plot(room):

    x1, y1, x2, y2 = _bounds(
        room
    )

    return (
        x1 >= -1e-9
        and
        y1 >= -1e-9
        and
        x2 <= 1.0 + 1e-9
        and
        y2 <= 1.0 + 1e-9
    )


# ============================================================
# EXISTING OVERLAPS
# ============================================================

def _existing_overlap_slots(
    reference_layout,
    moving_slot,
    active_count,
):

    moving = _rect(
        reference_layout,
        moving_slot,
    )

    overlaps = set()


    for slot in range(
        active_count
    ):

        if slot == moving_slot:
            continue


        other = _rect(
            reference_layout,
            slot,
        )


        if (
            _overlap(
                moving,
                other,
            )
            >
            OVERLAP_EPS
        ):

            overlaps.add(
                slot
            )


    return overlaps


# ============================================================
# CANDIDATE GENERATION
# ============================================================

def _generate_side_candidates(
    moving,
    target,
):

    candidates = []


    tx1, ty1, tx2, ty2 = (
        _bounds(
            target
        )
    )


    moving_w = moving["w"]
    moving_h = moving["h"]


    # --------------------------------------------------------
    # LEFT / RIGHT
    # --------------------------------------------------------

    y_min = (
        ty1
        -
        moving_h / 2.0
    )

    y_max = (
        ty2
        +
        moving_h / 2.0
    )


    y_values = np.linspace(
        y_min,
        y_max,
        SIDE_SAMPLES,
    )


    left_cx = (
        tx1
        -
        TARGET_GAP
        -
        moving_w / 2.0
    )


    right_cx = (
        tx2
        +
        TARGET_GAP
        +
        moving_w / 2.0
    )


    for cy in y_values:

        candidates.append({
            "cx": float(left_cx),
            "cy": float(cy),
            "w": moving_w,
            "h": moving_h,
            "side": "left",
        })


        candidates.append({
            "cx": float(right_cx),
            "cy": float(cy),
            "w": moving_w,
            "h": moving_h,
            "side": "right",
        })


    # --------------------------------------------------------
    # TOP / BOTTOM
    # --------------------------------------------------------

    x_min = (
        tx1
        -
        moving_w / 2.0
    )

    x_max = (
        tx2
        +
        moving_w / 2.0
    )


    x_values = np.linspace(
        x_min,
        x_max,
        SIDE_SAMPLES,
    )


    top_cy = (
        ty1
        -
        TARGET_GAP
        -
        moving_h / 2.0
    )


    bottom_cy = (
        ty2
        +
        TARGET_GAP
        +
        moving_h / 2.0
    )


    for cx in x_values:

        candidates.append({
            "cx": float(cx),
            "cy": float(top_cy),
            "w": moving_w,
            "h": moving_h,
            "side": "top",
        })


        candidates.append({
            "cx": float(cx),
            "cy": float(bottom_cy),
            "w": moving_w,
            "h": moving_h,
            "side": "bottom",
        })


    return candidates


# ============================================================
# COLLISION-AWARE MOVE
# ============================================================

def _collision_aware_move(
    current_layout,
    reference_layout,
    moving_slot,
    target_slot,
    active_count,
):

    moving = _rect(
        current_layout,
        moving_slot,
    )

    target = _rect(
        current_layout,
        target_slot,
    )


    old_gap = _gap(
        moving,
        target,
    )


    if old_gap <= HARD_THRESHOLD:

        return {
            "success": True,
            "changed": False,
            "old_gap": old_gap,
            "new_gap": old_gap,
            "dx": 0.0,
            "dy": 0.0,
            "distance": 0.0,
            "side": None,
            "candidates_checked": 0,
            "valid_candidates": 0,
        }


    allowed_existing_overlaps = (
        _existing_overlap_slots(
            reference_layout,
            moving_slot,
            active_count,
        )
    )


    candidates = (
        _generate_side_candidates(
            moving,
            target,
        )
    )


    valid = []


    side_priority = {
        "left": 0,
        "right": 1,
        "top": 2,
        "bottom": 3,
    }


    for candidate in candidates:

        if not _inside_plot(
            candidate
        ):
            continue


        gap_to_target = _gap(
            candidate,
            target,
        )


        if (
            gap_to_target
            >
            HARD_THRESHOLD
        ):
            continue


        creates_new_overlap = False
        total_overlap = 0.0


        for slot in range(
            active_count
        ):

            if (
                slot == moving_slot
                or
                slot == target_slot
            ):
                continue


            other = _rect(
                current_layout,
                slot,
            )


            overlap = _overlap(
                candidate,
                other,
            )


            if (
                overlap
                >
                OVERLAP_EPS
            ):

                total_overlap += overlap


                if (
                    slot
                    not in
                    allowed_existing_overlaps
                ):

                    creates_new_overlap = True
                    break


        if creates_new_overlap:
            continue


        dx = (
            candidate["cx"]
            -
            moving["cx"]
        )

        dy = (
            candidate["cy"]
            -
            moving["cy"]
        )


        movement = math.hypot(
            dx,
            dy,
        )


        valid.append(
            (
                movement,
                total_overlap,
                side_priority[
                    candidate["side"]
                ],
                candidate["cy"],
                candidate["cx"],
                candidate,
                gap_to_target,
            )
        )


    if not valid:

        return {
            "success": False,
            "changed": False,
            "old_gap": old_gap,
            "new_gap": old_gap,
            "dx": 0.0,
            "dy": 0.0,
            "distance": 0.0,
            "side": None,
            "candidates_checked":
                len(candidates),
            "valid_candidates": 0,
        }


    valid.sort(
        key=lambda item: (
            item[0],
            item[1],
            item[2],
            item[3],
            item[4],
        )
    )


    (
        movement,
        _,
        _,
        _,
        _,
        best,
        best_gap,
    ) = valid[0]


    old_cx = moving["cx"]
    old_cy = moving["cy"]


    current_layout[
        0,
        moving_slot,
        0
    ] = best["cx"]


    current_layout[
        0,
        moving_slot,
        1
    ] = best["cy"]


    return {
        "success": True,
        "changed": True,
        "old_gap": old_gap,
        "new_gap": best_gap,
        "dx":
            best["cx"]
            -
            old_cx,
        "dy":
            best["cy"]
            -
            old_cy,
        "distance":
            movement,
        "side":
            best["side"],
        "candidates_checked":
            len(candidates),
        "valid_candidates":
            len(valid),
    }


# ============================================================
# FINAL HARD-RELATIONSHIP AUDIT
# ============================================================

def _audit_hard_relationships(
    layout,
    hard_relations,
    room_id_to_slot,
):

    failures = []
    records = []


    for rel in hard_relations:

        room_a = rel["room_a"]
        room_b = rel["room_b"]


        slot_a = (
            room_id_to_slot[
                room_a
            ]
        )

        slot_b = (
            room_id_to_slot[
                room_b
            ]
        )


        gap = _gap(
            _rect(
                layout,
                slot_a,
            ),
            _rect(
                layout,
                slot_b,
            ),
        )


        record = {
            "room_a":
                room_a,
            "relation":
                rel["relation"],
            "room_b":
                room_b,
            "gap":
                gap,
            "satisfied":
                gap
                <=
                HARD_THRESHOLD,
        }


        records.append(
            record
        )


        if not record[
            "satisfied"
        ]:

            failures.append(
                record
            )


    return (
        records,
        failures,
    )


# ============================================================
# PUBLIC API
# ============================================================

def enforce_hard_relationships(
    final_layout,
    house_spec,
    slot_to_room,
):

    """
    Enforce explicit ACCESS and CONNECTED relationships.

    Parameters
    ----------
    final_layout:
        torch.Tensor with shape [1, max_rooms, 14].

    house_spec:
        Structured house specification containing a
        ``relationships`` list.

    slot_to_room:
        Mapping:
            slot -> {"id": ..., "type": ...}

    Returns
    -------
    dict containing:

        final_geometry
        moves
        relationship_records
        hard_failures
        success
    """


    if not torch.is_tensor(
        final_layout
    ):

        raise TypeError(
            "final_layout must be a torch.Tensor"
        )


    if final_layout.ndim != 3:

        raise ValueError(
            "final_layout must have shape "
            "[1, max_rooms, dim]"
        )


    if final_layout.shape[0] != 1:

        raise ValueError(
            "V1 currently supports batch size 1."
        )


    if final_layout.shape[-1] < 14:

        raise ValueError(
            "Expected room-vector dimension >= 14."
        )


    if not isinstance(
        house_spec,
        dict
    ):

        raise TypeError(
            "house_spec must be a dictionary."
        )


    if not isinstance(
        slot_to_room,
        dict
    ):

        raise TypeError(
            "slot_to_room must be a dictionary."
        )


    active_count = len(
        slot_to_room
    )


    if active_count == 0:

        raise ValueError(
            "No active rooms supplied."
        )


    reference = (
        final_layout
        .detach()
        .cpu()
        .clone()
    )


    repaired = (
        reference.clone()
    )


    room_id_to_slot = {}


    for slot, info in (
        slot_to_room.items()
    ):

        room_id = info[
            "id"
        ]


        if room_id in room_id_to_slot:

            raise ValueError(
                f"Duplicate room id: {room_id}"
            )


        room_id_to_slot[
            room_id
        ] = slot


    hard_relations = []


    for rel in house_spec.get(
        "relationships",
        []
    ):

        relation = (
            str(
                rel.get(
                    "relation",
                    ""
                )
            )
            .strip()
            .lower()
        )


        if relation not in {
            "access",
            "connected",
        }:
            continue


        room_a = rel.get(
            "room_a"
        )

        room_b = rel.get(
            "room_b"
        )


        if (
            room_a
            not in
            room_id_to_slot
        ):

            raise ValueError(
                f"Unknown room_a in hard "
                f"relationship: {room_a}"
            )


        if (
            room_b
            not in
            room_id_to_slot
        ):

            raise ValueError(
                f"Unknown room_b in hard "
                f"relationship: {room_b}"
            )


        hard_relations.append({
            "room_a":
                room_a,
            "relation":
                relation,
            "room_b":
                room_b,
        })


    moves = []


    # --------------------------------------------------------
    # Nothing to enforce.
    # --------------------------------------------------------

    if not hard_relations:

        return {
            "final_geometry":
                repaired,
            "moves":
                [],
            "relationship_records":
                [],
            "hard_failures":
                [],
            "success":
                True,
        }


    # --------------------------------------------------------
    # Iterative deterministic repair.
    # --------------------------------------------------------

    for pass_index in range(
        MAX_PASSES
    ):

        changed_this_pass = False


        for rel in hard_relations:

            room_a = rel[
                "room_a"
            ]

            room_b = rel[
                "room_b"
            ]


            slot_a = (
                room_id_to_slot[
                    room_a
                ]
            )

            slot_b = (
                room_id_to_slot[
                    room_b
                ]
            )


            rect_a = _rect(
                repaired,
                slot_a,
            )

            rect_b = _rect(
                repaired,
                slot_b,
            )


            current_gap = _gap(
                rect_a,
                rect_b,
            )


            if (
                current_gap
                <=
                HARD_THRESHOLD
            ):
                continue


            area_a = (
                rect_a["w"]
                *
                rect_a["h"]
            )

            area_b = (
                rect_b["w"]
                *
                rect_b["h"]
            )


            # Prefer moving smaller endpoint.
            if area_a < area_b:

                attempts = [
                    (
                        slot_a,
                        slot_b,
                        room_a,
                        room_b,
                    ),
                    (
                        slot_b,
                        slot_a,
                        room_b,
                        room_a,
                    ),
                ]

            else:

                attempts = [
                    (
                        slot_b,
                        slot_a,
                        room_b,
                        room_a,
                    ),
                    (
                        slot_a,
                        slot_b,
                        room_a,
                        room_b,
                    ),
                ]


            chosen = None


            for (
                moving_slot,
                target_slot,
                moving_room,
                target_room,
            ) in attempts:

                trial = (
                    repaired.clone()
                )


                result = (
                    _collision_aware_move(
                        current_layout=
                            trial,
                        reference_layout=
                            reference,
                        moving_slot=
                            moving_slot,
                        target_slot=
                            target_slot,
                        active_count=
                            active_count,
                    )
                )


                if result[
                    "success"
                ]:

                    repaired = trial


                    chosen = {
                        **result,
                        "pass":
                            pass_index + 1,
                        "relation":
                            rel[
                                "relation"
                            ],
                        "moving_room":
                            moving_room,
                        "target_room":
                            target_room,
                    }


                    break


            if (
                chosen is not None
                and
                chosen["changed"]
            ):

                moves.append(
                    chosen
                )

                changed_this_pass = True


        if not changed_this_pass:
            break


    # --------------------------------------------------------
    # Final audit.
    # --------------------------------------------------------

    (
        relationship_records,
        hard_failures,
    ) = _audit_hard_relationships(
        repaired,
        hard_relations,
        room_id_to_slot,
    )


    return {
        "final_geometry":
            repaired,
        "moves":
            moves,
        "relationship_records":
            relationship_records,
        "hard_failures":
            hard_failures,
        "success":
            len(
                hard_failures
            )
            ==
            0,
    }

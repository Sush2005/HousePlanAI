from __future__ import annotations

import math

import torch


EPS = 1e-8


# ============================================================
# BASIC HELPERS
# ============================================================

def _room_map(slot_to_room):
    result = {}

    for slot, room in slot_to_room.items():

        if not isinstance(room, dict):
            continue

        room_id = room.get("id")

        if room_id is None:
            continue

        result[room_id] = {
            **room,
            "slot": int(slot),
        }

    return result


def _bounds(layout, slot):
    cx = float(layout[slot, 0])
    cy = float(layout[slot, 1])

    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    return {
        "cx": cx,
        "cy": cy,
        "w": w,
        "h": h,

        "left": cx - w / 2.0,
        "right": cx + w / 2.0,

        "top": cy - h / 2.0,
        "bottom": cy + h / 2.0,
    }


def _overlap_area(a, b):
    overlap_x = max(
        0.0,
        min(
            a["right"],
            b["right"],
        )
        -
        max(
            a["left"],
            b["left"],
        ),
    )

    overlap_y = max(
        0.0,
        min(
            a["bottom"],
            b["bottom"],
        )
        -
        max(
            a["top"],
            b["top"],
        ),
    )

    return (
        overlap_x
        * overlap_y
    )


def _shared_wall(
    a,
    b,
    tolerance=1e-4,
):
    vertical_touch = (
        abs(
            a["right"]
            - b["left"]
        )
        <= tolerance
        or
        abs(
            b["right"]
            - a["left"]
        )
        <= tolerance
    )

    vertical_overlap = (
        min(
            a["bottom"],
            b["bottom"],
        )
        -
        max(
            a["top"],
            b["top"],
        )
    )

    if (
        vertical_touch
        and
        vertical_overlap > tolerance
    ):
        return True

    horizontal_touch = (
        abs(
            a["bottom"]
            - b["top"]
        )
        <= tolerance
        or
        abs(
            b["bottom"]
            - a["top"]
        )
        <= tolerance
    )

    horizontal_overlap = (
        min(
            a["right"],
            b["right"],
        )
        -
        max(
            a["left"],
            b["left"],
        )
    )

    if (
        horizontal_touch
        and
        horizontal_overlap > tolerance
    ):
        return True

    return False


def _edge_gap(a, b):
    dx = max(
        a["left"] - b["right"],
        b["left"] - a["right"],
        0.0,
    )

    dy = max(
        a["top"] - b["bottom"],
        b["top"] - a["bottom"],
        0.0,
    )

    return math.sqrt(
        dx * dx
        +
        dy * dy
    )


def _inside_plot(
    box,
    margin=0.01,
):
    return (
        box["left"]
        >= margin - EPS
        and
        box["right"]
        <= 1.0 - margin + EPS
        and
        box["top"]
        >= margin - EPS
        and
        box["bottom"]
        <= 1.0 - margin + EPS
    )


def _collision(
    layout,
    room_map,
    active_ids,
    moving_id,
):
    moving_slot = (
        room_map[
            moving_id
        ]["slot"]
    )

    moving_box = _bounds(
        layout,
        moving_slot,
    )

    for other_id in active_ids:

        if other_id == moving_id:
            continue

        other_slot = (
            room_map[
                other_id
            ]["slot"]
        )

        other_box = _bounds(
            layout,
            other_slot,
        )

        if (
            _overlap_area(
                moving_box,
                other_box,
            )
            > EPS
        ):
            return True

    return False


# ============================================================
# CANDIDATE POSITIONS
# ============================================================

def _candidate_positions(
    moving_box,
    anchor_box,
    relation,
):
    """
    Generate candidate centers around an anchor.

    For access / connected:
        exact shared-wall contact.

    For near:
        shared-wall candidates are preferred first because
        touching is also a valid form of "near".

        Small-gap candidates are included as fallbacks.
    """

    w = moving_box["w"]
    h = moving_box["h"]

    candidates = []

    # ========================================================
    # EXACT SHARED-WALL CANDIDATES
    # ========================================================

    # LEFT
    candidates.append({
        "side": "left",
        "cx":
            anchor_box["left"]
            - w / 2.0,
        "cy":
            anchor_box["cy"],
        "gap": 0.0,
    })

    # RIGHT
    candidates.append({
        "side": "right",
        "cx":
            anchor_box["right"]
            + w / 2.0,
        "cy":
            anchor_box["cy"],
        "gap": 0.0,
    })

    # TOP
    candidates.append({
        "side": "top",
        "cx":
            anchor_box["cx"],
        "cy":
            anchor_box["top"]
            - h / 2.0,
        "gap": 0.0,
    })

    # BOTTOM
    candidates.append({
        "side": "bottom",
        "cx":
            anchor_box["cx"],
        "cy":
            anchor_box["bottom"]
            + h / 2.0,
        "gap": 0.0,
    })

    # ========================================================
    # CORNER-ALIGNED SHARED-WALL CANDIDATES
    # ========================================================

    vertical_targets = [
        anchor_box["top"]
        + h / 2.0,

        anchor_box["bottom"]
        - h / 2.0,
    ]

    for target_cy in vertical_targets:

        candidates.append({
            "side": "left",
            "cx":
                anchor_box["left"]
                - w / 2.0,
            "cy":
                target_cy,
            "gap": 0.0,
        })

        candidates.append({
            "side": "right",
            "cx":
                anchor_box["right"]
                + w / 2.0,
            "cy":
                target_cy,
            "gap": 0.0,
        })

    horizontal_targets = [
        anchor_box["left"]
        + w / 2.0,

        anchor_box["right"]
        - w / 2.0,
    ]

    for target_cx in horizontal_targets:

        candidates.append({
            "side": "top",
            "cx":
                target_cx,
            "cy":
                anchor_box["top"]
                - h / 2.0,
            "gap": 0.0,
        })

        candidates.append({
            "side": "bottom",
            "cx":
                target_cx,
            "cy":
                anchor_box["bottom"]
                + h / 2.0,
            "gap": 0.0,
        })

    # ========================================================
    # NEAR RELATION FALLBACKS
    # ========================================================

    if relation == "near":

        near_gaps = [
            0.02,
            0.04,
            0.06,
            0.08,
            0.10,
        ]

        for gap in near_gaps:

            candidates.append({
                "side": "left_near",
                "cx":
                    anchor_box["left"]
                    - gap
                    - w / 2.0,
                "cy":
                    anchor_box["cy"],
                "gap":
                    gap,
            })

            candidates.append({
                "side": "right_near",
                "cx":
                    anchor_box["right"]
                    + gap
                    + w / 2.0,
                "cy":
                    anchor_box["cy"],
                "gap":
                    gap,
            })

            candidates.append({
                "side": "top_near",
                "cx":
                    anchor_box["cx"],
                "cy":
                    anchor_box["top"]
                    - gap
                    - h / 2.0,
                "gap":
                    gap,
            })

            candidates.append({
                "side": "bottom_near",
                "cx":
                    anchor_box["cx"],
                "cy":
                    anchor_box["bottom"]
                    + gap
                    + h / 2.0,
                "gap":
                    gap,
            })

    return candidates


# ============================================================
# RELATION VALIDATION
# ============================================================

def _relationship_satisfied(
    box_a,
    box_b,
    relation,
    near_threshold,
):
    if relation in {
        "access",
        "connected",
    }:
        return _shared_wall(
            box_a,
            box_b,
        )

    if relation == "near":
        return (
            _edge_gap(
                box_a,
                box_b,
            )
            <= near_threshold
        )

    return True


# ============================================================
# TRY PLACING ONE ROOM AROUND ANCHOR
# ============================================================

def _place_room_near_anchor(
    layout,
    room_map,
    active_ids,
    moving_id,
    anchor_id,
    relation,
    near_threshold=0.12,
):
    moving_slot = (
        room_map[
            moving_id
        ]["slot"]
    )

    anchor_slot = (
        room_map[
            anchor_id
        ]["slot"]
    )

    moving_box = _bounds(
        layout,
        moving_slot,
    )

    anchor_box = _bounds(
        layout,
        anchor_slot,
    )

    old_cx = float(
        layout[
            moving_slot,
            0
        ]
    )

    old_cy = float(
        layout[
            moving_slot,
            1
        ]
    )

    candidates = (
        _candidate_positions(
            moving_box,
            anchor_box,
            relation,
        )
    )

    valid_candidates = []

    for candidate in candidates:

        cx = float(
            candidate["cx"]
        )

        cy = float(
            candidate["cy"]
        )

        layout[
            moving_slot,
            0
        ] = cx

        layout[
            moving_slot,
            1
        ] = cy

        new_box = _bounds(
            layout,
            moving_slot,
        )

        if not _inside_plot(
            new_box,
            margin=0.01,
        ):
            continue

        if _collision(
            layout,
            room_map,
            active_ids,
            moving_id,
        ):
            continue

        anchor_box_now = _bounds(
            layout,
            anchor_slot,
        )

        if not _relationship_satisfied(
            new_box,
            anchor_box_now,
            relation,
            near_threshold,
        ):
            continue

        movement = (
            abs(
                cx - old_cx
            )
            +
            abs(
                cy - old_cy
            )
        )

        # Exact contact is preferred for near because it helps
        # whole-house connectivity later.
        shared = _shared_wall(
            new_box,
            anchor_box_now,
        )

        valid_candidates.append({
            **candidate,

            "cx":
                cx,

            "cy":
                cy,

            "movement":
                movement,

            "shared_wall":
                shared,
        })

    # Restore before choosing final candidate.
    layout[
        moving_slot,
        0
    ] = old_cx

    layout[
        moving_slot,
        1
    ] = old_cy

    if not valid_candidates:

        return {
            "success":
                False,

            "reason":
                "no collision-free semantic "
                "relationship placement found",
        }

    # For near:
    # shared wall first, then smallest movement.
    #
    # For access/connected:
    # every valid candidate already shares a wall.

    valid_candidates.sort(
        key=lambda item: (
            0
            if item[
                "shared_wall"
            ]
            else 1,

            item[
                "movement"
            ],
        )
    )

    best = (
        valid_candidates[0]
    )

    layout[
        moving_slot,
        0
    ] = best["cx"]

    layout[
        moving_slot,
        1
    ] = best["cy"]

    return {
        "success":
            True,

        "old_cx":
            old_cx,

        "old_cy":
            old_cy,

        "new_cx":
            best["cx"],

        "new_cy":
            best["cy"],

        "side":
            best["side"],

        "gap":
            best["gap"],

        "movement":
            best["movement"],

        "shared_wall":
            best[
                "shared_wall"
            ],
    }


# ============================================================
# PUBLIC FUNCTION
# ============================================================

def enforce_semantic_relationship_placement_v1(
    final_geometry,
    room_mask,
    complete_spec,
    slot_to_room,
    near_threshold=0.12,
):
    """
    Enforce explicit semantic relationships before
    whole-house connectivity repair.

    Handles:

        near
        access
        connected

    Main purpose:
    keep user-requested room pairs spatially meaningful
    before the connectivity stage.

    The function does not modify:

        width
        height
        orientation
        room type

    It only changes room centers when required.
    """

    # ========================================================
    # INPUT VALIDATION
    # ========================================================

    if final_geometry.ndim != 3:

        raise ValueError(
            "final_geometry must have "
            "shape [B, N, 14]"
        )

    if final_geometry.shape[0] != 1:

        raise ValueError(
            "V1 currently supports "
            "batch size 1"
        )

    if room_mask.ndim != 2:

        raise ValueError(
            "room_mask must have "
            "shape [B, N]"
        )

    if room_mask.shape[0] != 1:

        raise ValueError(
            "V1 currently supports "
            "room_mask batch size 1"
        )

    repaired = (
        final_geometry.clone()
    )

    layout = repaired[0]

    room_map = (
        _room_map(
            slot_to_room
        )
    )

    # ========================================================
    # ACTIVE IDS
    # ========================================================

    active_ids = []

    for (
        room_id,
        info,
    ) in room_map.items():

        slot = info["slot"]

        if bool(
            room_mask[
                0,
                slot
            ]
        ):
            active_ids.append(
                room_id
            )

    # ========================================================
    # RELATIONSHIPS
    # ========================================================

    relationships = (
        complete_spec.get(
            "relationships",
            []
        )
    )

    records = []
    failures = []
    checks = []

    for relation_record in relationships:

        relation = (
            relation_record.get(
                "relation"
            )
        )

        room_a = (
            relation_record.get(
                "room_a"
            )
        )

        room_b = (
            relation_record.get(
                "room_b"
            )
        )

        # central is handled by the semantic planner/audit.
        if relation == "central":
            continue

        if relation not in {
            "near",
            "access",
            "connected",
        }:
            continue

        if (
            room_a is None
            or
            room_b is None
        ):
            continue

        if (
            room_a not in active_ids
            or
            room_b not in active_ids
        ):
            continue

        slot_a = (
            room_map[
                room_a
            ]["slot"]
        )

        slot_b = (
            room_map[
                room_b
            ]["slot"]
        )

        box_a = _bounds(
            layout,
            slot_a,
        )

        box_b = _bounds(
            layout,
            slot_b,
        )

        already_satisfied = (
            _relationship_satisfied(
                box_a,
                box_b,
                relation,
                near_threshold,
            )
        )

        # ----------------------------------------------------
        # If already valid, preserve the current geometry.
        # ----------------------------------------------------

        if already_satisfied:

            checks.append({
                "room_a":
                    room_a,

                "room_b":
                    room_b,

                "relation":
                    relation,

                "already_satisfied":
                    True,

                "passed":
                    True,

                "edge_gap":
                    _edge_gap(
                        box_a,
                        box_b,
                    ),

                "shared_wall":
                    _shared_wall(
                        box_a,
                        box_b,
                    ),
            })

            continue

        # ----------------------------------------------------
        # Decide which room should move.
        #
        # Prefer moving room_b around room_a.
        #
        # This is useful for:
        #
        # dining -> kitchen
        # master -> bathroom
        # living -> balcony
        # ----------------------------------------------------

        moving_id = room_b
        anchor_id = room_a

        placement = (
            _place_room_near_anchor(
                layout=
                    layout,

                room_map=
                    room_map,

                active_ids=
                    active_ids,

                moving_id=
                    moving_id,

                anchor_id=
                    anchor_id,

                relation=
                    relation,

                near_threshold=
                    near_threshold,
            )
        )

        # ----------------------------------------------------
        # If moving B around A fails, try moving A around B.
        # ----------------------------------------------------

        if not placement[
            "success"
        ]:

            placement = (
                _place_room_near_anchor(
                    layout=
                        layout,

                    room_map=
                        room_map,

                    active_ids=
                        active_ids,

                    moving_id=
                        room_a,

                    anchor_id=
                        room_b,

                    relation=
                        relation,

                    near_threshold=
                        near_threshold,
                )
            )

            if placement[
                "success"
            ]:
                moving_id = room_a
                anchor_id = room_b

        # ----------------------------------------------------
        # Placement failure
        # ----------------------------------------------------

        if not placement[
            "success"
        ]:

            failures.append({
                "room_a":
                    room_a,

                "room_b":
                    room_b,

                "relation":
                    relation,

                "reason":
                    placement[
                        "reason"
                    ],
            })

            checks.append({
                "room_a":
                    room_a,

                "room_b":
                    room_b,

                "relation":
                    relation,

                "already_satisfied":
                    False,

                "passed":
                    False,
            })

            continue

        records.append({
            "rule":
                "semantic_relationship",

            "relation":
                relation,

            "room_a":
                room_a,

            "room_b":
                room_b,

            "moving_room":
                moving_id,

            "anchor_room":
                anchor_id,

            "side":
                placement[
                    "side"
                ],

            "old_cx":
                placement[
                    "old_cx"
                ],

            "old_cy":
                placement[
                    "old_cy"
                ],

            "new_cx":
                placement[
                    "new_cx"
                ],

            "new_cy":
                placement[
                    "new_cy"
                ],

            "gap":
                placement[
                    "gap"
                ],

            "shared_wall":
                placement[
                    "shared_wall"
                ],

            "movement":
                placement[
                    "movement"
                ],
        })

        # ----------------------------------------------------
        # Final relationship verification
        # ----------------------------------------------------

        box_a = _bounds(
            layout,
            slot_a,
        )

        box_b = _bounds(
            layout,
            slot_b,
        )

        passed = (
            _relationship_satisfied(
                box_a,
                box_b,
                relation,
                near_threshold,
            )
        )

        checks.append({
            "room_a":
                room_a,

            "room_b":
                room_b,

            "relation":
                relation,

            "already_satisfied":
                False,

            "passed":
                passed,

            "edge_gap":
                _edge_gap(
                    box_a,
                    box_b,
                ),

            "shared_wall":
                _shared_wall(
                    box_a,
                    box_b,
                ),
        })

        if not passed:

            failures.append({
                "room_a":
                    room_a,

                "room_b":
                    room_b,

                "relation":
                    relation,

                "reason":
                    "relationship failed after placement",
            })

    # ========================================================
    # FINAL SUCCESS
    # ========================================================

    success = (
        len(
            failures
        )
        == 0
    )

    return {
        "final_geometry":
            repaired,

        "success":
            success,

        "records":
            records,

        "checks":
            checks,

        "failures":
            failures,
    }
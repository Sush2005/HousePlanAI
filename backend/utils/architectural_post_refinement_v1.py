from __future__ import annotations

from copy import deepcopy
import torch


EPS = 1e-8


# ============================================================
# BASIC GEOMETRY
# ============================================================

def _slot_map(slot_to_room):
    """
    Returns:
        room_id -> {
            ...room metadata...,
            "slot": int
        }
    """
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
        "left": cx - w / 2,
        "right": cx + w / 2,
        "top": cy - h / 2,
        "bottom": cy + h / 2,
    }


def _clamp(layout, slot, margin=0.01):
    w = float(layout[slot, 2])
    h = float(layout[slot, 3])

    min_x = margin + w / 2
    max_x = 1.0 - margin - w / 2

    min_y = margin + h / 2
    max_y = 1.0 - margin - h / 2

    layout[slot, 0] = max(
        min_x,
        min(max_x, float(layout[slot, 0]))
    )

    layout[slot, 1] = max(
        min_y,
        min(max_y, float(layout[slot, 1]))
    )


def _overlap_amount(a, b):
    ox = max(
        0.0,
        min(a["right"], b["right"])
        - max(a["left"], b["left"])
    )

    oy = max(
        0.0,
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"])
    )

    return ox, oy, ox * oy


def _shared_wall(a, b, tol=1e-5):
    vertical = (
        abs(a["right"] - b["left"]) <= tol
        or abs(b["right"] - a["left"]) <= tol
    )

    vertical_overlap = (
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"])
    )

    horizontal = (
        abs(a["bottom"] - b["top"]) <= tol
        or abs(b["bottom"] - a["top"]) <= tol
    )

    horizontal_overlap = (
        min(a["right"], b["right"])
        - max(a["left"], b["left"])
    )

    return (
        vertical and vertical_overlap > tol
    ) or (
        horizontal and horizontal_overlap > tol
    )


def _find_slots(room_map, room_type):
    return [
        info["slot"]
        for info in room_map.values()
        if info.get("type") == room_type
    ]


def _room_id_from_slot(room_map, slot):
    for room_id, info in room_map.items():
        if info["slot"] == slot:
            return room_id

    return None


# ============================================================
# COLLISION TEST
# ============================================================

def _has_collision(
    layout,
    slot,
    active_slots,
    ignore_slots=None,
    tolerance=1e-7,
):
    if ignore_slots is None:
        ignore_slots = set()

    candidate = _bounds(layout, slot)

    for other in active_slots:
        if other == slot:
            continue

        if other in ignore_slots:
            continue

        other_box = _bounds(
            layout,
            other
        )

        _, _, area = _overlap_amount(
            candidate,
            other_box
        )

        if area > tolerance:
            return True

    return False


# ============================================================
# EXACT SHARED-WALL PLACEMENT
# ============================================================

def _candidate_positions(
    layout,
    child_slot,
    parent_slot,
    preferred_sides,
):
    """
    Generates exact shared-wall positions around parent.
    """

    parent = _bounds(
        layout,
        parent_slot
    )

    cw = float(
        layout[child_slot, 2]
    )

    ch = float(
        layout[child_slot, 3]
    )

    candidates = []

    for side in preferred_sides:

        if side == "left":
            cx = parent["left"] - cw / 2

            ys = [
                parent["cy"],
                parent["top"] + ch / 2,
                parent["bottom"] - ch / 2,
            ]

            for cy in ys:
                candidates.append(
                    ("left", cx, cy)
                )

        elif side == "right":
            cx = parent["right"] + cw / 2

            ys = [
                parent["cy"],
                parent["top"] + ch / 2,
                parent["bottom"] - ch / 2,
            ]

            for cy in ys:
                candidates.append(
                    ("right", cx, cy)
                )

        elif side == "top":
            cy = parent["top"] - ch / 2

            xs = [
                parent["cx"],
                parent["left"] + cw / 2,
                parent["right"] - cw / 2,
            ]

            for cx in xs:
                candidates.append(
                    ("top", cx, cy)
                )

        elif side == "bottom":
            cy = parent["bottom"] + ch / 2

            xs = [
                parent["cx"],
                parent["left"] + cw / 2,
                parent["right"] - cw / 2,
            ]

            for cx in xs:
                candidates.append(
                    ("bottom", cx, cy)
                )

    return candidates


def _place_shared_wall(
    layout,
    child_slot,
    parent_slot,
    active_slots,
    preferred_sides,
    ignore_slots=None,
):
    """
    Place child beside parent with zero white gap.

    Returns selected side or None.
    """

    if ignore_slots is None:
        ignore_slots = set()

    old_x = float(
        layout[child_slot, 0]
    )

    old_y = float(
        layout[child_slot, 1]
    )

    candidates = _candidate_positions(
        layout,
        child_slot,
        parent_slot,
        preferred_sides,
    )

    valid = []

    for side, cx, cy in candidates:

        layout[child_slot, 0] = cx
        layout[child_slot, 1] = cy

        _clamp(
            layout,
            child_slot,
            margin=0.01
        )

        child = _bounds(
            layout,
            child_slot
        )

        parent = _bounds(
            layout,
            parent_slot
        )

        # Clamping may destroy exact contact.
        if not _shared_wall(
            child,
            parent,
            tol=1e-5
        ):
            continue

        if _has_collision(
            layout,
            child_slot,
            active_slots,
            ignore_slots={
                *ignore_slots,
                parent_slot,
            },
        ):
            continue

        movement = (
            abs(float(layout[child_slot, 0]) - old_x)
            + abs(float(layout[child_slot, 1]) - old_y)
        )

        valid.append(
            (
                movement,
                side,
                float(layout[child_slot, 0]),
                float(layout[child_slot, 1]),
            )
        )

    # restore before choosing
    layout[child_slot, 0] = old_x
    layout[child_slot, 1] = old_y

    if not valid:
        return None

    valid.sort(
        key=lambda item: item[0]
    )

    _, side, cx, cy = valid[0]

    layout[child_slot, 0] = cx
    layout[child_slot, 1] = cy

    return side


# ============================================================
# KITCHEN PROTECTION
# ============================================================

def _repair_kitchen_bathroom_overlap(
    layout,
    kitchen_slot,
    bathroom_slot,
    active_slots,
):
    """
    Bathroom is moved away from Kitchen.

    We never solve this by placing Bathroom inside Kitchen.
    """

    kitchen = _bounds(
        layout,
        kitchen_slot
    )

    bathroom = _bounds(
        layout,
        bathroom_slot
    )

    _, _, area = _overlap_amount(
        kitchen,
        bathroom
    )

    if area <= EPS:
        return False

    bw = bathroom["w"]
    bh = bathroom["h"]

    old_x = bathroom["cx"]
    old_y = bathroom["cy"]

    # Candidate positions around Kitchen.
    candidates = [
        (
            kitchen["right"] + bw / 2,
            bathroom["cy"],
        ),
        (
            kitchen["left"] - bw / 2,
            bathroom["cy"],
        ),
        (
            bathroom["cx"],
            kitchen["top"] - bh / 2,
        ),
        (
            bathroom["cx"],
            kitchen["bottom"] + bh / 2,
        ),
    ]

    best = None

    for cx, cy in candidates:

        layout[bathroom_slot, 0] = cx
        layout[bathroom_slot, 1] = cy

        _clamp(
            layout,
            bathroom_slot
        )

        new_kitchen = _bounds(
            layout,
            kitchen_slot
        )

        new_bathroom = _bounds(
            layout,
            bathroom_slot
        )

        _, _, new_area = _overlap_amount(
            new_kitchen,
            new_bathroom
        )

        if new_area > EPS:
            continue

        if _has_collision(
            layout,
            bathroom_slot,
            active_slots,
            ignore_slots={
                kitchen_slot,
            },
        ):
            continue

        movement = (
            abs(float(layout[bathroom_slot, 0]) - old_x)
            + abs(float(layout[bathroom_slot, 1]) - old_y)
        )

        if (
            best is None
            or movement < best[0]
        ):
            best = (
                movement,
                float(layout[bathroom_slot, 0]),
                float(layout[bathroom_slot, 1]),
            )

    layout[bathroom_slot, 0] = old_x
    layout[bathroom_slot, 1] = old_y

    if best is None:
        return False

    _, cx, cy = best

    layout[bathroom_slot, 0] = cx
    layout[bathroom_slot, 1] = cy

    return True


# ============================================================
# MAIN POST-REFINEMENT
# ============================================================

def enforce_architectural_post_refinement_v1(
    final_geometry,
    room_mask,
    complete_spec,
    slot_to_room,
):
    """
    Architectural correction after V2.1 + hard relationships.

    Main rules:
      1. stay inside plot
      2. Kitchen remains independent
      3. no Kitchen/Bathroom overlap
      4. attached bathrooms share wall with bedroom
      5. separate bathrooms remain separate
      6. balconies attach to requested room
      7. Dining shares wall with Living where possible
      8. Common rooms attach to Living where possible
      9. remove avoidable white gaps
      10. preserve w/h/orientation/type
    """

    corrected = final_geometry.clone()

    if corrected.ndim != 3:
        raise ValueError(
            "final_geometry must have shape [B, N, 14]"
        )

    if corrected.shape[0] != 1:
        raise ValueError(
            "V1 currently expects batch size 1"
        )

    layout = corrected[0]

    room_map = _slot_map(
        slot_to_room
    )

    active_slots = [
        slot
        for slot in range(layout.shape[0])
        if bool(room_mask[0, slot])
    ]

    records = []
    failures = []

    # --------------------------------------------------------
    # Initial containment
    # --------------------------------------------------------

    for slot in active_slots:
        _clamp(
            layout,
            slot,
            margin=0.01
        )

    living_slots = _find_slots(
        room_map,
        "LivingRoom"
    )

    if len(living_slots) != 1:
        raise ValueError(
            "Exactly one LivingRoom is required"
        )

    living_slot = living_slots[0]

    complete_rooms = {
        room["id"]: room
        for room in complete_spec["rooms"]
    }

    # --------------------------------------------------------
    # 1. Attached bathrooms
    # --------------------------------------------------------

    attached_bath_slots = set()

    for room_id, room in complete_rooms.items():

        if room.get("type") != "Bathroom":
            continue

        parent_id = room.get(
            "attached_to"
        )

        if not parent_id:
            continue

        bath_info = room_map.get(
            room_id
        )

        parent_info = room_map.get(
            parent_id
        )

        if (
            bath_info is None
            or parent_info is None
        ):
            failures.append({
                "rule":
                    "attached_bathroom",

                "room":
                    room_id,

                "reason":
                    "room not present in learned layout",
            })

            continue

        bath_slot = bath_info["slot"]
        parent_slot = parent_info["slot"]

        attached_bath_slots.add(
            bath_slot
        )

        side = _place_shared_wall(
            layout,
            bath_slot,
            parent_slot,
            active_slots,
            preferred_sides=[
                "bottom",
                "right",
                "left",
                "top",
            ],
        )

        if side is None:
            failures.append({
                "rule":
                    "attached_bathroom",

                "room":
                    room_id,

                "attached_to":
                    parent_id,

                "reason":
                    "no collision-free shared-wall placement",
            })

        else:
            records.append({
                "rule":
                    "attached_bathroom",

                "room":
                    room_id,

                "attached_to":
                    parent_id,

                "side":
                    side,
            })

    # --------------------------------------------------------
    # 2. Kitchen/Bathroom protection
    # --------------------------------------------------------

    kitchen_slots = _find_slots(
        room_map,
        "Kitchen"
    )

    bathroom_slots = _find_slots(
        room_map,
        "Bathroom"
    )

    for kitchen_slot in kitchen_slots:

        for bathroom_slot in bathroom_slots:

            kitchen = _bounds(
                layout,
                kitchen_slot
            )

            bathroom = _bounds(
                layout,
                bathroom_slot
            )

            _, _, area = _overlap_amount(
                kitchen,
                bathroom
            )

            if area <= EPS:
                continue

            repaired = (
                _repair_kitchen_bathroom_overlap(
                    layout,
                    kitchen_slot,
                    bathroom_slot,
                    active_slots,
                )
            )

            if repaired:
                records.append({
                    "rule":
                        "kitchen_bath_separation",

                    "kitchen":
                        _room_id_from_slot(
                            room_map,
                            kitchen_slot,
                        ),

                    "bathroom":
                        _room_id_from_slot(
                            room_map,
                            bathroom_slot,
                        ),
                })

            else:
                failures.append({
                    "rule":
                        "kitchen_bath_separation",

                    "kitchen":
                        _room_id_from_slot(
                            room_map,
                            kitchen_slot,
                        ),

                    "bathroom":
                        _room_id_from_slot(
                            room_map,
                            bathroom_slot,
                        ),

                    "reason":
                        "unable to resolve overlap",
                })

    # --------------------------------------------------------
    # 3. Common rooms -> Living
    # --------------------------------------------------------

    common_slots = _find_slots(
        room_map,
        "CommonRoom"
    )

    common_side_preferences = [
        ["right", "top", "bottom", "left"],
        ["right", "bottom", "top", "left"],
        ["left", "bottom", "top", "right"],
    ]

    for index, common_slot in enumerate(
        common_slots
    ):

        current = _bounds(
            layout,
            common_slot
        )

        living = _bounds(
            layout,
            living_slot
        )

        if _shared_wall(
            current,
            living
        ):
            continue

        preferences = (
            common_side_preferences[
                index
                % len(common_side_preferences)
            ]
        )

        side = _place_shared_wall(
            layout,
            common_slot,
            living_slot,
            active_slots,
            preferred_sides=preferences,
        )

        if side is not None:
            records.append({
                "rule":
                    "common_to_living",

                "room":
                    _room_id_from_slot(
                        room_map,
                        common_slot,
                    ),

                "side":
                    side,
            })

    # --------------------------------------------------------
    # 4. Dining -> Living
    # --------------------------------------------------------

    dining_slots = _find_slots(
        room_map,
        "DiningRoom"
    )

    for dining_slot in dining_slots:

        dining = _bounds(
            layout,
            dining_slot
        )

        living = _bounds(
            layout,
            living_slot
        )

        if _shared_wall(
            dining,
            living
        ):
            continue

        side = _place_shared_wall(
            layout,
            dining_slot,
            living_slot,
            active_slots,
            preferred_sides=[
                "bottom",
                "left",
                "right",
                "top",
            ],
        )

        if side is not None:
            records.append({
                "rule":
                    "dining_to_living",

                "room":
                    _room_id_from_slot(
                        room_map,
                        dining_slot,
                    ),

                "side":
                    side,
            })

    # --------------------------------------------------------
    # 5. Kitchen -> Dining or Living
    # --------------------------------------------------------

    for kitchen_slot in kitchen_slots:

        target_slot = (
            dining_slots[0]
            if dining_slots
            else living_slot
        )

        kitchen = _bounds(
            layout,
            kitchen_slot
        )

        target = _bounds(
            layout,
            target_slot
        )

        if not _shared_wall(
            kitchen,
            target
        ):
            side = _place_shared_wall(
                layout,
                kitchen_slot,
                target_slot,
                active_slots,
                preferred_sides=[
                    "left",
                    "bottom",
                    "top",
                    "right",
                ],
            )

            if side is not None:
                records.append({
                    "rule":
                        "kitchen_connection",

                    "room":
                        _room_id_from_slot(
                            room_map,
                            kitchen_slot,
                        ),

                    "target":
                        _room_id_from_slot(
                            room_map,
                            target_slot,
                        ),

                    "side":
                        side,
                })

    # --------------------------------------------------------
    # 6. Separate/common bathrooms
    #
    # Prefer CommonRoom, otherwise Living.
    # --------------------------------------------------------

    unattached_baths = [
        slot
        for slot in bathroom_slots
        if slot not in attached_bath_slots
    ]

    for index, bath_slot in enumerate(
        unattached_baths
    ):

        target_slot = (
            common_slots[
                index % len(common_slots)
            ]
            if common_slots
            else living_slot
        )

        bath = _bounds(
            layout,
            bath_slot
        )

        target = _bounds(
            layout,
            target_slot
        )

        if not _shared_wall(
            bath,
            target
        ):
            side = _place_shared_wall(
                layout,
                bath_slot,
                target_slot,
                active_slots,
                preferred_sides=[
                    "bottom",
                    "right",
                    "left",
                    "top",
                ],
            )

            if side is not None:
                records.append({
                    "rule":
                        "separate_bathroom",

                    "room":
                        _room_id_from_slot(
                            room_map,
                            bath_slot,
                        ),

                    "near":
                        _room_id_from_slot(
                            room_map,
                            target_slot,
                        ),

                    "side":
                        side,
                })

    # --------------------------------------------------------
    # 7. Balcony -> specified target
    # --------------------------------------------------------

    for room_id, room in complete_rooms.items():

        if room.get("type") != "Balcony":
            continue

        balcony_info = room_map.get(
            room_id
        )

        if balcony_info is None:
            continue

        target_id = room.get(
            "attached_to"
        )

        target_info = (
            room_map.get(target_id)
            if target_id
            else None
        )

        if target_info is None:
            target_slot = living_slot
            target_id = _room_id_from_slot(
                room_map,
                living_slot
            )
        else:
            target_slot = target_info["slot"]

        balcony_slot = balcony_info["slot"]

        balcony = _bounds(
            layout,
            balcony_slot
        )

        target = _bounds(
            layout,
            target_slot
        )

        if not _shared_wall(
            balcony,
            target
        ):
            side = _place_shared_wall(
                layout,
                balcony_slot,
                target_slot,
                active_slots,
                preferred_sides=[
                    "bottom",
                    "top",
                    "right",
                    "left",
                ],
            )

            if side is None:
                failures.append({
                    "rule":
                        "balcony_attachment",

                    "room":
                        room_id,

                    "attached_to":
                        target_id,

                    "reason":
                        "no shared-wall placement found",
                })

            else:
                records.append({
                    "rule":
                        "balcony_attachment",

                    "room":
                        room_id,

                    "attached_to":
                        target_id,

                    "side":
                        side,
                })

    # --------------------------------------------------------
    # Final containment
    # --------------------------------------------------------

    for slot in active_slots:
        _clamp(
            layout,
            slot,
            margin=0.01
        )

    # --------------------------------------------------------
    # FINAL AUDIT
    # --------------------------------------------------------

    illegal_overlaps = []

    for kitchen_slot in kitchen_slots:

        for bathroom_slot in bathroom_slots:

            a = _bounds(
                layout,
                kitchen_slot
            )

            b = _bounds(
                layout,
                bathroom_slot
            )

            _, _, area = _overlap_amount(
                a,
                b
            )

            if area > EPS:
                illegal_overlaps.append({
                    "room_a":
                        _room_id_from_slot(
                            room_map,
                            kitchen_slot,
                        ),

                    "room_b":
                        _room_id_from_slot(
                            room_map,
                            bathroom_slot,
                        ),

                    "types":
                        [
                            "Kitchen",
                            "Bathroom",
                        ],

                    "overlap_area":
                        area,
                })

    attached_checks = []

    for room_id, room in complete_rooms.items():

        if (
            room.get("type") != "Bathroom"
            or not room.get("attached_to")
        ):
            continue

        bath_info = room_map.get(
            room_id
        )

        parent_info = room_map.get(
            room["attached_to"]
        )

        if (
            bath_info is None
            or parent_info is None
        ):
            continue

        attached_checks.append({
            "bathroom":
                room_id,

            "bedroom":
                room["attached_to"],

            "shared_wall":
                _shared_wall(
                    _bounds(
                        layout,
                        bath_info["slot"]
                    ),
                    _bounds(
                        layout,
                        parent_info["slot"]
                    ),
                    tol=1e-5,
                ),
        })

    success = (
        len(illegal_overlaps) == 0
        and all(
            item["shared_wall"]
            for item in attached_checks
        )
    )

    return {
        "final_geometry":
            corrected,

        "records":
            records,

        "failures":
            failures,

        "illegal_overlaps":
            illegal_overlaps,

        "attached_checks":
            attached_checks,

        "success":
            success,
    }
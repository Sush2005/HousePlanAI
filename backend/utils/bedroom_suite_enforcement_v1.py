from __future__ import annotations

import torch


EPS = 1e-6


# ============================================================
# HELPERS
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
        min(a["right"], b["right"])
        - max(a["left"], b["left"]),
    )

    overlap_y = max(
        0.0,
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"]),
    )

    return overlap_x * overlap_y


def _shared_wall(a, b, tolerance=1e-4):
    vertical_touch = (
        abs(a["right"] - b["left"]) <= tolerance
        or
        abs(b["right"] - a["left"]) <= tolerance
    )

    vertical_overlap = (
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"])
    )

    if vertical_touch and vertical_overlap > tolerance:
        return True

    horizontal_touch = (
        abs(a["bottom"] - b["top"]) <= tolerance
        or
        abs(b["bottom"] - a["top"]) <= tolerance
    )

    horizontal_overlap = (
        min(a["right"], b["right"])
        - max(a["left"], b["left"])
    )

    if horizontal_touch and horizontal_overlap > tolerance:
        return True

    return False


def _inside_plot(box, margin=0.01):
    return (
        box["left"] >= margin - EPS
        and
        box["right"] <= 1.0 - margin + EPS
        and
        box["top"] >= margin - EPS
        and
        box["bottom"] <= 1.0 - margin + EPS
    )


def _collision_with_other_rooms(
    layout,
    room_map,
    active_ids,
    bathroom_id,
    bedroom_id,
):
    bathroom_slot = room_map[
        bathroom_id
    ]["slot"]

    bathroom_box = _bounds(
        layout,
        bathroom_slot,
    )

    for other_id in active_ids:

        if other_id in {
            bathroom_id,
            bedroom_id,
        }:
            continue

        other_slot = room_map[
            other_id
        ]["slot"]

        other_box = _bounds(
            layout,
            other_slot,
        )

        if (
            _overlap_area(
                bathroom_box,
                other_box,
            )
            > EPS
        ):
            return True

    return False


# ============================================================
# SUITE PLACEMENT CANDIDATES
# ============================================================

def _candidate_positions(
    bedroom_box,
    bathroom_box,
):
    """
    Create candidate positions where the bathroom forms a
    compact bedroom suite.

    The bathroom remains a separate room rectangle.

    Preference:
      1. bottom-right corner of bedroom suite
      2. bottom-left
      3. right-bottom
      4. right-top
      5. left-bottom
      6. left-top
      7. top-right
      8. top-left

    Bathroom shares a wall with the bedroom but is aligned
    with one of the bedroom corners so the pair reads as a
    single compact suite rather than a floating appendage.
    """

    bw = bathroom_box["w"]
    bh = bathroom_box["h"]

    candidates = []

    # --------------------------------------------------------
    # BOTTOM-RIGHT
    # Bathroom directly below bedroom and aligned right.
    # --------------------------------------------------------

    candidates.append({
        "side": "bottom_right",
        "cx": bedroom_box["right"] - bw / 2.0,
        "cy": bedroom_box["bottom"] + bh / 2.0,
    })

    # --------------------------------------------------------
    # BOTTOM-LEFT
    # --------------------------------------------------------

    candidates.append({
        "side": "bottom_left",
        "cx": bedroom_box["left"] + bw / 2.0,
        "cy": bedroom_box["bottom"] + bh / 2.0,
    })

    # --------------------------------------------------------
    # RIGHT-BOTTOM
    # --------------------------------------------------------

    candidates.append({
        "side": "right_bottom",
        "cx": bedroom_box["right"] + bw / 2.0,
        "cy": bedroom_box["bottom"] - bh / 2.0,
    })

    # --------------------------------------------------------
    # RIGHT-TOP
    # --------------------------------------------------------

    candidates.append({
        "side": "right_top",
        "cx": bedroom_box["right"] + bw / 2.0,
        "cy": bedroom_box["top"] + bh / 2.0,
    })

    # --------------------------------------------------------
    # LEFT-BOTTOM
    # --------------------------------------------------------

    candidates.append({
        "side": "left_bottom",
        "cx": bedroom_box["left"] - bw / 2.0,
        "cy": bedroom_box["bottom"] - bh / 2.0,
    })

    # --------------------------------------------------------
    # LEFT-TOP
    # --------------------------------------------------------

    candidates.append({
        "side": "left_top",
        "cx": bedroom_box["left"] - bw / 2.0,
        "cy": bedroom_box["top"] + bh / 2.0,
    })

    # --------------------------------------------------------
    # TOP-RIGHT
    # --------------------------------------------------------

    candidates.append({
        "side": "top_right",
        "cx": bedroom_box["right"] - bw / 2.0,
        "cy": bedroom_box["top"] - bh / 2.0,
    })

    # --------------------------------------------------------
    # TOP-LEFT
    # --------------------------------------------------------

    candidates.append({
        "side": "top_left",
        "cx": bedroom_box["left"] + bw / 2.0,
        "cy": bedroom_box["top"] - bh / 2.0,
    })

    return candidates


# ============================================================
# SUITE COMPACTNESS
# ============================================================

def _suite_envelope(
    bedroom_box,
    bathroom_box,
):
    left = min(
        bedroom_box["left"],
        bathroom_box["left"],
    )

    right = max(
        bedroom_box["right"],
        bathroom_box["right"],
    )

    top = min(
        bedroom_box["top"],
        bathroom_box["top"],
    )

    bottom = max(
        bedroom_box["bottom"],
        bathroom_box["bottom"],
    )

    return {
        "left": left,
        "right": right,
        "top": top,
        "bottom": bottom,
        "width": right - left,
        "height": bottom - top,
        "area": (
            (right - left)
            * (bottom - top)
        ),
    }


def _candidate_score(
    old_cx,
    old_cy,
    new_cx,
    new_cy,
    bedroom_box,
    bathroom_box,
):
    movement = (
        abs(new_cx - old_cx)
        +
        abs(new_cy - old_cy)
    )

    envelope = _suite_envelope(
        bedroom_box,
        bathroom_box,
    )

    bedroom_area = (
        bedroom_box["w"]
        * bedroom_box["h"]
    )

    bathroom_area = (
        bathroom_box["w"]
        * bathroom_box["h"]
    )

    actual_area = (
        bedroom_area
        +
        bathroom_area
    )

    wasted_envelope = max(
        0.0,
        envelope["area"]
        -
        actual_area,
    )

    # Strongly prefer compact suite shape.
    return (
        movement
        +
        2.0 * wasted_envelope
    )


# ============================================================
# PUBLIC FUNCTION
# ============================================================

def enforce_bedroom_suites_v1(
    final_geometry,
    room_mask,
    complete_spec,
    slot_to_room,
):
    """
    Convert attached-bedroom relationships into compact
    bedroom suites.

    IMPORTANT:
    The bathroom is NOT geometrically overlapped with the
    bedroom.

    Instead:

        +----------------------+
        |      BEDROOM         |
        |              +-------+
        |              | BATH  |
        +--------------+-------+

    is represented as two separate room regions sharing an
    internal wall inside one combined suite envelope.

    This keeps:
      - bathroom semantics
      - bathroom area
      - bedroom area
      - wall generation
      - door generation
      - accessibility logic

    valid for later pipeline stages.
    """

    if final_geometry.ndim != 3:
        raise ValueError(
            "final_geometry must have shape [B, N, 14]"
        )

    if final_geometry.shape[0] != 1:
        raise ValueError(
            "Bedroom Suite V1 expects batch size 1."
        )

    if room_mask.ndim != 2:
        raise ValueError(
            "room_mask must have shape [B, N]"
        )

    if room_mask.shape[0] != 1:
        raise ValueError(
            "Bedroom Suite V1 expects room_mask batch size 1."
        )

    result_geometry = (
        final_geometry.clone()
    )

    layout = result_geometry[0]

    room_map = _room_map(
        slot_to_room
    )

    active_ids = []

    for room_id, info in room_map.items():
        slot = info["slot"]

        if bool(room_mask[0, slot]):
            active_ids.append(
                room_id
            )

    records = []
    failures = []
    suite_checks = []

    # ========================================================
    # FIND ATTACHED BATHROOMS
    # ========================================================

    attached_pairs = []

    for room in complete_spec.get(
        "rooms",
        []
    ):
        if room.get("type") != "Bathroom":
            continue

        bathroom_id = room.get("id")
        bedroom_id = room.get(
            "attached_to"
        )

        if bedroom_id is None:
            continue

        if bathroom_id not in room_map:
            continue

        if bedroom_id not in room_map:
            failures.append({
                "rule": "bedroom_suite",
                "bathroom": bathroom_id,
                "bedroom": bedroom_id,
                "reason": (
                    "attached bedroom not found "
                    "in learned geometry"
                ),
            })
            continue

        if bathroom_id not in active_ids:
            continue

        if bedroom_id not in active_ids:
            continue

        attached_pairs.append(
            (
                bathroom_id,
                bedroom_id,
            )
        )

    # ========================================================
    # PROCESS EACH SUITE
    # ========================================================

    for (
        bathroom_id,
        bedroom_id,
    ) in attached_pairs:

        bathroom_slot = (
            room_map[
                bathroom_id
            ]["slot"]
        )

        bedroom_slot = (
            room_map[
                bedroom_id
            ]["slot"]
        )

        bedroom_box = _bounds(
            layout,
            bedroom_slot,
        )

        bathroom_box = _bounds(
            layout,
            bathroom_slot,
        )

        old_cx = float(
            layout[
                bathroom_slot,
                0
            ]
        )

        old_cy = float(
            layout[
                bathroom_slot,
                1
            ]
        )

        candidates = (
            _candidate_positions(
                bedroom_box,
                bathroom_box,
            )
        )

        valid_candidates = []

        # ====================================================
        # TEST CANDIDATES
        # ====================================================

        for candidate in candidates:

            # Save current bathroom position.
            previous_cx = float(
                layout[
                    bathroom_slot,
                    0
                ]
            )

            previous_cy = float(
                layout[
                    bathroom_slot,
                    1
                ]
            )

            # Try candidate.
            layout[
                bathroom_slot,
                0
            ] = candidate["cx"]

            layout[
                bathroom_slot,
                1
            ] = candidate["cy"]

            new_bathroom_box = _bounds(
                layout,
                bathroom_slot,
            )

            # -----------------------------------------------
            # Must remain inside plot.
            # -----------------------------------------------

            if not _inside_plot(
                new_bathroom_box,
                margin=0.01,
            ):
                layout[
                    bathroom_slot,
                    0
                ] = previous_cx

                layout[
                    bathroom_slot,
                    1
                ] = previous_cy

                continue

            # -----------------------------------------------
            # Must share a wall with bedroom.
            # -----------------------------------------------

            if not _shared_wall(
                bedroom_box,
                new_bathroom_box,
            ):
                layout[
                    bathroom_slot,
                    0
                ] = previous_cx

                layout[
                    bathroom_slot,
                    1
                ] = previous_cy

                continue

            # -----------------------------------------------
            # Must not overlap unrelated rooms.
            # -----------------------------------------------

            if _collision_with_other_rooms(
                layout,
                room_map,
                active_ids,
                bathroom_id,
                bedroom_id,
            ):
                layout[
                    bathroom_slot,
                    0
                ] = previous_cx

                layout[
                    bathroom_slot,
                    1
                ] = previous_cy

                continue

            score = _candidate_score(
                old_cx,
                old_cy,
                candidate["cx"],
                candidate["cy"],
                bedroom_box,
                new_bathroom_box,
            )

            valid_candidates.append({
                **candidate,
                "score": score,
            })

            # Restore before next candidate.
            layout[
                bathroom_slot,
                0
            ] = previous_cx

            layout[
                bathroom_slot,
                1
            ] = previous_cy

        # ====================================================
        # NO VALID CANDIDATE
        # ====================================================

        if not valid_candidates:

            failures.append({
                "rule":
                    "bedroom_suite",

                "bathroom":
                    bathroom_id,

                "bedroom":
                    bedroom_id,

                "reason":
                    "no collision-free compact "
                    "suite placement found",
            })

            suite_checks.append({
                "bathroom":
                    bathroom_id,

                "bedroom":
                    bedroom_id,

                "passed":
                    False,
            })

            continue

        # ====================================================
        # SELECT BEST CANDIDATE
        # ====================================================

        valid_candidates.sort(
            key=lambda item:
                item["score"]
        )

        best = valid_candidates[0]

        layout[
            bathroom_slot,
            0
        ] = best["cx"]

        layout[
            bathroom_slot,
            1
        ] = best["cy"]

        final_bathroom_box = (
            _bounds(
                layout,
                bathroom_slot,
            )
        )

        final_bedroom_box = (
            _bounds(
                layout,
                bedroom_slot,
            )
        )

        envelope = _suite_envelope(
            final_bedroom_box,
            final_bathroom_box,
        )

        shared_wall = _shared_wall(
            final_bedroom_box,
            final_bathroom_box,
        )

        collision = (
            _collision_with_other_rooms(
                layout,
                room_map,
                active_ids,
                bathroom_id,
                bedroom_id,
            )
        )

        passed = (
            shared_wall
            and
            not collision
            and
            _inside_plot(
                final_bathroom_box,
                margin=0.01,
            )
        )

        records.append({
            "rule":
                "bedroom_suite",

            "bathroom":
                bathroom_id,

            "bedroom":
                bedroom_id,

            "placement":
                best["side"],

            "old_cx":
                old_cx,

            "old_cy":
                old_cy,

            "new_cx":
                float(
                    layout[
                        bathroom_slot,
                        0
                    ]
                ),

            "new_cy":
                float(
                    layout[
                        bathroom_slot,
                        1
                    ]
                ),

            "suite_left":
                envelope["left"],

            "suite_right":
                envelope["right"],

            "suite_top":
                envelope["top"],

            "suite_bottom":
                envelope["bottom"],
        })

        suite_checks.append({
            "bathroom":
                bathroom_id,

            "bedroom":
                bedroom_id,

            "shared_wall":
                shared_wall,

            "collision":
                collision,

            "inside_plot":
                _inside_plot(
                    final_bathroom_box,
                    margin=0.01,
                ),

            "placement":
                best["side"],

            "passed":
                passed,
        })

        if not passed:

            failures.append({
                "rule":
                    "bedroom_suite",

                "bathroom":
                    bathroom_id,

                "bedroom":
                    bedroom_id,

                "reason":
                    "final suite validation failed",
            })

    success = (
        len(failures)
        == 0
    )

    return {
        "final_geometry":
            result_geometry,

        "success":
            success,

        "records":
            records,

        "suite_checks":
            suite_checks,

        "failures":
            failures,
    }
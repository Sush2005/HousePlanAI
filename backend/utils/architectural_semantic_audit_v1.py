from __future__ import annotations

from collections import deque
import math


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
        "left": cx - w / 2,
        "right": cx + w / 2,
        "top": cy - h / 2,
        "bottom": cy + h / 2,
    }


def _inside_plot(box, margin=0.0):
    return (
        box["left"] >= margin - EPS
        and box["top"] >= margin - EPS
        and box["right"] <= 1.0 - margin + EPS
        and box["bottom"] <= 1.0 - margin + EPS
    )


def _overlap_area(a, b):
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

    return ox * oy


def _shared_wall(a, b, tolerance=1e-4):
    # Vertical contact
    vertical_touch = (
        abs(a["right"] - b["left"]) <= tolerance
        or abs(b["right"] - a["left"]) <= tolerance
    )

    vertical_overlap = (
        min(a["bottom"], b["bottom"])
        - max(a["top"], b["top"])
    )

    if (
        vertical_touch
        and vertical_overlap > tolerance
    ):
        return True

    # Horizontal contact
    horizontal_touch = (
        abs(a["bottom"] - b["top"]) <= tolerance
        or abs(b["bottom"] - a["top"]) <= tolerance
    )

    horizontal_overlap = (
        min(a["right"], b["right"])
        - max(a["left"], b["left"])
    )

    if (
        horizontal_touch
        and horizontal_overlap > tolerance
    ):
        return True

    return False


def _edge_gap(a, b):
    """
    Minimum rectangle-to-rectangle gap.

    0 means:
      - touching
      - overlapping

    Positive value means separated.
    """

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
        dx * dx + dy * dy
    )


def _center_distance(a, b):
    return math.sqrt(
        (a["cx"] - b["cx"]) ** 2
        + (a["cy"] - b["cy"]) ** 2
    )


def _find_room_id_by_type(
    room_map,
    room_type,
):
    return [
        room_id
        for room_id, info
        in room_map.items()
        if info.get("type") == room_type
    ]


# ============================================================
# RELATIONSHIP CHECKS
# ============================================================

def _check_near(
    box_a,
    box_b,
    threshold=0.12,
):
    """
    'near' does not require a shared wall.

    The edge-to-edge gap must be reasonably small.
    """

    gap = _edge_gap(
        box_a,
        box_b
    )

    return (
        gap <= threshold,
        gap,
    )


def _check_connected(
    box_a,
    box_b,
):
    return _shared_wall(
        box_a,
        box_b
    )


def _check_access(
    box_a,
    box_b,
):
    # At geometry stage access requires
    # a shared wall. Door creation happens later.
    return _shared_wall(
        box_a,
        box_b
    )


def _check_central(box):
    """
    Living/core room should remain reasonably central.
    """

    distance = math.sqrt(
        (box["cx"] - 0.5) ** 2
        + (box["cy"] - 0.5) ** 2
    )

    return (
        distance <= 0.25,
        distance,
    )


# ============================================================
# CONNECTIVITY GRAPH
# ============================================================

def _build_shared_wall_graph(
    layout,
    learned_room_map,
    active_room_ids,
):
    graph = {
        room_id: set()
        for room_id in active_room_ids
    }

    ids = list(
        active_room_ids
    )

    for i in range(len(ids)):

        room_a = ids[i]

        slot_a = learned_room_map[
            room_a
        ]["slot"]

        box_a = _bounds(
            layout,
            slot_a
        )

        for j in range(
            i + 1,
            len(ids)
        ):

            room_b = ids[j]

            slot_b = learned_room_map[
                room_b
            ]["slot"]

            box_b = _bounds(
                layout,
                slot_b
            )

            if _shared_wall(
                box_a,
                box_b
            ):
                graph[room_a].add(
                    room_b
                )

                graph[room_b].add(
                    room_a
                )

    return graph


def _reachable_from(
    graph,
    start,
):
    if start not in graph:
        return set()

    visited = set()
    queue = deque([start])

    while queue:

        node = queue.popleft()

        if node in visited:
            continue

        visited.add(node)

        for neighbour in graph[
            node
        ]:
            if neighbour not in visited:
                queue.append(
                    neighbour
                )

    return visited


# ============================================================
# ARCHITECTURAL-ONLY SPACE CHECK
# ============================================================

def _architectural_space_map(
    architectural_spaces,
):
    result = {}

    for room in architectural_spaces:

        room_id = room.get("id")

        if room_id:
            result[room_id] = room

    return result


# ============================================================
# MAIN AUDIT
# ============================================================

def audit_architectural_semantics_v1(
    final_geometry,
    room_mask,
    complete_spec,
    slot_to_room,
    architectural_spaces=None,
    near_threshold=0.12,
):
    """
    Strict architectural semantic audit.

    This function DOES NOT move rooms.

    It only checks whether the final geometry satisfies
    the architectural requirements before V4.
    """

    if architectural_spaces is None:
        architectural_spaces = []

    if final_geometry.ndim != 3:
        raise ValueError(
            "final_geometry must have shape [B, N, 14]"
        )

    if final_geometry.shape[0] != 1:
        raise ValueError(
            "V1 currently expects batch size 1"
        )

    layout = final_geometry[0]

    learned_room_map = _room_map(
        slot_to_room
    )

    architectural_map = (
        _architectural_space_map(
            architectural_spaces
        )
    )

    spec_rooms = {
        room["id"]: room
        for room in complete_spec["rooms"]
    }

    checks = []
    failures = []
    warnings = []

    # ========================================================
    # 1. REQUESTED ROOM PRESENCE
    # ========================================================

    presence = {}

    for room_id, room in spec_rooms.items():

        room_type = room["type"]

        if room_id in learned_room_map:
            present = True
            source = "learned"

        elif room_id in architectural_map:
            present = True
            source = "architectural"

        else:
            present = False
            source = None

        presence[room_id] = {
            "type": room_type,
            "present": present,
            "source": source,
        }

        if not present:

            failures.append({
                "rule": "room_presence",
                "room": room_id,
                "type": room_type,
                "reason": "requested room is missing",
            })

    # ========================================================
    # 2. PLOT CONTAINMENT
    # ========================================================

    containment = []

    for room_id, info in learned_room_map.items():

        slot = info["slot"]

        if not bool(
            room_mask[0, slot]
        ):
            continue

        box = _bounds(
            layout,
            slot
        )

        inside = _inside_plot(
            box
        )

        containment.append({
            "room": room_id,
            "inside": inside,
        })

        if not inside:

            failures.append({
                "rule": "plot_containment",
                "room": room_id,
                "reason": "room extends outside plot",
            })

    # Architectural-only spaces
    for room_id, room in architectural_map.items():

        left = (
            float(room["cx"])
            - float(room["w"]) / 2
        )

        right = (
            float(room["cx"])
            + float(room["w"]) / 2
        )

        top = (
            float(room["cy"])
            - float(room["h"]) / 2
        )

        bottom = (
            float(room["cy"])
            + float(room["h"]) / 2
        )

        inside = (
            left >= -EPS
            and top >= -EPS
            and right <= 1.0 + EPS
            and bottom <= 1.0 + EPS
        )

        containment.append({
            "room": room_id,
            "inside": inside,
        })

        if not inside:

            failures.append({
                "rule": "plot_containment",
                "room": room_id,
                "reason":
                    "architectural space extends outside plot",
            })

    # ========================================================
    # 3. ILLEGAL KITCHEN/BATHROOM OVERLAP
    # ========================================================

    illegal_overlaps = []

    kitchens = _find_room_id_by_type(
        learned_room_map,
        "Kitchen"
    )

    bathrooms = _find_room_id_by_type(
        learned_room_map,
        "Bathroom"
    )

    for kitchen_id in kitchens:

        kitchen_slot = (
            learned_room_map[
                kitchen_id
            ]["slot"]
        )

        kitchen_box = _bounds(
            layout,
            kitchen_slot
        )

        for bath_id in bathrooms:

            bath_slot = (
                learned_room_map[
                    bath_id
                ]["slot"]
            )

            bath_box = _bounds(
                layout,
                bath_slot
            )

            area = _overlap_area(
                kitchen_box,
                bath_box
            )

            if area > EPS:

                item = {
                    "room_a": kitchen_id,
                    "room_b": bath_id,
                    "overlap_area": area,
                }

                illegal_overlaps.append(
                    item
                )

                failures.append({
                    "rule":
                        "kitchen_bath_overlap",

                    **item,
                })

    # ========================================================
    # 4. ATTACHED BATHROOM SEMANTICS
    # ========================================================

    attached_bathrooms = []

    for room_id, room in spec_rooms.items():

        if room.get("type") != "Bathroom":
            continue

        attached_to = room.get(
            "attached_to"
        )

        if not attached_to:
            continue

        if (
            room_id not in learned_room_map
            or attached_to
            not in learned_room_map
        ):
            continue

        bath_box = _bounds(
            layout,
            learned_room_map[
                room_id
            ]["slot"],
        )

        bedroom_box = _bounds(
            layout,
            learned_room_map[
                attached_to
            ]["slot"],
        )

        shared = _shared_wall(
            bath_box,
            bedroom_box
        )

        attached_bathrooms.append({
            "bathroom": room_id,
            "bedroom": attached_to,
            "shared_wall": shared,
        })

        if not shared:

            failures.append({
                "rule":
                    "attached_bathroom",

                "bathroom":
                    room_id,

                "bedroom":
                    attached_to,

                "reason":
                    "attached bathroom does not "
                    "share a wall with bedroom",
            })

    # ========================================================
    # 5. USER-REQUESTED RELATIONSHIPS
    # ========================================================

    relationship_checks = []

    for rel in complete_spec.get(
        "relationships",
        []
    ):

        room_a = rel.get(
            "room_a"
        )

        room_b = rel.get(
            "room_b"
        )

        relation = rel.get(
            "relation"
        )

        if room_a not in learned_room_map:

            warnings.append({
                "rule":
                    "relationship",

                "relation":
                    relation,

                "room_a":
                    room_a,

                "reason":
                    "relationship involves "
                    "non-learned geometry",
            })

            continue

        box_a = _bounds(
            layout,
            learned_room_map[
                room_a
            ]["slot"],
        )

        if relation == "central":

            passed, distance = (
                _check_central(
                    box_a
                )
            )

            result = {
                "relation":
                    "central",

                "room_a":
                    room_a,

                "room_b":
                    None,

                "passed":
                    passed,

                "center_distance":
                    distance,
            }

        else:

            if room_b not in learned_room_map:

                warnings.append({
                    "rule":
                        "relationship",

                    "relation":
                        relation,

                    "room_a":
                        room_a,

                    "room_b":
                        room_b,

                    "reason":
                        "relationship target "
                        "is not learned geometry",
                })

                continue

            box_b = _bounds(
                layout,
                learned_room_map[
                    room_b
                ]["slot"],
            )

            if relation == "near":

                passed, gap = (
                    _check_near(
                        box_a,
                        box_b,
                        threshold=
                            near_threshold,
                    )
                )

                result = {
                    "relation":
                        "near",

                    "room_a":
                        room_a,

                    "room_b":
                        room_b,

                    "passed":
                        passed,

                    "edge_gap":
                        gap,

                    "threshold":
                        near_threshold,
                }

            elif relation == "connected":

                passed = (
                    _check_connected(
                        box_a,
                        box_b
                    )
                )

                result = {
                    "relation":
                        "connected",

                    "room_a":
                        room_a,

                    "room_b":
                        room_b,

                    "passed":
                        passed,
                }

            elif relation == "access":

                passed = (
                    _check_access(
                        box_a,
                        box_b
                    )
                )

                result = {
                    "relation":
                        "access",

                    "room_a":
                        room_a,

                    "room_b":
                        room_b,

                    "passed":
                        passed,
                }

            else:

                warnings.append({
                    "rule":
                        "relationship",

                    "relation":
                        relation,

                    "reason":
                        "unknown relationship",
                })

                continue

        relationship_checks.append(
            result
        )

        if not result["passed"]:

            failures.append({
                "rule":
                    "relationship",

                **result,
            })

    # ========================================================
    # 6. BALCONY ATTACHMENT
    # ========================================================

    balcony_checks = []

    for room_id, room in spec_rooms.items():

        if room.get("type") != "Balcony":
            continue

        if room_id not in learned_room_map:
            continue

        target_id = room.get(
            "attached_to"
        )

        if target_id is None:

            living_ids = (
                _find_room_id_by_type(
                    learned_room_map,
                    "LivingRoom",
                )
            )

            if living_ids:
                target_id = living_ids[0]

        if (
            target_id is None
            or target_id
            not in learned_room_map
        ):
            continue

        balcony_box = _bounds(
            layout,
            learned_room_map[
                room_id
            ]["slot"],
        )

        target_box = _bounds(
            layout,
            learned_room_map[
                target_id
            ]["slot"],
        )

        shared = _shared_wall(
            balcony_box,
            target_box
        )

        balcony_checks.append({
            "balcony": room_id,
            "attached_to": target_id,
            "shared_wall": shared,
        })

        if not shared:

            failures.append({
                "rule":
                    "balcony_attachment",

                "balcony":
                    room_id,

                "attached_to":
                    target_id,

                "reason":
                    "balcony is not attached "
                    "to requested room",
            })

    # ========================================================
    # 7. WHOLE-HOUSE SHARED-WALL CONNECTIVITY
    # ========================================================

    active_room_ids = []

    for room_id, info in learned_room_map.items():

        slot = info["slot"]

        if bool(
            room_mask[0, slot]
        ):
            active_room_ids.append(
                room_id
            )

    graph = _build_shared_wall_graph(
        layout,
        learned_room_map,
        active_room_ids,
    )

    living_ids = (
        _find_room_id_by_type(
            learned_room_map,
            "LivingRoom",
        )
    )

    if len(living_ids) == 1:

        living_id = living_ids[0]

        reachable = _reachable_from(
            graph,
            living_id
        )

    else:

        living_id = None
        reachable = set()

    disconnected_rooms = []

    for room_id in active_room_ids:

        # Balcony still belongs to connected house.
        # All learned rooms should be connected through
        # shared-wall graph.
        if room_id not in reachable:

            disconnected_rooms.append(
                room_id
            )

    if disconnected_rooms:

        failures.append({
            "rule":
                "whole_house_connectivity",

            "living":
                living_id,

            "disconnected_rooms":
                disconnected_rooms,

            "reason":
                "one or more learned rooms are "
                "not connected to the main house "
                "through shared walls",
        })

    # ========================================================
    # 8. ARCHITECTURAL-ONLY SPACES PRESERVED
    # ========================================================

    architectural_checks = []

    for room_id, room in spec_rooms.items():

        if room["type"] not in {
            "PoojaRoom",
            "Parking",
        }:
            continue

        present = (
            room_id in architectural_map
        )

        architectural_checks.append({
            "room":
                room_id,

            "type":
                room["type"],

            "present":
                present,
        })

        if not present:

            failures.append({
                "rule":
                    "architectural_space",

                "room":
                    room_id,

                "type":
                    room["type"],

                "reason":
                    "architectural-only space "
                    "was not preserved",
            })

    # ========================================================
    # FINAL
    # ========================================================

    success = (
        len(failures) == 0
    )

    return {
        "success":
            success,

        "failures":
            failures,

        "warnings":
            warnings,

        "presence":
            presence,

        "containment":
            containment,

        "illegal_overlaps":
            illegal_overlaps,

        "attached_bathrooms":
            attached_bathrooms,

        "relationship_checks":
            relationship_checks,

        "balcony_checks":
            balcony_checks,

        "shared_wall_graph":
            {
                room_id:
                    sorted(list(neighbours))
                for room_id, neighbours
                in graph.items()
            },

        "reachable_from_living":
            sorted(list(reachable)),

        "disconnected_rooms":
            disconnected_rooms,

        "architectural_checks":
            architectural_checks,
    }
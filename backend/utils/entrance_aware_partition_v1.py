from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple


# ============================================================
# ENTRANCE-AWARE PARTITION V1 - FINAL DOOR PLANNER
# ============================================================
#
# IMPORTANT
# ---------
# This module DOES NOT move or resize rooms.
#
# It consumes the already validated Architectural Partition V1
# and adds:
#
#   D0  Outside -> Living
#   D1  Living  -> Bedroom 1
#   D2  Living  -> Bedroom 2
#   D3  Living  -> Master
#   D4  Master  -> Attached Bathroom
#   D5  Living  -> Dining
#   D6  Dining  -> Kitchen
#   D7  Pooja access through a real shared wall
#   D8  Common Bathroom access through a real shared wall
#   D9  Bedroom 2 -> Balcony
#
# Exact internal-door coordinates are calculated here from real
# shared-wall geometry. Carved suites use effective room regions
# so attached-bathroom doors are detected correctly. If a required room cannot be reached
# through a real shared wall, validation fails instead of
# inventing a fake door.
#
# Coordinate system inherited from Architectural Partition V1:
#
#       BACK / TOP      = smaller y
#       FRONT / BOTTOM  = larger y
#
# ============================================================


EPS = 1e-7


# ============================================================
# BASIC HELPERS
# ============================================================

def _copy_rect(rect: Dict[str, float]) -> Dict[str, float]:
    return {
        "x0": float(rect["x0"]),
        "y0": float(rect["y0"]),
        "x1": float(rect["x1"]),
        "y1": float(rect["y1"]),
    }


def _width(rect: Dict[str, float]) -> float:
    return float(rect["x1"] - rect["x0"])


def _height(rect: Dict[str, float]) -> float:
    return float(rect["y1"] - rect["y0"])


def _center_x(rect: Dict[str, float]) -> float:
    return float((rect["x0"] + rect["x1"]) / 2.0)


def _positive_overlap(
    a0: float,
    a1: float,
    b0: float,
    b1: float,
) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _room_map(complete_spec: Dict) -> Dict[str, Dict]:
    return {
        room["id"]: room
        for room in complete_spec.get("rooms", [])
        if isinstance(room, dict) and room.get("id")
    }


def _find_room_ids(
    complete_spec: Dict,
    room_type: str,
) -> List[str]:
    return [
        room["id"]
        for room in complete_spec.get("rooms", [])
        if isinstance(room, dict)
        and room.get("id")
        and room.get("type") == room_type
    ]


def _physical_width_to_normalized(
    width_ft: float,
    orientation: str,
    plot: Dict,
) -> float:
    if orientation == "vertical":
        denom = float(plot["length"])
    else:
        denom = float(plot["width"])

    if denom <= 0:
        raise ValueError("Plot dimensions must be positive.")

    return float(width_ft) / denom


# ============================================================
# SHARED WALL GEOMETRY
# ============================================================

def _shared_wall_segment(
    a: Dict[str, float],
    b: Dict[str, float],
    tol: float = 1e-6,
) -> Optional[Dict[str, Any]]:
    """
    Return the actual common wall between two rectangles.

    orientation:
        vertical   -> x is constant, opening varies along y
        horizontal -> y is constant, opening varies along x
    """

    # a right touches b left
    if abs(a["x1"] - b["x0"]) <= tol:
        lo = max(a["y0"], b["y0"])
        hi = min(a["y1"], b["y1"])
        if hi - lo > tol:
            return {
                "orientation": "vertical",
                "constant": float(a["x1"]),
                "start": float(lo),
                "end": float(hi),
                "a_side": "right",
                "b_side": "left",
            }

    # a left touches b right
    if abs(a["x0"] - b["x1"]) <= tol:
        lo = max(a["y0"], b["y0"])
        hi = min(a["y1"], b["y1"])
        if hi - lo > tol:
            return {
                "orientation": "vertical",
                "constant": float(a["x0"]),
                "start": float(lo),
                "end": float(hi),
                "a_side": "left",
                "b_side": "right",
            }

    # a bottom touches b top
    if abs(a["y1"] - b["y0"]) <= tol:
        lo = max(a["x0"], b["x0"])
        hi = min(a["x1"], b["x1"])
        if hi - lo > tol:
            return {
                "orientation": "horizontal",
                "constant": float(a["y1"]),
                "start": float(lo),
                "end": float(hi),
                "a_side": "bottom",
                "b_side": "top",
            }

    # a top touches b bottom
    if abs(a["y0"] - b["y1"]) <= tol:
        lo = max(a["x0"], b["x0"])
        hi = min(a["x1"], b["x1"])
        if hi - lo > tol:
            return {
                "orientation": "horizontal",
                "constant": float(a["y0"]),
                "start": float(lo),
                "end": float(hi),
                "a_side": "top",
                "b_side": "bottom",
            }

    return None


def _shared_wall(
    a: Dict[str, float],
    b: Dict[str, float],
    tol: float = 1e-6,
) -> bool:
    return _shared_wall_segment(a, b, tol) is not None


def _shared_wall_length_physical(
    segment: Dict[str, Any],
    plot: Dict,
) -> float:
    span = float(segment["end"] - segment["start"])

    if segment["orientation"] == "vertical":
        return span * float(plot["length"])

    return span * float(plot["width"])


# ============================================================
# DOOR GEOMETRY
# ============================================================

def _door_on_shared_wall(
    door_code: str,
    from_room: str,
    to_room: str,
    purpose: str,
    physical_width_ft: float,
    preferred_swing: str,
    partitions: Dict[str, Dict[str, float]],
    plot: Dict,
    from_effective_regions: Optional[List[Dict[str, float]]] = None,
) -> Dict[str, Any]:

    if from_room not in partitions or to_room not in partitions:
        return {
            "door_code": door_code,
            "from": from_room,
            "to": to_room,
            "purpose": purpose,
            "physical_width": float(physical_width_ft),
            "preferred_swing": preferred_swing,
            "shared_wall_available": False,
            "placed": False,
            "failure_reason": "room_missing_from_partition",
        }

    # Normal rooms use their partition rectangle. A carved suite such
    # as Master + attached bathroom must instead use the Master's
    # effective floor regions, because the bathroom lies inside the
    # suite envelope and therefore cannot share an outer boundary with
    # that envelope rectangle.
    wall = None

    if from_effective_regions:
        for source_region in from_effective_regions:
            candidate = _shared_wall_segment(
                source_region,
                partitions[to_room],
            )
            if candidate is not None:
                if (
                    wall is None
                    or
                    (candidate["end"] - candidate["start"])
                    >
                    (wall["end"] - wall["start"])
                ):
                    wall = candidate
    else:
        wall = _shared_wall_segment(
            partitions[from_room],
            partitions[to_room],
        )

    if wall is None:
        return {
            "door_code": door_code,
            "from": from_room,
            "to": to_room,
            "purpose": purpose,
            "physical_width": float(physical_width_ft),
            "preferred_swing": preferred_swing,
            "shared_wall_available": False,
            "placed": False,
            "failure_reason": "no_shared_wall",
        }

    requested_norm = _physical_width_to_normalized(
        physical_width_ft,
        wall["orientation"],
        plot,
    )

    available = wall["end"] - wall["start"]

    # Leave a small jamb at both ends whenever possible.
    margin = min(0.012, available * 0.15)
    usable = available - 2.0 * margin

    if usable <= EPS:
        return {
            "door_code": door_code,
            "from": from_room,
            "to": to_room,
            "purpose": purpose,
            "physical_width": float(physical_width_ft),
            "preferred_swing": preferred_swing,
            "shared_wall_available": True,
            "placed": False,
            "failure_reason": "shared_wall_too_short",
            "shared_wall_physical_length": _shared_wall_length_physical(
                wall, plot
            ),
        }

    actual_norm = min(requested_norm, usable)

    # Do not silently shrink a door below 80% of requested width.
    if actual_norm < requested_norm * 0.80:
        return {
            "door_code": door_code,
            "from": from_room,
            "to": to_room,
            "purpose": purpose,
            "physical_width": float(physical_width_ft),
            "preferred_swing": preferred_swing,
            "shared_wall_available": True,
            "placed": False,
            "failure_reason": "shared_wall_too_short_for_requested_door",
            "shared_wall_physical_length": _shared_wall_length_physical(
                wall, plot
            ),
        }

    center = (wall["start"] + wall["end"]) / 2.0
    opening_start = center - actual_norm / 2.0
    opening_end = center + actual_norm / 2.0

    result = {
        "door_code": door_code,
        "from": from_room,
        "to": to_room,
        "purpose": purpose,
        "physical_width": float(physical_width_ft),
        "actual_physical_width": float(
            actual_norm
            * (
                float(plot["length"])
                if wall["orientation"] == "vertical"
                else float(plot["width"])
            )
        ),
        "preferred_swing": preferred_swing,
        "shared_wall_available": True,
        "placed": True,
        "orientation": wall["orientation"],
        "from_side": wall["a_side"],
        "to_side": wall["b_side"],
        "shared_wall_start": float(wall["start"]),
        "shared_wall_end": float(wall["end"]),
    }

    if wall["orientation"] == "vertical":
        result.update({
            "x": float(wall["constant"]),
            "y0": float(opening_start),
            "y1": float(opening_end),
        })
    else:
        result.update({
            "y": float(wall["constant"]),
            "x0": float(opening_start),
            "x1": float(opening_end),
        })

    return result


def _construct_main_entrance(
    living_id: str,
    living_rect: Dict[str, float],
    footprint: Dict[str, float],
    plot: Dict,
    door_width_ft: float = 3.5,
) -> Dict[str, Any]:
    """
    D0 is centered on the FRONT/BOTTOM wall of Living.
    """

    normalized_width = float(door_width_ft) / float(plot["width"])
    living_width = _width(living_rect)

    margin = min(0.015, living_width * 0.10)
    usable = max(EPS, living_width - 2.0 * margin)
    normalized_width = min(normalized_width, usable)

    cx = _center_x(living_rect)
    x0 = cx - normalized_width / 2.0
    x1 = cx + normalized_width / 2.0
    y = float(living_rect["y1"])

    return {
        "id": "main_entrance",
        "door_code": "D0",
        "type": "MainEntrance",
        "from": "Outside",
        "to": living_id,
        "to_room_id": living_id,
        "purpose": "main_entrance",
        "wall": "front_bottom",
        "orientation": "horizontal",
        "x0": float(x0),
        "x1": float(x1),
        "y": y,
        "normalized_width": float(x1 - x0),
        "physical_width": float(
            (x1 - x0) * float(plot["width"])
        ),
        "unit": plot["unit"],
        "swing": "inward",
        "hinge": "left",
        "opens_into": living_id,
        "direct_to_living": True,
        "touches_front_boundary": (
            abs(y - footprint["y1"]) <= 1e-6
        ),
        "placed": True,
    }


# ============================================================
# ROUTE / ACCESS HELPERS
# ============================================================

def _first_real_shared_source(
    target_id: str,
    candidates: List[str],
    partitions: Dict[str, Dict[str, float]],
) -> Optional[str]:

    if target_id not in partitions:
        return None

    for candidate in candidates:
        if candidate == target_id:
            continue

        if candidate not in partitions:
            continue

        if _shared_wall(
            partitions[candidate],
            partitions[target_id],
        ):
            return candidate

    return None


def _append_door(
    doors: List[Dict[str, Any]],
    code: str,
    source: str,
    target: str,
    purpose: str,
    width_ft: float,
    swing: str,
    partitions: Dict[str, Dict[str, float]],
    plot: Dict,
    source_effective_regions: Optional[List[Dict[str, float]]] = None,
) -> None:

    doors.append(
        _door_on_shared_wall(
            door_code=code,
            from_room=source,
            to_room=target,
            purpose=purpose,
            physical_width_ft=width_ft,
            preferred_swing=swing,
            partitions=partitions,
            plot=plot,
            from_effective_regions=source_effective_regions,
        )
    )


# ============================================================
# INTERNAL DOOR PLAN
# ============================================================

def _build_door_requirements(
    complete_spec: Dict,
    partitions: Dict[str, Dict[str, float]],
    effective_regions: Dict[str, List[Dict[str, float]]],
    living_id: str,
    balcony_id: Optional[str],
    plot: Dict,
) -> List[Dict[str, Any]]:

    rooms = _room_map(complete_spec)

    common_ids = _find_room_ids(
        complete_spec,
        "CommonRoom",
    )

    master_ids = _find_room_ids(
        complete_spec,
        "MasterRoom",
    )

    kitchen_ids = _find_room_ids(
        complete_spec,
        "Kitchen",
    )

    dining_ids = _find_room_ids(
        complete_spec,
        "DiningRoom",
    )

    pooja_ids = _find_room_ids(
        complete_spec,
        "PoojaRoom",
    )

    bathroom_ids = _find_room_ids(
        complete_spec,
        "Bathroom",
    )

    attached_bath_ids = [
        room_id
        for room_id in bathroom_ids
        if rooms.get(room_id, {}).get("attached_to")
    ]

    common_bath_ids = [
        room_id
        for room_id in bathroom_ids
        if not rooms.get(room_id, {}).get("attached_to")
    ]

    doors: List[Dict[str, Any]] = []


    # --------------------------------------------------------
    # D1, D2: Living -> Bedroom 1 / Bedroom 2
    # --------------------------------------------------------

    next_code = 1

    for room_id in common_ids:
        if room_id not in partitions:
            continue

        _append_door(
            doors,
            f"D{next_code}",
            living_id,
            room_id,
            "bedroom_access",
            3.0,
            "into_bedroom",
            partitions,
            plot,
        )

        next_code += 1


    # --------------------------------------------------------
    # D3: Living -> Master
    # --------------------------------------------------------

    if master_ids:
        master_id = master_ids[0]

        _append_door(
            doors,
            f"D{next_code}",
            living_id,
            master_id,
            "master_bedroom_access",
            3.0,
            "into_bedroom",
            partitions,
            plot,
        )

        next_code += 1
    else:
        master_id = None


    # --------------------------------------------------------
    # D4: Master -> Attached Bathroom
    # --------------------------------------------------------

    for bath_id in attached_bath_ids:
        target = rooms[bath_id].get("attached_to")

        if target not in partitions:
            continue

        _append_door(
            doors,
            f"D{next_code}",
            target,
            bath_id,
            "attached_bathroom",
            2.5,
            "into_bathroom",
            partitions,
            plot,
            source_effective_regions=effective_regions.get(target),
        )

        next_code += 1


    # --------------------------------------------------------
    # D5: Living -> Dining
    # --------------------------------------------------------

    dining_id = (
        dining_ids[0]
        if dining_ids
        else None
    )

    if dining_id and dining_id in partitions:
        _append_door(
            doors,
            f"D{next_code}",
            living_id,
            dining_id,
            "dining_access",
            3.0,
            "into_dining",
            partitions,
            plot,
        )

        next_code += 1


    # --------------------------------------------------------
    # D6: Dining -> Kitchen
    # --------------------------------------------------------

    kitchen_id = (
        kitchen_ids[0]
        if kitchen_ids
        else None
    )

    if kitchen_id and kitchen_id in partitions:
        source = _first_real_shared_source(
            kitchen_id,
            [
                dining_id,
                living_id,
            ],
            partitions,
        )

        if source is None:
            source = dining_id or living_id

        _append_door(
            doors,
            f"D{next_code}",
            source,
            kitchen_id,
            "kitchen_access",
            3.0,
            "into_kitchen",
            partitions,
            plot,
        )

        next_code += 1


    # --------------------------------------------------------
    # D7+: Pooja
    #
    # Prefer Dining. If Dining does not share a wall, use a
    # physically adjacent service room. Never invent a wall.
    # --------------------------------------------------------

    service_candidates = []

    if dining_id:
        service_candidates.append(dining_id)

    if kitchen_id:
        service_candidates.append(kitchen_id)

    service_candidates.append(living_id)

    for room_id in pooja_ids:
        if room_id not in partitions:
            continue

        # Add already-known service rooms that may physically
        # border Pooja.
        candidates = list(service_candidates)

        candidates.extend(
            [
                rid
                for rid in common_bath_ids
                if rid in partitions
            ]
        )

        source = _first_real_shared_source(
            room_id,
            candidates,
            partitions,
        )

        if source is None:
            source = dining_id or living_id

        _append_door(
            doors,
            f"D{next_code}",
            source,
            room_id,
            "pooja_access",
            2.5,
            "into_pooja",
            partitions,
            plot,
        )

        next_code += 1


    # --------------------------------------------------------
    # Common Bathroom
    #
    # Prefer a real shared wall with:
    # Pooja -> Dining -> Master -> Living -> Common bedrooms.
    # In the current partition this normally resolves to Pooja.
    # --------------------------------------------------------

    for bathroom_id in common_bath_ids:
        if bathroom_id not in partitions:
            continue

        candidates = []

        candidates.extend(
            [
                rid
                for rid in pooja_ids
                if rid in partitions
            ]
        )

        if dining_id:
            candidates.append(dining_id)

        if master_id:
            candidates.append(master_id)

        candidates.append(living_id)
        candidates.extend(common_ids)

        source = _first_real_shared_source(
            bathroom_id,
            candidates,
            partitions,
        )

        if source is None:
            source = living_id

        _append_door(
            doors,
            f"D{next_code}",
            source,
            bathroom_id,
            "common_bathroom_access",
            2.5,
            "into_bathroom",
            partitions,
            plot,
        )

        next_code += 1


    # --------------------------------------------------------
    # Final door: Bedroom 2 -> Balcony
    # --------------------------------------------------------

    if balcony_id and balcony_id in partitions:

        source = _first_real_shared_source(
            balcony_id,
            list(reversed(common_ids)),
            partitions,
        )

        if source is None:
            # Deliberately keep this invalid rather than
            # pretending Living touches the side balcony.
            source = (
                common_ids[-1]
                if common_ids
                else living_id
            )

        _append_door(
            doors,
            f"D{next_code}",
            source,
            balcony_id,
            "balcony_access",
            3.0,
            "toward_balcony",
            partitions,
            plot,
        )

    return doors


# ============================================================
# VALIDATION
# ============================================================

def _validate_entrance_and_doors(
    partitions: Dict[str, Dict[str, float]],
    living_id: str,
    balcony_id: Optional[str],
    footprint: Dict[str, float],
    main_entrance: Dict[str, Any],
    door_requirements: List[Dict[str, Any]],
    complete_spec: Dict,
) -> Dict[str, Any]:

    failures = []
    warnings = []
    checks = []

    living = partitions[living_id]


    # --------------------------------------------------------
    # Orientation
    # --------------------------------------------------------

    living_front = (
        abs(
            living["y1"]
            -
            footprint["y1"]
        )
        <= 1e-6
    )

    checks.append({
        "check": "living_touches_front_bottom",
        "passed": living_front,
    })

    if not living_front:
        failures.append({
            "rule": "living_not_on_front_bottom_boundary",
        })


    entrance_ok = (
        main_entrance["x0"]
        >= living["x0"] - EPS
        and
        main_entrance["x1"]
        <= living["x1"] + EPS
        and
        abs(
            main_entrance["y"]
            -
            living["y1"]
        )
        <= 1e-6
    )

    checks.append({
        "check": "main_entrance_direct_to_living",
        "passed": entrance_ok,
    })

    if not entrance_ok:
        failures.append({
            "rule": "main_entrance_not_on_living_front",
        })


    # --------------------------------------------------------
    # Balcony side
    # --------------------------------------------------------

    if balcony_id and balcony_id in partitions:
        balcony = partitions[balcony_id]

        side_ok = (
            abs(
                balcony["x1"]
                -
                footprint["x0"]
            )
            <= 1e-6
        )

        checks.append({
            "check": "balcony_on_left_bedroom_side",
            "passed": side_ok,
        })

        if not side_ok:
            failures.append({
                "rule": "balcony_not_on_left_exterior_side",
            })

        common_ids = _find_room_ids(
            complete_spec,
            "CommonRoom",
        )

        shared = any(
            rid in partitions
            and
            _shared_wall(
                partitions[rid],
                balcony,
            )
            for rid in common_ids
        )

        checks.append({
            "check": "balcony_shares_wall_with_common_bedroom",
            "passed": shared,
        })

        if not shared:
            failures.append({
                "rule": "balcony_not_connected_to_common_bedroom",
            })


    # --------------------------------------------------------
    # Every planned internal door must lie on a real wall.
    # --------------------------------------------------------

    for door in door_requirements:
        passed = bool(
            door.get("placed")
            and
            door.get("shared_wall_available")
        )

        checks.append({
            "check": "door_on_real_shared_wall",
            "door_code": door.get("door_code"),
            "from": door.get("from"),
            "to": door.get("to"),
            "passed": passed,
        })

        if not passed:
            failures.append({
                "rule": "door_not_placeable_on_real_shared_wall",
                "door_code": door.get("door_code"),
                "from": door.get("from"),
                "to": door.get("to"),
                "reason": door.get(
                    "failure_reason",
                    "unknown",
                ),
            })


    # --------------------------------------------------------
    # Every enclosed requested room must have at least one door.
    # Living is served by D0.
    # Balcony is also required to have its bedroom door.
    # Parking is exterior and does not require an internal door.
    # --------------------------------------------------------

    served = {living_id}

    for door in door_requirements:
        if not door.get("placed"):
            continue

        served.add(door["from"])
        served.add(door["to"])

    for room in complete_spec.get("rooms", []):
        if not isinstance(room, dict):
            continue

        room_id = room.get("id")
        room_type = room.get("type")

        if not room_id:
            continue

        if room_type == "Parking":
            continue

        if room_id not in partitions:
            continue

        passed = room_id in served

        checks.append({
            "check": "room_has_door_access",
            "room": room_id,
            "passed": passed,
        })

        if not passed:
            failures.append({
                "rule": "room_without_door_access",
                "room": room_id,
                "type": room_type,
            })


    return {
        "success": len(failures) == 0,
        "checks": checks,
        "failures": failures,
        "warnings": warnings,
    }


# ============================================================
# PUBLIC FUNCTION
# ============================================================

def construct_entrance_aware_partition_v1(
    partition_result: Dict[str, Any],
    complete_spec: Dict,
    main_door_width_ft: float = 3.5,
) -> Dict[str, Any]:

    """
    Add main entrance + physically valid internal door geometry
    to the already-correct Architectural Partition V1.

    NO room geometry is moved or resized.
    """

    if not isinstance(partition_result, dict):
        raise TypeError(
            "partition_result must be a dictionary."
        )

    if not partition_result.get("success", False):
        raise ValueError(
            "Architectural Partition V1 must pass before "
            "door planning."
        )

    plot = complete_spec.get("plot")

    if not isinstance(plot, dict):
        raise ValueError(
            "complete_spec must contain plot."
        )

    footprint = _copy_rect(
        partition_result["footprint"]
    )

    partitions = {
        room_id: _copy_rect(rect)
        for room_id, rect
        in partition_result["partitions"].items()
    }

    living_ids = _find_room_ids(
        complete_spec,
        "LivingRoom",
    )

    if len(living_ids) != 1:
        raise ValueError(
            "Exactly one LivingRoom is required."
        )

    living_id = living_ids[0]

    if living_id not in partitions:
        raise ValueError(
            "LivingRoom is missing from partition."
        )


    # --------------------------------------------------------
    # D0 MAIN ENTRANCE
    # --------------------------------------------------------

    main_entrance = _construct_main_entrance(
        living_id=living_id,
        living_rect=partitions[living_id],
        footprint=footprint,
        plot=plot,
        door_width_ft=main_door_width_ft,
    )


    # --------------------------------------------------------
    # KEEP SIDE BALCONY EXACTLY WHERE BASE PARTITION PUT IT
    # --------------------------------------------------------

    balcony_ids = _find_room_ids(
        complete_spec,
        "Balcony",
    )

    balcony_id = (
        balcony_ids[0]
        if balcony_ids
        else None
    )


    # --------------------------------------------------------
    # EFFECTIVE ROOM REGIONS
    # --------------------------------------------------------
    # Preserve the base partition's carved ownership geometry.
    # This is essential for the Master -> attached bathroom door:
    # the bathroom is inside the Master suite envelope, while the
    # Master's effective regions stop at the bathroom boundary.
    effective_regions = {
        room_id: [
            _copy_rect(piece)
            for piece in pieces
        ]
        for room_id, pieces
        in partition_result.get(
            "effective_regions",
            {},
        ).items()
    }


    # --------------------------------------------------------
    # INTERNAL DOORS
    # --------------------------------------------------------

    door_requirements = _build_door_requirements(
        complete_spec=complete_spec,
        partitions=partitions,
        effective_regions=effective_regions,
        living_id=living_id,
        balcony_id=balcony_id,
        plot=plot,
    )


    # --------------------------------------------------------
    # VALIDATION
    # --------------------------------------------------------

    validation = _validate_entrance_and_doors(
        partitions=partitions,
        living_id=living_id,
        balcony_id=balcony_id,
        footprint=footprint,
        main_entrance=main_entrance,
        door_requirements=door_requirements,
        complete_spec=complete_spec,
    )


    records = [
        {
            "rule": "front_bottom_main_entrance",
            "room": living_id,
            "door_code": "D0",
            "physical_width": main_entrance[
                "physical_width"
            ],
            "unit": plot["unit"],
            "direct_to_living": True,
        }
    ]

    for door in door_requirements:
        records.append({
            "rule": "real_shared_wall_door",
            "door_code": door.get("door_code"),
            "from": door.get("from"),
            "to": door.get("to"),
            "purpose": door.get("purpose"),
            "placed": door.get("placed", False),
        })


    return {
        "footprint": footprint,

        "zones": partition_result.get(
            "zones",
            {},
        ),

        "partitions": partitions,

        "effective_regions": effective_regions,

        "parking": partition_result.get(
            "parking",
            [],
        ),

        "physical_parking": partition_result.get(
            "physical_parking",
            [],
        ),

        "physical_rooms": partition_result.get(
            "physical_rooms",
            {},
        ),

        "main_entrance": main_entrance,

        "door_requirements": door_requirements,

        # Alias for later wall-cut / renderer stages.
        "doors": [
            main_entrance,
            *door_requirements,
        ],

        "orientation": {
            "front": "bottom",
            "front_direction": "positive_y",
            "back": "top",
            "back_direction": "negative_y",
            "main_entrance_room": living_id,
            "balcony_room": balcony_id,
        },

        "records": records,

        "validation": validation,

        "success": validation["success"],
    }

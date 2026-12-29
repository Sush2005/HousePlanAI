from __future__ import annotations

from typing import Dict, List, Tuple, Any

import torch


# ============================================================
# ARCHITECTURAL PARTITION V1 - FINAL ORIENTATION UPDATE
# ============================================================
#
# Coordinate system:
#   x: left -> right
#   y: back/top -> front/bottom
#
# Target:
#
#                  BACK / TOP
#
#   Kitchen | Dining | Pooja | Common Bath
#   ---------------------------------------
#   Bed 1   |      Living     | Master
#   Bed 2   |                 | + Attached Bath
#
#   Balcony on exterior LEFT side of Bed 2
#   Main entrance later on FRONT/BOTTOM of Living
#   Parking outside at FRONT/BOTTOM
#
# This module keeps the same public API:
#   construct_architectural_partition_v1(...)
#
# The V2.1 semantic geometry remains upstream guidance.
# This stage deterministically constructs the architectural
# partition requested by the user.
# ============================================================


EPS = 1e-8


# ============================================================
# BASIC HELPERS
# ============================================================

def _room_map(
    slot_to_room: Dict,
) -> Tuple[Dict[str, int], Dict[int, Dict]]:

    id_to_slot = {}
    slot_to_info = {}

    for key, room in slot_to_room.items():

        try:
            slot = int(key)
        except Exception:
            continue

        if not isinstance(room, dict):
            continue

        room_id = room.get("id")

        if room_id is None:
            continue

        id_to_slot[room_id] = slot
        slot_to_info[slot] = room

    return id_to_slot, slot_to_info


def _active_room_ids(
    room_mask: torch.Tensor,
    slot_to_room: Dict,
) -> List[str]:

    if room_mask.ndim == 2:
        mask = room_mask[0]
    else:
        mask = room_mask

    _, slot_to_info = _room_map(
        slot_to_room
    )

    result = []

    for slot in range(mask.shape[0]):

        if not bool(mask[slot]):
            continue

        room = slot_to_info.get(slot)

        if room is None:
            continue

        room_id = room.get("id")

        if room_id:
            result.append(room_id)

    return result


def _room_by_id(
    complete_spec: Dict,
) -> Dict[str, Dict]:

    result = {}

    for room in complete_spec.get(
        "rooms",
        [],
    ):

        if not isinstance(room, dict):
            continue

        room_id = room.get("id")

        if room_id:
            result[room_id] = room

    return result


def _rect(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> Dict[str, float]:

    return {
        "x0": float(x0),
        "y0": float(y0),
        "x1": float(x1),
        "y1": float(y1),
    }


def _width(
    rect: Dict[str, float],
) -> float:

    return (
        rect["x1"]
        -
        rect["x0"]
    )


def _height(
    rect: Dict[str, float],
) -> float:

    return (
        rect["y1"]
        -
        rect["y0"]
    )


def _area(
    rect: Dict[str, float],
) -> float:

    return max(
        0.0,
        _width(rect),
    ) * max(
        0.0,
        _height(rect),
    )


def _inside(
    inner: Dict[str, float],
    outer: Dict[str, float],
    tol: float = 1e-7,
) -> bool:

    return (
        inner["x0"] >= outer["x0"] - tol
        and
        inner["y0"] >= outer["y0"] - tol
        and
        inner["x1"] <= outer["x1"] + tol
        and
        inner["y1"] <= outer["y1"] + tol
    )


def _positive_overlap(
    a0: float,
    a1: float,
    b0: float,
    b1: float,
) -> float:

    return max(
        0.0,
        min(a1, b1)
        -
        max(a0, b0),
    )


def _overlap_area(
    a: Dict[str, float],
    b: Dict[str, float],
) -> float:

    ox = _positive_overlap(
        a["x0"],
        a["x1"],
        b["x0"],
        b["x1"],
    )

    oy = _positive_overlap(
        a["y0"],
        a["y1"],
        b["y0"],
        b["y1"],
    )

    return ox * oy


def _shared_wall(
    a: Dict[str, float],
    b: Dict[str, float],
    tol: float = 1e-6,
) -> bool:

    vertical = (
        (
            abs(
                a["x1"]
                -
                b["x0"]
            )
            <= tol
            or
            abs(
                b["x1"]
                -
                a["x0"]
            )
            <= tol
        )
        and
        _positive_overlap(
            a["y0"],
            a["y1"],
            b["y0"],
            b["y1"],
        )
        > tol
    )

    horizontal = (
        (
            abs(
                a["y1"]
                -
                b["y0"]
            )
            <= tol
            or
            abs(
                b["y1"]
                -
                a["y0"]
            )
            <= tol
        )
        and
        _positive_overlap(
            a["x0"],
            a["x1"],
            b["x0"],
            b["x1"],
        )
        > tol
    )

    return vertical or horizontal


# ============================================================
# ROOM CLASSIFICATION
# ============================================================

def _find_type(
    rooms: Dict[str, Dict],
    room_type: str,
) -> List[str]:

    return [
        room_id
        for room_id, room
        in rooms.items()
        if room.get("type")
        == room_type
    ]


def _attached_bathrooms(
    rooms: Dict[str, Dict],
) -> List[Tuple[str, str]]:

    result = []

    for room_id, room in rooms.items():

        if room.get("type") != "Bathroom":
            continue

        target = room.get(
            "attached_to"
        )

        if target:
            result.append(
                (
                    room_id,
                    target,
                )
            )

    return result


# ============================================================
# BUILDING FOOTPRINT
# ============================================================

def _construct_building_footprint(
    complete_spec: Dict,
) -> Dict[str, float]:

    """
    Compact building footprint.

    y0 = rear/back/top
    y1 = front/bottom

    Front site area is reserved for parking/access.
    """

    rooms = complete_spec.get(
        "rooms",
        [],
    )

    has_parking = any(
        isinstance(room, dict)
        and room.get("type") == "Parking"
        for room in rooms
    )

    has_balcony = any(
        isinstance(room, dict)
        and room.get("type") == "Balcony"
        for room in rooms
    )

    side_margin = 0.06

    # A small rear setback.
    rear_margin = (
        0.05
        if has_balcony
        else 0.06
    )

    # Reserve front site space for parking.
    front_reserve = (
        0.25
        if has_parking
        else 0.08
    )

    return _rect(
        side_margin,
        rear_margin,
        1.0 - side_margin,
        1.0 - front_reserve,
    )


# ============================================================
# MAIN ZONING
# ============================================================

def _construct_main_zones(
    footprint: Dict[str, float],
) -> Dict[str, Dict[str, float]]:

    """
    New orientation:

                BACK / TOP

          full-width rear service strip

        LEFT       CENTER        RIGHT
      bedrooms      living       master

               FRONT / BOTTOM

    The three lower zones completely tile the remaining
    footprint. There are no unassigned front corner gaps.
    """

    x0 = footprint["x0"]
    x1 = footprint["x1"]

    y0 = footprint["y0"]
    y1 = footprint["y1"]

    fw = x1 - x0
    fh = y1 - y0

    # Width split:
    # 29% bedrooms | 43% Living | 28% Master
    left_x = (
        x0
        +
        fw * 0.29
    )

    right_x = (
        x0
        +
        fw * 0.72
    )

    # Rear service zone = 28% of building depth.
    rear_service_y = (
        y0
        +
        fh * 0.28
    )

    zones = {

        "rear_service": _rect(
            x0,
            y0,
            x1,
            rear_service_y,
        ),

        "left_private": _rect(
            x0,
            rear_service_y,
            left_x,
            y1,
        ),

        "central_core": _rect(
            left_x,
            rear_service_y,
            right_x,
            y1,
        ),

        "right_private": _rect(
            right_x,
            rear_service_y,
            x1,
            y1,
        ),
    }

    return zones


# ============================================================
# ROOM PARTITION
# ============================================================

def _partition_rooms(
    complete_spec: Dict,
    footprint: Dict[str, float],
    zones: Dict[str, Dict[str, float]],
) -> Tuple[
    Dict[str, Dict[str, float]],
    List[Dict[str, Any]],
]:

    rooms = _room_by_id(
        complete_spec
    )

    partitions = {}
    records = []

    living_ids = _find_type(
        rooms,
        "LivingRoom",
    )

    master_ids = _find_type(
        rooms,
        "MasterRoom",
    )

    common_ids = _find_type(
        rooms,
        "CommonRoom",
    )

    kitchen_ids = _find_type(
        rooms,
        "Kitchen",
    )

    dining_ids = _find_type(
        rooms,
        "DiningRoom",
    )

    bathroom_ids = _find_type(
        rooms,
        "Bathroom",
    )

    pooja_ids = _find_type(
        rooms,
        "PoojaRoom",
    )

    storage_ids = _find_type(
        rooms,
        "Storage",
    )

    balcony_ids = _find_type(
        rooms,
        "Balcony",
    )

    attached_pairs = _attached_bathrooms(
        rooms
    )

    attached_bath_ids = {
        bath_id
        for bath_id, _
        in attached_pairs
    }

    common_bath_ids = [
        room_id
        for room_id
        in bathroom_ids
        if room_id
        not in attached_bath_ids
    ]

    left = zones[
        "left_private"
    ]

    center = zones[
        "central_core"
    ]

    right = zones[
        "right_private"
    ]

    rear = zones[
        "rear_service"
    ]


    # ========================================================
    # 1. LIVING ROOM
    #    CENTER + FRONT
    # ========================================================

    if living_ids:

        living_id = living_ids[0]

        partitions[
            living_id
        ] = _rect(
            center["x0"],
            center["y0"],
            center["x1"],
            center["y1"],
        )

        records.append(
            {
                "rule":
                    "front_central_living",

                "room":
                    living_id,
            }
        )


    # ========================================================
    # 2. COMMON BEDROOMS
    #    LEFT OF LIVING
    # ========================================================

    if common_ids:

        count = len(
            common_ids
        )

        zone_h = _height(
            left
        )

        each_h = (
            zone_h
            /
            count
        )

        for index, room_id in enumerate(
            common_ids
        ):

            ry0 = (
                left["y0"]
                +
                index * each_h
            )

            if (
                index
                ==
                count - 1
            ):
                ry1 = left["y1"]

            else:
                ry1 = (
                    left["y0"]
                    +
                    (index + 1)
                    * each_h
                )

            partitions[
                room_id
            ] = _rect(
                left["x0"],
                ry0,
                left["x1"],
                ry1,
            )

            records.append(
                {
                    "rule":
                        "left_common_bedroom",

                    "room":
                        room_id,

                    "index":
                        index,
                }
            )


    # ========================================================
    # 3. MASTER BEDROOM SUITE
    #    RIGHT OF LIVING
    # ========================================================

    if master_ids:

        master_id = master_ids[0]

        master_zone = _rect(
            right["x0"],
            right["y0"],
            right["x1"],
            right["y1"],
        )

        partitions[
            master_id
        ] = master_zone

        attached_for_master = None

        for bath_id, target_id in attached_pairs:

            if target_id == master_id:
                attached_for_master = bath_id
                break

        if attached_for_master:

            zone_w = _width(
                master_zone
            )

            zone_h = _height(
                master_zone
            )

            # Bathroom carved into the front/right corner.
            bath_w = (
                zone_w
                * 0.48
            )

            bath_h = (
                zone_h
                * 0.30
            )

            bathroom_rect = _rect(
                master_zone["x1"]
                - bath_w,

                master_zone["y1"]
                - bath_h,

                master_zone["x1"],

                master_zone["y1"],
            )

            partitions[
                attached_for_master
            ] = bathroom_rect

            records.append(
                {
                    "rule":
                        "right_master_suite",

                    "bedroom":
                        master_id,

                    "bathroom":
                        attached_for_master,

                    "bathroom_carved_inside_suite":
                        True,
                }
            )

        else:

            records.append(
                {
                    "rule":
                        "right_master_bedroom",

                    "room":
                        master_id,
                }
            )


    # ========================================================
    # 4. REAR SERVICE ROOMS
    #
    #    Kitchen | Dining | Pooja | Common Bath | Storage
    #
    #    These rooms tile the entire rear strip.
    # ========================================================

    service_rooms = []

    if kitchen_ids:
        service_rooms.append(
            (
                kitchen_ids[0],
                "Kitchen",
            )
        )

    if dining_ids:
        service_rooms.append(
            (
                dining_ids[0],
                "DiningRoom",
            )
        )

    for room_id in pooja_ids:
        service_rooms.append(
            (
                room_id,
                "PoojaRoom",
            )
        )

    for room_id in common_bath_ids:
        service_rooms.append(
            (
                room_id,
                "Bathroom",
            )
        )

    for room_id in storage_ids:
        service_rooms.append(
            (
                room_id,
                "Storage",
            )
        )

    if service_rooms:

        # Kitchen and Dining receive more width.
        weights = []

        for _, room_type in service_rooms:

            if room_type == "Kitchen":
                weight = 1.35

            elif room_type == "DiningRoom":
                weight = 1.55

            elif room_type == "PoojaRoom":
                weight = 0.65

            elif room_type == "Bathroom":
                weight = 0.70

            elif room_type == "Storage":
                weight = 0.65

            else:
                weight = 1.0

            weights.append(
                weight
            )

        total_weight = sum(
            weights
        )

        current_x = rear[
            "x0"
        ]

        rear_width = _width(
            rear
        )

        for index, (
            room_id,
            room_type,
        ) in enumerate(
            service_rooms
        ):

            fraction = (
                weights[index]
                /
                total_weight
            )

            if (
                index
                ==
                len(service_rooms) - 1
            ):

                next_x = rear[
                    "x1"
                ]

            else:

                next_x = (
                    current_x
                    +
                    rear_width
                    * fraction
                )

            partitions[
                room_id
            ] = _rect(
                current_x,
                rear["y0"],
                next_x,
                rear["y1"],
            )

            records.append(
                {
                    "rule":
                        "rear_service_room",

                    "room":
                        room_id,

                    "type":
                        room_type,
                }
            )

            current_x = next_x


    # ========================================================
    # 5. BALCONY
    #    OUTSIDE LEFT SIDE OF BEDROOM 2
    # ========================================================

    if (
        balcony_ids
        and
        common_ids
    ):

        balcony_id = balcony_ids[0]

        # Last CommonRoom is the front/lower bedroom.
        target_id = common_ids[-1]

        target = partitions[
            target_id
        ]

        # Exterior projection toward the left side.
        balcony_depth = min(
            0.055,
            footprint["x0"],
        )

        if balcony_depth < 0.025:
            balcony_depth = 0.025

        target_h = _height(
            target
        )

        balcony_length = min(
            target_h * 0.62,
            0.16,
        )

        cy = (
            target["y0"]
            +
            target["y1"]
        ) / 2.0

        by0 = max(
            target["y0"],
            cy
            -
            balcony_length / 2.0,
        )

        by1 = min(
            target["y1"],
            cy
            +
            balcony_length / 2.0,
        )

        balcony = _rect(
            max(
                0.0,
                footprint["x0"]
                -
                balcony_depth,
            ),

            by0,

            footprint["x0"],

            by1,
        )

        partitions[
            balcony_id
        ] = balcony

        records.append(
            {
                "rule":
                    "side_balcony",

                "room":
                    balcony_id,

                "attached_to":
                    target_id,

                "side":
                    "left",
            }
        )


    return (
        partitions,
        records,
    )


# ============================================================
# MASTER SUITE OWNERSHIP
# ============================================================

def _construct_effective_regions(
    partitions: Dict[
        str,
        Dict[str, float],
    ],
    complete_spec: Dict,
) -> Dict[str, List[Dict[str, float]]]:

    """
    Master partition is the complete suite envelope.

    The attached bathroom is carved from the front/right
    corner. Therefore the effective Master bedroom floor area
    is represented by two non-overlapping rectangular pieces.
    """

    rooms = _room_by_id(
        complete_spec
    )

    regions = {}

    attached_pairs = _attached_bathrooms(
        rooms
    )

    bath_to_target = {
        bath_id: target_id
        for bath_id, target_id
        in attached_pairs
    }

    target_to_bath = {}

    for bath_id, target_id in attached_pairs:

        target_to_bath[
            target_id
        ] = bath_id


    for room_id, rect in partitions.items():

        # Attached bathroom owns its rectangle.
        if room_id in bath_to_target:

            regions[
                room_id
            ] = [
                rect.copy()
            ]

            continue


        # Bedroom suite minus attached bathroom.
        if room_id in target_to_bath:

            bath_id = target_to_bath[
                room_id
            ]

            bath = partitions.get(
                bath_id
            )

            if bath is None:

                regions[
                    room_id
                ] = [
                    rect.copy()
                ]

                continue

            pieces = []

            # Full upper/back strip.
            if (
                bath["y0"]
                >
                rect["y0"]
                + EPS
            ):

                pieces.append(
                    _rect(
                        rect["x0"],
                        rect["y0"],
                        rect["x1"],
                        bath["y0"],
                    )
                )

            # Left-side strip beside the bathroom.
            if (
                bath["x0"]
                >
                rect["x0"]
                + EPS
            ):

                pieces.append(
                    _rect(
                        rect["x0"],
                        bath["y0"],
                        bath["x0"],
                        rect["y1"],
                    )
                )

            regions[
                room_id
            ] = pieces

            continue


        regions[
            room_id
        ] = [
            rect.copy()
        ]


    return regions


# ============================================================
# PARKING
# ============================================================

def _construct_parking(
    complete_spec: Dict,
    footprint: Dict[str, float],
) -> List[Dict[str, Any]]:

    rooms = _room_by_id(
        complete_spec
    )

    parking_ids = _find_type(
        rooms,
        "Parking",
    )

    result = []

    if not parking_ids:
        return result

    available_depth = (
        1.0
        -
        footprint["y1"]
    )

    if available_depth <= 0:
        return result

    parking_width = min(
        0.38,
        _width(
            footprint
        )
        * 0.46,
    )

    parking_depth = min(
        available_depth
        * 0.82,
        0.20,
    )

    # Keep parking at the front-left.
    x0 = footprint[
        "x0"
    ]

    y0 = footprint[
        "y1"
    ]

    parking_rect = _rect(
        x0,
        y0,
        x0 + parking_width,
        y0 + parking_depth,
    )

    result.append(
        {
            "id":
                parking_ids[0],

            "type":
                "Parking",

            "rect":
                parking_rect,
        }
    )

    return result


# ============================================================
# VALIDATION
# ============================================================

def _validate_partition(
    partitions: Dict[
        str,
        Dict[str, float],
    ],
    effective_regions: Dict[
        str,
        List[Dict[str, float]],
    ],
    footprint: Dict[str, float],
    complete_spec: Dict,
) -> Dict[str, Any]:

    rooms = _room_by_id(
        complete_spec
    )

    failures = []
    warnings = []
    checks = []


    # --------------------------------------------------------
    # Requested non-parking rooms must exist.
    # --------------------------------------------------------

    for room_id, room in rooms.items():

        room_type = room.get(
            "type"
        )

        if room_type == "Parking":
            continue

        passed = (
            room_id
            in partitions
        )

        checks.append(
            {
                "check":
                    "room_present",

                "room":
                    room_id,

                "passed":
                    passed,
            }
        )

        if not passed:

            failures.append(
                {
                    "rule":
                        "missing_room",

                    "room":
                        room_id,

                    "type":
                        room_type,
                }
            )


    # --------------------------------------------------------
    # Positive room areas.
    # --------------------------------------------------------

    for room_id, pieces in effective_regions.items():

        total_area = sum(
            _area(piece)
            for piece in pieces
        )

        if total_area <= EPS:

            failures.append(
                {
                    "rule":
                        "zero_area",

                    "room":
                        room_id,
                }
            )


    # --------------------------------------------------------
    # Interior containment.
    # Balcony is intentionally outside the footprint.
    # --------------------------------------------------------

    for room_id, rect in partitions.items():

        room = rooms.get(
            room_id,
            {},
        )

        room_type = room.get(
            "type"
        )

        if room_type == "Balcony":
            continue

        if not _inside(
            rect,
            footprint,
        ):

            failures.append(
                {
                    "rule":
                        "outside_building_footprint",

                    "room":
                        room_id,
                }
            )


    # --------------------------------------------------------
    # Kitchen / Bathroom overlap forbidden.
    # --------------------------------------------------------

    kitchen_ids = _find_type(
        rooms,
        "Kitchen",
    )

    bathroom_ids = _find_type(
        rooms,
        "Bathroom",
    )

    for kitchen_id in kitchen_ids:

        for bath_id in bathroom_ids:

            if (
                kitchen_id
                not in effective_regions
                or
                bath_id
                not in effective_regions
            ):
                continue

            overlap = 0.0

            for kr in effective_regions[
                kitchen_id
            ]:

                for br in effective_regions[
                    bath_id
                ]:

                    overlap += _overlap_area(
                        kr,
                        br,
                    )

            if overlap > 1e-7:

                failures.append(
                    {
                        "rule":
                            "kitchen_bath_overlap",

                        "kitchen":
                            kitchen_id,

                        "bathroom":
                            bath_id,

                        "overlap_area":
                            overlap,
                    }
                )


    # --------------------------------------------------------
    # Attached bathroom must be inside Master suite envelope.
    # --------------------------------------------------------

    for bath_id, target_id in _attached_bathrooms(
        rooms
    ):

        bath = partitions.get(
            bath_id
        )

        target = partitions.get(
            target_id
        )

        if (
            bath is None
            or
            target is None
        ):
            continue

        if not _inside(
            bath,
            target,
        ):

            failures.append(
                {
                    "rule":
                        "attached_bath_not_inside_suite",

                    "bathroom":
                        bath_id,

                    "bedroom":
                        target_id,
                }
            )


    # --------------------------------------------------------
    # Kitchen and Dining should share wall.
    # --------------------------------------------------------

    dining_ids = _find_type(
        rooms,
        "DiningRoom",
    )

    if (
        kitchen_ids
        and
        dining_ids
    ):

        kitchen = partitions.get(
            kitchen_ids[0]
        )

        dining = partitions.get(
            dining_ids[0]
        )

        passed = (
            kitchen is not None
            and
            dining is not None
            and
            _shared_wall(
                kitchen,
                dining,
            )
        )

        checks.append(
            {
                "check":
                    "kitchen_dining_shared_wall",

                "passed":
                    passed,
            }
        )

        if not passed:

            warnings.append(
                {
                    "rule":
                        "kitchen_dining_not_shared_wall",

                    "kitchen":
                        kitchen_ids[0],

                    "dining":
                        dining_ids[0],
                }
            )


    # --------------------------------------------------------
    # Living must touch FRONT/BOTTOM building boundary.
    # --------------------------------------------------------

    living_ids = _find_type(
        rooms,
        "LivingRoom",
    )

    if (
        living_ids
        and
        living_ids[0]
        in partitions
    ):

        living = partitions[
            living_ids[0]
        ]

        passed = (
            abs(
                living["y1"]
                -
                footprint["y1"]
            )
            <= 1e-6
        )

        checks.append(
            {
                "check":
                    "living_touches_front_bottom",

                "passed":
                    passed,
            }
        )

        if not passed:

            failures.append(
                {
                    "rule":
                        "living_not_on_front_bottom",
                }
            )


    # --------------------------------------------------------
    # Common bedrooms must be LEFT of Living.
    # --------------------------------------------------------

    common_ids = _find_type(
        rooms,
        "CommonRoom",
    )

    if (
        living_ids
        and
        living_ids[0]
        in partitions
    ):

        living = partitions[
            living_ids[0]
        ]

        for room_id in common_ids:

            if room_id not in partitions:
                continue

            room_rect = partitions[
                room_id
            ]

            passed = (
                room_rect["x1"]
                <=
                living["x0"]
                + 1e-6
            )

            checks.append(
                {
                    "check":
                        "common_bedroom_left_of_living",

                    "room":
                        room_id,

                    "passed":
                        passed,
                }
            )

            if not passed:

                failures.append(
                    {
                        "rule":
                            "common_bedroom_not_left_of_living",

                        "room":
                            room_id,
                    }
                )


    # --------------------------------------------------------
    # Master must be RIGHT of Living.
    # --------------------------------------------------------

    master_ids = _find_type(
        rooms,
        "MasterRoom",
    )

    if (
        living_ids
        and
        master_ids
        and
        living_ids[0]
        in partitions
        and
        master_ids[0]
        in partitions
    ):

        living = partitions[
            living_ids[0]
        ]

        master = partitions[
            master_ids[0]
        ]

        passed = (
            master["x0"]
            >=
            living["x1"]
            - 1e-6
        )

        checks.append(
            {
                "check":
                    "master_right_of_living",

                "passed":
                    passed,
            }
        )

        if not passed:

            failures.append(
                {
                    "rule":
                        "master_not_right_of_living",
                }
            )


    # --------------------------------------------------------
    # Rear service rooms must be behind Living.
    # --------------------------------------------------------

    rear_types = {
        "Kitchen",
        "DiningRoom",
        "PoojaRoom",
    }

    for room_id, room in rooms.items():

        room_type = room.get(
            "type"
        )

        is_common_bath = (
            room_type == "Bathroom"
            and
            not room.get("attached_to")
        )

        if (
            room_type not in rear_types
            and
            not is_common_bath
        ):
            continue

        if room_id not in partitions:
            continue

        if (
            not living_ids
            or
            living_ids[0]
            not in partitions
        ):
            continue

        room_rect = partitions[
            room_id
        ]

        living = partitions[
            living_ids[0]
        ]

        passed = (
            room_rect["y1"]
            <=
            living["y0"]
            + 1e-6
        )

        checks.append(
            {
                "check":
                    "rear_service_behind_living",

                "room":
                    room_id,

                "passed":
                    passed,
            }
        )

        if not passed:

            failures.append(
                {
                    "rule":
                        "service_room_not_at_back",

                    "room":
                        room_id,
                }
            )


    # --------------------------------------------------------
    # Balcony must be on exterior LEFT side and physically
    # share wall with a CommonRoom.
    # --------------------------------------------------------

    balcony_ids = _find_type(
        rooms,
        "Balcony",
    )

    if (
        balcony_ids
        and
        balcony_ids[0]
        in partitions
    ):

        balcony = partitions[
            balcony_ids[0]
        ]

        left_side = (
            abs(
                balcony["x1"]
                -
                footprint["x0"]
            )
            <= 1e-6
        )

        shared_common = any(
            room_id in partitions
            and
            _shared_wall(
                partitions[room_id],
                balcony,
            )
            for room_id
            in common_ids
        )

        checks.append(
            {
                "check":
                    "balcony_on_left_side",

                "passed":
                    left_side,
            }
        )

        checks.append(
            {
                "check":
                    "balcony_shares_wall_with_common_bedroom",

                "passed":
                    shared_common,
            }
        )

        if not left_side:

            failures.append(
                {
                    "rule":
                        "balcony_not_on_left_side",
                }
            )

        if not shared_common:

            failures.append(
                {
                    "rule":
                        "balcony_not_attached_to_common_bedroom",
                }
            )


    return {
        "success":
            len(failures) == 0,

        "failures":
            failures,

        "warnings":
            warnings,

        "checks":
            checks,
    }


# ============================================================
# PHYSICAL DIMENSIONS
# ============================================================

def _physicalize(
    rect: Dict[str, float],
    plot: Dict,
) -> Dict[str, float]:

    plot_width = float(
        plot["width"]
    )

    plot_length = float(
        plot["length"]
    )

    return {
        "x0":
            rect["x0"]
            * plot_width,

        "y0":
            rect["y0"]
            * plot_length,

        "x1":
            rect["x1"]
            * plot_width,

        "y1":
            rect["y1"]
            * plot_length,

        "width":
            _width(rect)
            * plot_width,

        "length":
            _height(rect)
            * plot_length,

        "area":
            _area(rect)
            * plot_width
            * plot_length,

        "unit":
            plot["unit"],
    }


# ============================================================
# PUBLIC FUNCTION
# ============================================================

def construct_architectural_partition_v1(
    final_geometry: torch.Tensor,
    room_mask: torch.Tensor,
    complete_spec: Dict,
    slot_to_room: Dict,
    architectural_spaces=None,
) -> Dict[str, Any]:

    """
    Construct the compact architectural partition.

    Orientation:
        BACK  = top / smaller y
        FRONT = bottom / larger y

    Room organization:
        rear    -> Kitchen, Dining, Pooja, Common Bath
        left    -> Common bedrooms
        center  -> Living
        right   -> Master + Attached Bathroom
        exterior left -> Balcony
        exterior front -> Parking

    The function signature is intentionally unchanged so the
    existing test and downstream pipeline can keep importing it.
    """

    if not isinstance(
        complete_spec,
        dict,
    ):
        raise TypeError(
            "complete_spec must be a dictionary."
        )

    plot = complete_spec.get(
        "plot"
    )

    if not isinstance(
        plot,
        dict,
    ):
        raise ValueError(
            "complete_spec must contain plot information."
        )

    active_ids = _active_room_ids(
        room_mask,
        slot_to_room,
    )

    footprint = (
        _construct_building_footprint(
            complete_spec
        )
    )

    zones = (
        _construct_main_zones(
            footprint
        )
    )

    (
        partitions,
        records,
    ) = _partition_rooms(
        complete_spec,
        footprint,
        zones,
    )

    effective_regions = (
        _construct_effective_regions(
            partitions,
            complete_spec,
        )
    )

    parking = (
        _construct_parking(
            complete_spec,
            footprint,
        )
    )

    validation = (
        _validate_partition(
            partitions,
            effective_regions,
            footprint,
            complete_spec,
        )
    )


    # --------------------------------------------------------
    # Physical dimensions
    # --------------------------------------------------------

    physical_rooms = {}

    for room_id, rect in partitions.items():

        physical_rooms[
            room_id
        ] = _physicalize(
            rect,
            plot,
        )


    physical_parking = []

    for item in parking:

        converted = dict(
            item
        )

        converted[
            "physical"
        ] = _physicalize(
            item["rect"],
            plot,
        )

        physical_parking.append(
            converted
        )


    return {
        "footprint":
            footprint,

        "zones":
            zones,

        "partitions":
            partitions,

        "effective_regions":
            effective_regions,

        "parking":
            parking,

        "physical_parking":
            physical_parking,

        "physical_rooms":
            physical_rooms,

        "records":
            records,

        "active_learned_rooms":
            active_ids,

        "orientation":
            {
                "front":
                    "bottom",

                "front_direction":
                    "positive_y",

                "back":
                    "top",

                "back_direction":
                    "negative_y",
            },

        "validation":
            validation,

        "success":
            validation[
                "success"
            ],
    }

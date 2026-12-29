
"""
HousePlan AI - Architectural Door Planner V2

Plans door openings using verified shared walls.
Does not modify room geometry.
"""

from collections import deque

from utils.architectural_accessibility_v2 import (
    analyze_architectural_accessibility,
    prepare_accessibility_rooms,
    find_privacy_aware_paths,
)


DOOR_PLANNER_VERSION = "2.0"

MAIN_DOOR_WIDTH = 36

DEFAULT_INTERNAL_DOOR_WIDTH = 32

BATHROOM_DOOR_WIDTH = 30


# ============================================================
# 1. SELECT REQUIRED DOOR CONNECTIONS
# ============================================================

def collect_required_door_connections(accessibility):

    pairs = set()

    for path in accessibility[
        "privacy_aware_paths"
    ].values():

        for first, second in zip(path, path[1:]):

            pairs.add(
                tuple(sorted((first, second)))
            )

    return sorted(pairs)


# ============================================================
# 2. DETERMINE DOOR WIDTH
# ============================================================

def determine_door_width(room_a, room_b):

    if "Bathroom" in (
        room_a["room_type"],
        room_b["room_type"],
    ):

        return BATHROOM_DOOR_WIDTH

    return DEFAULT_INTERNAL_DOOR_WIDTH


# ============================================================
# 3. CREATE AN OPENING WITHIN A WALL
# ============================================================

def create_door_opening(
    door_id,
    room_a,
    room_b,
    wall,
    width,
    door_type="internal",
):

    available = wall["end"] - wall["start"]

    if available < width:

        raise ValueError(
            f"Insufficient wall length: {door_id}"
        )

    opening_start = (
        wall["start"]
        + (available - width) // 2
    )

    opening_end = opening_start + width

    coordinate = wall["coordinate"]

    if wall["orientation"] == "horizontal":

        start_point = {
            "x": opening_start,
            "y": coordinate,
        }

        end_point = {
            "x": opening_end,
            "y": coordinate,
        }

    elif wall["orientation"] == "vertical":

        start_point = {
            "x": coordinate,
            "y": opening_start,
        }

        end_point = {
            "x": coordinate,
            "y": opening_end,
        }

    else:

        raise ValueError(
            "Invalid wall orientation."
        )

    return {
        "door_id": door_id,
        "door_type": door_type,
        "room_a": room_a,
        "room_b": room_b,
        "orientation": wall["orientation"],
        "coordinate": coordinate,
        "opening_start": opening_start,
        "opening_end": opening_end,
        "start_point": start_point,
        "end_point": end_point,
        "width_inches": width,
        "width_ft": width / 12,
        "wall_start": wall["start"],
        "wall_end": wall["end"],
        "swing_clearance_verified": False,
        "unit": "inch",
    }


# ============================================================
# 4. PLAN INTERNAL DOORS
# ============================================================

def plan_internal_doors(geometry, accessibility):

    rooms = prepare_accessibility_rooms(
        geometry
    )

    required_pairs = collect_required_door_connections(
        accessibility
    )

    doors = []

    for first, second in required_pairs:

        candidates = [
            wall
            for wall in accessibility["shared_walls"]
            if {
                wall["room_a"],
                wall["room_b"],
            } == {first, second}
            and wall["potential_door_boundary"]
        ]

        if not candidates:

            raise ValueError(
                f"No usable wall for {first}, {second}"
            )

        wall = max(
            candidates,
            key=lambda item: item[
                "shared_length_inches"
            ],
        )

        width = determine_door_width(
            rooms[first],
            rooms[second],
        )

        door = create_door_opening(
            f"door_{len(doors) + 1}",
            first,
            second,
            wall,
            width,
        )

        doors.append(door)

    return doors


# ============================================================
# 5. PLAN MAIN ENTRANCE
# ============================================================

def plan_main_entrance(accessibility):

    entrance = accessibility["preferred_entrance"]

    if entrance is None:

        raise ValueError(
            "No suitable entrance boundary."
        )

    door = create_door_opening(
        "main_entrance",
        "EXTERIOR",
        entrance["room_id"],
        entrance,
        MAIN_DOOR_WIDTH,
        door_type="main_entrance",
    )

    door["side"] = entrance["side"]

    door["outdoor_access_verified"] = False

    return door


# ============================================================
# 6. VERIFY ACTUAL PLANNED DOOR CONNECTIONS
# ============================================================

def verify_planned_doors(
    geometry,
    accessibility,
    internal_doors,
    main_entrance,
):

    rooms = prepare_accessibility_rooms(
        geometry
    )

    graph = {
        room_id: set()
        for room_id in rooms
    }

    allowed_pairs = {
        tuple(sorted((
            edge["room_a"],
            edge["room_b"],
        )))
        for edge in accessibility["allowed_edges"]
    }

    errors = []

    used_pairs = set()

    for door in internal_doors:

        first = door["room_a"]
        second = door["room_b"]

        pair = tuple(sorted((first, second)))

        if pair not in allowed_pairs:

            errors.append(
                f"Invalid door connection: {pair}"
            )

            continue

        if pair in used_pairs:

            errors.append(
                f"Duplicate door connection: {pair}"
            )

            continue

        used_pairs.add(pair)

        matching_walls = [
            wall
            for wall in accessibility["shared_walls"]
            if {
                wall["room_a"],
                wall["room_b"],
            } == {first, second}
            and wall["orientation"] == door["orientation"]
            and wall["coordinate"] == door["coordinate"]
            and wall["start"] <= door["opening_start"]
            and wall["end"] >= door["opening_end"]
        ]

        if not matching_walls:

            errors.append(
                f"Door outside shared wall: {pair}"
            )

            continue

        if (
            door["opening_end"] - door["opening_start"]
            != door["width_inches"]
            or door["width_inches"] <= 0
        ):

            errors.append(
                f"Invalid door width: {pair}"
            )

            continue

        graph[first].add(second)
        graph[second].add(first)

    living = main_entrance["room_b"]

    entrance_valid = any(
        candidate["room_id"] == living
        and candidate["side"] == main_entrance["side"]
        and candidate["orientation"]
            == main_entrance["orientation"]
        and candidate["coordinate"]
            == main_entrance["coordinate"]
        and candidate["start"]
            <= main_entrance["opening_start"]
        and candidate["end"]
            >= main_entrance["opening_end"]
        for candidate in accessibility["entrance_candidates"]
    )

    entrance_valid = (
        entrance_valid
        and main_entrance["room_a"] == "EXTERIOR"
        and main_entrance["opening_end"]
            - main_entrance["opening_start"]
            == MAIN_DOOR_WIDTH
        and main_entrance["width_inches"]
            == MAIN_DOOR_WIDTH
    )

    if not entrance_valid:

        errors.append("Invalid main entrance.")

    paths = (
        find_privacy_aware_paths(
            rooms,
            graph,
            living,
        )
        if living in rooms
        else {}
    )

    unreachable = sorted(
        set(rooms) - set(paths)
    )

    if unreachable:

        errors.append(
            "Unreachable rooms: "
            + ", ".join(unreachable)
        )

    return {
        "success": not errors,

        "errors": errors,

        "main_entrance_verified": entrance_valid,

        "door_connectivity_graph": {
            room_id: sorted(neighbours)
            for room_id, neighbours in graph.items()
        },

        "privacy_aware_door_paths": paths,

        "unreachable_rooms": unreachable,

        "all_rooms_connected_by_planned_doors": (
            not unreachable and not errors
        ),

        "door_accessibility_percentage": (
            len(paths) / len(rooms) * 100
        ),

        "swing_clearance_verified": False,

        "outdoor_access_verified": False,

        "architectural_usability_verified": False,
    }


# ============================================================
# 7. COMPLETE DOOR PLANNING
# ============================================================

def generate_architectural_doors(geometry):

    accessibility = (
        analyze_architectural_accessibility(
            geometry
        )
    )

    if not accessibility[
        "all_rooms_potentially_accessible"
    ]:

        return {
            "success": False,
            "status": "GEOMETRY_REPAIR_REQUIRED",
            "accessibility": accessibility,
            "internal_doors": [],
            "main_entrance": None,
            "doors_implemented": False,
        }

    internal_doors = plan_internal_doors(
        geometry,
        accessibility,
    )

    entrance = plan_main_entrance(
        accessibility
    )

    verification = verify_planned_doors(
        geometry,
        accessibility,
        internal_doors,
        entrance,
    )

    return {
        "version": DOOR_PLANNER_VERSION,

        "success": verification["success"],

        "status": (
            "DOOR_OPENINGS_PLANNED"
            if verification["success"]
            else "DOOR_VERIFICATION_FAILED"
        ),

        "internal_doors": internal_doors,

        "main_entrance": entrance,

        "internal_door_count": len(internal_doors),

        "total_door_count": len(internal_doors) + 1,

        "verification": verification,

        "geometry_modified": False,

        "doors_implemented": verification["success"],

        "walls_rendered": False,

        "circulation_verified": False,

        "architectural_usability_verified": False,
    }

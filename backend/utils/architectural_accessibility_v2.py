"""
HousePlan AI - Architectural Accessibility V2

Analyzes potential room accessibility without
modifying the generated geometry.
"""

from collections import deque
from itertools import combinations
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    calculate_shared_boundaries,
)


ACCESSIBILITY_VERSION = "2.0"

MIN_SHARED_WALL = 36

DEFAULT_CIRCULATION_TYPES = {
    "LivingRoom",
    "DiningRoom",
}

BEDROOM_TYPES = {
    "MasterRoom",
    "CommonRoom",
}


# ============================================================
# 1. PREPARE ROOM GEOMETRY
# ============================================================

def prepare_accessibility_rooms(geometry):

    rooms = {}

    seen_ids = set()

    for room in geometry["rooms"]:

        room_id = room["room_id"]

        if room_id in seen_ids:
            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        seen_ids.add(room_id)

        if room["is_outdoor_space"]:
            continue

        rectangle = deepcopy(
            room["geometry_inches"]
        )

        for key in ("x", "y", "width", "length"):

            if type(rectangle[key]) is not int:
                raise ValueError(
                    f"Invalid integer geometry: {room_id}"
                )

        if (
            rectangle["width"] <= 0
            or rectangle["length"] <= 0
        ):
            raise ValueError(
                f"Invalid room dimensions: {room_id}"
            )

        rectangle["room_id"] = room_id

        rectangle["x_end"] = (
            rectangle["x"] + rectangle["width"]
        )

        rectangle["y_end"] = (
            rectangle["y"] + rectangle["length"]
        )

        rooms[room_id] = {
            "room_id": room_id,
            "room_type": room["room_type"],
            "attached_to": room.get("attached_to"),
            "rectangle": rectangle,
        }

    if not rooms:
        raise ValueError("No indoor rooms found.")

    return rooms


# ============================================================
# 2. VALIDATE BUILDING CONTAINMENT
# ============================================================

def validate_indoor_geometry(rooms, building):

    bx = building["x"]
    by = building["y"]

    bx_end = bx + building["width"]
    by_end = by + building["length"]

    if (
        building["width"] <= 0
        or building["length"] <= 0
    ):
        raise ValueError("Invalid building dimensions.")

    for room_id, room in rooms.items():

        r = room["rectangle"]

        if not (
            r["x"] >= bx
            and r["y"] >= by
            and r["x_end"] <= bx_end
            and r["y_end"] <= by_end
        ):
            raise ValueError(
                f"Room outside building: {room_id}"
            )

    for first, second in combinations(rooms, 2):

        a = rooms[first]["rectangle"]
        b = rooms[second]["rectangle"]

        overlap_x = (
            min(a["x_end"], b["x_end"])
            - max(a["x"], b["x"])
        )

        overlap_y = (
            min(a["y_end"], b["y_end"])
            - max(a["y"], b["y"])
        )

        if overlap_x > 0 and overlap_y > 0:

            raise ValueError(
                f"Overlapping rooms: {first}, {second}"
            )


# ============================================================
# 3. DETECT SHARED WALLS
# ============================================================

def detect_shared_room_walls(
    rooms,
    minimum=MIN_SHARED_WALL,
):

    shared_walls = []

    for first, second in combinations(rooms, 2):

        a = rooms[first]["rectangle"]
        b = rooms[second]["rectangle"]

        # Reuse existing solver boundary detection.

        contact = calculate_shared_boundaries(
            a,
            b,
            minimum=minimum,
        )

        # Derive exact wall segments from coordinates.
        # This avoids depending on undocumented
        # keys in the existing contact response.

        candidates = []

        if a["x_end"] == b["x"]:

            candidates.append((
                "vertical",
                a["x_end"],
                max(a["y"], b["y"]),
                min(a["y_end"], b["y_end"]),
            ))

        if b["x_end"] == a["x"]:

            candidates.append((
                "vertical",
                a["x"],
                max(a["y"], b["y"]),
                min(a["y_end"], b["y_end"]),
            ))

        if a["y_end"] == b["y"]:

            candidates.append((
                "horizontal",
                a["y_end"],
                max(a["x"], b["x"]),
                min(a["x_end"], b["x_end"]),
            ))

        if b["y_end"] == a["y"]:

            candidates.append((
                "horizontal",
                a["y"],
                max(a["x"], b["x"]),
                min(a["x_end"], b["x_end"]),
            ))

        for orientation, coordinate, start, end in candidates:

            length = end - start

            if length <= 0:
                continue

            shared_walls.append({
                "room_a": first,
                "room_b": second,
                "orientation": orientation,
                "coordinate": coordinate,
                "start": start,
                "end": end,
                "shared_length_inches": length,
                "shared_length_ft": length / 12,
                "potential_door_boundary": (
                    length >= minimum
                ),
                "solver_contact": contact,
            })

    return shared_walls


# ============================================================
# 4. ATTACHED BATHROOM RULES
# ============================================================

def is_attached_bathroom(room):

    return (
        room["room_type"] == "Bathroom"
        and room["attached_to"] is not None
    )


def is_connection_allowed(room_a, room_b):

    if is_attached_bathroom(room_a):

        return (
            room_a["attached_to"]
            == room_b["room_id"]
        )

    if is_attached_bathroom(room_b):

        return (
            room_b["attached_to"]
            == room_a["room_id"]
        )

    return True


# ============================================================
# 5. BUILD POTENTIAL CONNECTIVITY GRAPH
# ============================================================

def build_room_connectivity_graph(
    rooms,
    shared_walls,
):

    graph = {
        room_id: set()
        for room_id in rooms
    }

    allowed_edges = []

    blocked_edges = []

    for wall in shared_walls:

        if not wall["potential_door_boundary"]:
            continue

        first = wall["room_a"]
        second = wall["room_b"]

        if not is_connection_allowed(
            rooms[first],
            rooms[second],
        ):

            blocked_edges.append({
                "room_a": first,
                "room_b": second,
                "reason": (
                    "Attached bathroom privacy"
                ),
            })

            continue

        graph[first].add(second)
        graph[second].add(first)

        allowed_edges.append({
            "room_a": first,
            "room_b": second,
            "shared_length_inches": (
                wall["shared_length_inches"]
            ),
        })

    return {
        "graph": {
            room_id: sorted(neighbours)
            for room_id, neighbours in graph.items()
        },
        "allowed_edges": allowed_edges,
        "blocked_edges": blocked_edges,
    }


# ============================================================
# 6. FIND POTENTIAL MAIN ENTRANCES
# ============================================================

def find_main_entrance_candidates(
    rooms,
    building,
    minimum=MIN_SHARED_WALL,
):

    candidates = []

    bx = building["x"]
    by = building["y"]

    bx_end = bx + building["width"]
    by_end = by + building["length"]

    for room_id, room in rooms.items():

        if room["room_type"] != "LivingRoom":
            continue

        r = room["rectangle"]

        sides = []

        if r["y_end"] == by_end:

            sides.append((
                "front", "horizontal",
                r["y_end"], r["x"], r["x_end"]
            ))

        if r["x"] == bx:

            sides.append((
                "left", "vertical",
                r["x"], r["y"], r["y_end"]
            ))

        if r["x_end"] == bx_end:

            sides.append((
                "right", "vertical",
                r["x_end"], r["y"], r["y_end"]
            ))

        if r["y"] == by:

            sides.append((
                "rear", "horizontal",
                r["y"], r["x"], r["x_end"]
            ))

        for side, orientation, coordinate, start, end in sides:

            length = end - start

            if length < minimum:
                continue

            candidates.append({
                "room_id": room_id,
                "side": side,
                "orientation": orientation,
                "coordinate": coordinate,
                "start": start,
                "end": end,
                "available_length_inches": length,
                "preferred": side == "front",
                "outdoor_access_verified": False,
            })

    priority = {
        "front": 0,
        "left": 1,
        "right": 1,
        "rear": 2,
    }

    candidates.sort(
        key=lambda candidate: (
            priority[candidate["side"]],
            -candidate["available_length_inches"],
        )
    )

    return candidates


# ============================================================
# 7. GENERAL CONNECTIVITY BFS
# ============================================================

def find_geometrically_reachable_rooms(
    graph,
    start_room,
):

    visited = {start_room}

    queue = deque([start_room])

    while queue:

        current = queue.popleft()

        for neighbour in graph[current]:

            if neighbour in visited:
                continue

            visited.add(neighbour)
            queue.append(neighbour)

    return sorted(visited)


# ============================================================
# 8. PRIVACY-AWARE ACCESSIBILITY BFS
# ============================================================

def find_privacy_aware_paths(
    rooms,
    graph,
    start_room,
    circulation_types=None,
):

    if circulation_types is None:

        circulation_types = (
            DEFAULT_CIRCULATION_TYPES
        )

    paths = {
        start_room: [start_room]
    }

    queue = deque([start_room])

    while queue:

        current = queue.popleft()

        current_room = rooms[current]

        is_circulation = (
            current_room["room_type"]
            in circulation_types
        )

        for neighbour in graph[current]:

            if neighbour in paths:
                continue

            next_room = rooms[neighbour]

            # Public rooms can provide access
            # to other ordinary rooms.

            allowed = is_circulation

            # A bedroom can provide access to
            # its own attached bathroom only.

            if (
                current_room["room_type"]
                in BEDROOM_TYPES
                and is_attached_bathroom(next_room)
                and next_room["attached_to"] == current
            ):

                allowed = True

            if not allowed:
                continue

            paths[neighbour] = (
                paths[current] + [neighbour]
            )

            queue.append(neighbour)

    return paths


# ============================================================
# 9. ATTACHED BATHROOM VERIFICATION
# ============================================================

def evaluate_attached_bathrooms(
    rooms,
    graph,
    privacy_paths,
):

    results = []

    for room_id, room in rooms.items():

        if not is_attached_bathroom(room):
            continue

        owner = room["attached_to"]

        valid_owner = (
            owner in rooms
            and rooms[owner]["room_type"]
            in BEDROOM_TYPES
        )

        owner_connection = (
            valid_owner
            and owner in graph[room_id]
        )

        results.append({
            "bathroom_id": room_id,
            "attached_to": owner,
            "valid_owner": valid_owner,
            "owner_connection_available": (
                owner_connection
            ),
            "potentially_accessible": (
                room_id in privacy_paths
            ),
            "exclusive_owner_connection": (
                owner_connection
                and graph[room_id] == [owner]
            ),
        })

    return results


# ============================================================
# 10. COMPLETE ACCESSIBILITY ANALYSIS
# ============================================================

def analyze_architectural_accessibility(
    geometry,
    minimum=MIN_SHARED_WALL,
    circulation_types=None,
):

    if type(minimum) is not int or minimum <= 0:
        raise ValueError(
            "Minimum shared wall must be positive."
        )

    rooms = prepare_accessibility_rooms(
        geometry
    )

    building = geometry["building_footprint"]

    validate_indoor_geometry(
        rooms,
        building,
    )

    walls = detect_shared_room_walls(
        rooms,
        minimum,
    )

    connectivity = build_room_connectivity_graph(
        rooms,
        walls,
    )

    graph = connectivity["graph"]

    entrances = find_main_entrance_candidates(
        rooms,
        building,
        minimum,
    )

    living_rooms = [
        room_id
        for room_id, room in rooms.items()
        if room["room_type"] == "LivingRoom"
    ]

    if len(living_rooms) != 1:

        raise ValueError(
            "Exactly one living room is required."
        )

    start_room = living_rooms[0]

    geometric_reachability = (
        find_geometrically_reachable_rooms(
            graph,
            start_room,
        )
    )

    privacy_paths = find_privacy_aware_paths(
        rooms,
        graph,
        start_room,
        circulation_types,
    )

    unreachable = sorted(
        set(rooms) - set(privacy_paths)
    )

    disconnected = sorted(
        set(rooms) - set(geometric_reachability)
    )

    privacy_blocked = sorted(
        set(unreachable) - set(disconnected)
    )

    attachments = evaluate_attached_bathrooms(
        rooms,
        graph,
        privacy_paths,
    )

    attachments_valid = all(
        item["exclusive_owner_connection"]
        for item in attachments
    )

    potential_accessibility = (
        bool(entrances)
        and not unreachable
        and attachments_valid
    )

    recommendations = []

    if not entrances:

        recommendations.append(
            "Provide a suitable exterior boundary "
            "for the living room entrance."
        )

    for room_id in disconnected:

        recommendations.append(
            f"Create a usable connection for {room_id}."
        )

    for room_id in privacy_blocked:

        recommendations.append(
            f"Provide independent access to {room_id} "
            "from a common circulation space."
        )

    for attachment in attachments:

        if not attachment["exclusive_owner_connection"]:

            recommendations.append(
                "Repair attached bathroom connection: "
                + attachment["bathroom_id"]
            )

    return {
        "version": ACCESSIBILITY_VERSION,
        "success": True,

        "indoor_room_count": len(rooms),

        "minimum_shared_wall_inches": minimum,

        "shared_walls": walls,

        "connectivity_graph": graph,

        "allowed_edges": (
            connectivity["allowed_edges"]
        ),

        "blocked_edges": (
            connectivity["blocked_edges"]
        ),

        "entrance_candidates": entrances,

        "preferred_entrance": (
            entrances[0] if entrances else None
        ),

        "geometrically_reachable_rooms": (
            geometric_reachability
        ),

        "privacy_aware_paths": privacy_paths,

        "potentially_accessible_rooms": (
            sorted(privacy_paths)
        ),

        "unreachable_rooms": unreachable,

        "disconnected_rooms": disconnected,

        "privacy_blocked_rooms": privacy_blocked,

        "attached_bathrooms": attachments,

        "potential_accessibility_percentage": (
            len(privacy_paths) / len(rooms) * 100
        ),

        "all_rooms_potentially_accessible": (
            potential_accessibility
        ),

        "geometry_repair_required": (
            not potential_accessibility
        ),

        "recommendations": recommendations,

        "geometry_modified": False,

        "doors_generated": False,

        "circulation_verified": False,

        "architectural_usability_verified": False,
    }

"""
HousePlan AI - Architectural Wall Generator V2
"""

from collections import defaultdict
from copy import deepcopy
from itertools import combinations

WALL_GENERATOR_VERSION = "2.0"

DEFAULT_EXTERIOR_THICKNESS = 9.0
DEFAULT_INTERIOR_THICKNESS = 4.5
DEFAULT_JUNCTION_CLEARANCE = 6


def normalize_rectangle(record):

    g = record.get("geometry_inches", record)

    for key in ("x", "y", "width", "length"):
        if type(g[key]) is not int:
            raise ValueError(f"Expected integer inches: {key}")

    x, y = g["x"], g["y"]
    w, h = g["width"], g["length"]

    if min(x, y) < 0 or min(w, h) <= 0:
        raise ValueError("Invalid rectangle")

    return {
        "x": x,
        "y": y,
        "x_end": x + w,
        "y_end": y + h,
        "width": w,
        "length": h,
    }


def rectangles_overlap(a, b):

    return (
        max(a["x"], b["x"]) < min(a["x_end"], b["x_end"])
        and
        max(a["y"], b["y"]) < min(a["y_end"], b["y_end"])
    )


def contains_rectangle(a, b):

    return (
        a["x"] <= b["x"]
        and a["y"] <= b["y"]
        and a["x_end"] >= b["x_end"]
        and a["y_end"] >= b["y_end"]
    )


def prepare_wall_geometry(geometry):

    building = normalize_rectangle(
        geometry["building_footprint"]
    )

    rooms = {}
    seen_ids = set()

    for room in geometry["rooms"]:

        room_id = room["room_id"]

        if room_id in seen_ids:
            raise ValueError(f"Duplicate room: {room_id}")

        seen_ids.add(room_id)

        if room.get(
            "is_outdoor_space",
            room["room_type"] in ("Garden", "Parking")
        ):
            continue

        rectangle = normalize_rectangle(room)

        if not contains_rectangle(building, rectangle):
            raise ValueError(f"Room outside building: {room_id}")

        rooms[room_id] = rectangle

    if not rooms:
        raise ValueError("No indoor rooms")

    for a, b in combinations(rooms, 2):

        if rectangles_overlap(rooms[a], rooms[b]):
            raise ValueError(f"Overlapping rooms: {a}, {b}")

    return building, rooms


def collect_boundary_edges(rooms, building):

    edges = defaultdict(list)

    def add(orientation, coordinate, start, end, owner):

        edges[(orientation, coordinate)].append({
            "start": start,
            "end": end,
            "owner": owner,
        })

    for room_id, r in rooms.items():

        add("horizontal", r["y"],
            r["x"], r["x_end"], room_id)

        add("horizontal", r["y_end"],
            r["x"], r["x_end"], room_id)

        add("vertical", r["x"],
            r["y"], r["y_end"], room_id)

        add("vertical", r["x_end"],
            r["y"], r["y_end"], room_id)

    # Include the complete exterior footprint.

    b = building

    add("horizontal", b["y"],
        b["x"], b["x_end"], "EXTERIOR")

    add("horizontal", b["y_end"],
        b["x"], b["x_end"], "EXTERIOR")

    add("vertical", b["x"],
        b["y"], b["y_end"], "EXTERIOR")

    add("vertical", b["x_end"],
        b["y"], b["y_end"], "EXTERIOR")

    return edges


def extract_unique_walls(
    geometry,
    exterior_thickness=DEFAULT_EXTERIOR_THICKNESS,
    interior_thickness=DEFAULT_INTERIOR_THICKNESS,
):

    if not 0 < interior_thickness <= exterior_thickness:
        raise ValueError("Invalid wall thickness")

    building, rooms = prepare_wall_geometry(geometry)

    edges = collect_boundary_edges(rooms, building)

    walls = []

    for (orientation, coordinate), records in sorted(edges.items()):

        endpoints = sorted({
            point
            for record in records
            for point in (record["start"], record["end"])
        })

        for start, end in zip(endpoints, endpoints[1:]):

            owners = sorted({
                r["owner"]
                for r in records
                if r["start"] <= start
                and r["end"] >= end
            })

            if not owners:
                continue

            if len(owners) > 2:
                raise ValueError("Invalid wall ownership")

            exterior = "EXTERIOR" in owners

            walls.append({
                "wall_id": f"wall_{len(walls) + 1}",
                "wall_type": "exterior" if exterior else "interior",
                "orientation": orientation,
                "coordinate": coordinate,
                "start": start,
                "end": end,
                "length_inches": end - start,
                "owners": owners,
                "thickness_inches": (
                    exterior_thickness
                    if exterior
                    else interior_thickness
                ),
            })

    return walls


def collect_planned_doors(door_plan):

    if not door_plan.get("success"):
        raise ValueError("Door planning unsuccessful")

    if not door_plan.get("verification", {}).get("success"):
        raise ValueError("Door plan is not verified")

    doors = deepcopy(door_plan["internal_doors"])

    entrance = door_plan.get("main_entrance")

    if entrance is None:
        raise ValueError("Main entrance missing")

    doors.append(deepcopy(entrance))

    ids = [d["door_id"] for d in doors]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate door IDs")

    return doors


def validate_door_opening(door, wall):

    if door["orientation"] != wall["orientation"]:
        return False

    if door["coordinate"] != wall["coordinate"]:
        return False

    if set(wall["owners"]) != {
        door["room_a"], door["room_b"]
    }:
        return False

    start = door["opening_start"]
    end = door["opening_end"]

    if type(start) is not int or type(end) is not int:
        raise ValueError("Door coordinates must be integer inches")

    if end - start != door["width_inches"] or end <= start:
        raise ValueError("Invalid door width")

    return wall["start"] <= start < end <= wall["end"]


def assign_doors_to_walls(walls, doors):

    assignments = defaultdict(list)
    warnings = []

    for door in doors:

        matches = [
            wall for wall in walls
            if validate_door_opening(door, wall)
        ]

        if len(matches) != 1:
            raise ValueError(
                f"Door {door['door_id']} has "
                f"{len(matches)} matching walls"
            )

        wall = matches[0]

        assignments[wall["wall_id"]].append({
            "opening_id": door["door_id"],
            "opening_type": "door",
            "start": door["opening_start"],
            "end": door["opening_end"],
        })

        clearance = min(
            door["opening_start"] - wall["start"],
            wall["end"] - door["opening_end"],
        )

        if clearance < DEFAULT_JUNCTION_CLEARANCE:

            warnings.append(
                f"{door['door_id']}: only {clearance} inches "
                "of wall remains near a junction. "
                "Physical clearance requires review."
            )

    return assignments, warnings


def generate_window_candidates(
    walls,
    geometry,
    assignments,
):

    room_lookup = {
        r["room_id"]: r
        for r in geometry["rooms"]
    }

    preferred_widths = {
        "LivingRoom": 48,
        "MasterRoom": 48,
        "CommonRoom": 48,
        "Kitchen": 36,
        "DiningRoom": 36,
        "Bathroom": 24,
        "PoojaRoom": 24,
        "Storage": 24,
    }

    windows = []
    processed_rooms = set()

    for wall in sorted(
        walls,
        key=lambda w: w["length_inches"],
        reverse=True,
    ):

        if wall["wall_type"] != "exterior":
            continue

        owners = [
            r for r in wall["owners"]
            if r != "EXTERIOR"
        ]

        if len(owners) != 1:
            continue

        room_id = owners[0]

        if room_id in processed_rooms:
            continue

        # Conservative rule: avoid walls containing doors.

        if assignments.get(wall["wall_id"]):
            continue

        room_type = room_lookup[room_id]["room_type"]

        width = preferred_widths.get(room_type, 36)

        if wall["length_inches"] < width + 24:
            continue

        start = (wall["start"] + wall["end"] - width) // 2
        end = start + width

        window = {
            "window_id": f"window_{len(windows) + 1}",
            "wall_id": wall["wall_id"],
            "room_id": room_id,
            "orientation": wall["orientation"],
            "coordinate": wall["coordinate"],
            "opening_start": start,
            "opening_end": end,
            "width_inches": width,
            "candidate_only": True,
            "ventilation_verified": False,
        }

        windows.append(window)

        assignments[wall["wall_id"]].append({
            "opening_id": window["window_id"],
            "opening_type": "window",
            "start": start,
            "end": end,
        })

        processed_rooms.add(room_id)

    return windows


def split_wall_at_openings(wall, openings):

    openings = sorted(openings, key=lambda o: o["start"])

    segments = []
    cursor = wall["start"]

    def append_segment(start, end):

        if end <= start:
            return

        segment = deepcopy(wall)

        segment.update({
            "segment_id": (
                f"{wall['wall_id']}_segment_{len(segments) + 1}"
            ),
            "start": start,
            "end": end,
            "length_inches": end - start,
        })

        segments.append(segment)

    for opening in openings:

        start, end = opening["start"], opening["end"]

        if not cursor <= start < end <= wall["end"]:
            raise ValueError(
                f"Invalid or overlapping opening: {wall['wall_id']}"
            )

        append_segment(cursor, start)

        cursor = end

    append_segment(cursor, wall["end"])

    return segments


def verify_wall_openings(walls, segments, assignments):

    errors = []

    for wall in walls:

        wall_id = wall["wall_id"]

        parts = [
            s for s in segments
            if s["wall_id"] == wall_id
        ]

        openings = assignments.get(wall_id, [])

        intervals = sorted(
            [(s["start"], s["end"]) for s in parts]
            +
            [(o["start"], o["end"]) for o in openings]
        )

        cursor = wall["start"]

        for start, end in intervals:

            if start != cursor or end <= start:

                errors.append(
                    f"Wall coverage inconsistency: {wall_id}"
                )

            cursor = end

        if cursor != wall["end"]:
            errors.append(f"Incomplete wall coverage: {wall_id}")

        for segment in parts:

            for opening in openings:

                if max(
                    segment["start"], opening["start"]
                ) < min(
                    segment["end"], opening["end"]
                ):

                    errors.append(
                        f"Blocked opening: {opening['opening_id']}"
                    )

    # Check that no original walls overlap on the same axis.

    for a, b in combinations(walls, 2):

        if (
            a["orientation"] == b["orientation"]
            and a["coordinate"] == b["coordinate"]
            and max(a["start"], b["start"])
                < min(a["end"], b["end"])
        ):
            errors.append("Duplicate or overlapping wall")

    return {
        "success": not errors,
        "errors": errors,
        "wall_coverage_verified": not errors,
        "opening_consistency_verified": not errors,
        "wall_thickness_clearance_verified": False,
        "structural_safety_verified": False,
    }


def generate_architectural_walls(
    geometry,
    door_plan,
    include_windows=True,
    exterior_thickness=DEFAULT_EXTERIOR_THICKNESS,
    interior_thickness=DEFAULT_INTERIOR_THICKNESS,
):

    walls = extract_unique_walls(
        geometry,
        exterior_thickness,
        interior_thickness,
    )

    doors = collect_planned_doors(door_plan)

    assignments, warnings = assign_doors_to_walls(
        walls, doors
    )

    windows = []

    if include_windows:

        windows = generate_window_candidates(
            walls,
            geometry,
            assignments,
        )

    segments = []

    for wall in walls:

        segments.extend(
            split_wall_at_openings(
                wall,
                assignments.get(wall["wall_id"], []),
            )
        )

    verification = verify_wall_openings(
        walls, segments, assignments
    )

    if not verification["success"]:
        raise ValueError(str(verification["errors"]))

    return {
        "version": WALL_GENERATOR_VERSION,
        "success": True,
        "unit": "inch",
        "geometry_modified": False,
        "walls": walls,
        "wall_segments": segments,
        "doors": doors,
        "windows": windows,
        "openings_by_wall": dict(assignments),
        "summary": {
            "wall_count": len(walls),
            "interior_wall_count": sum(
                w["wall_type"] == "interior"
                for w in walls
            ),
            "exterior_wall_count": sum(
                w["wall_type"] == "exterior"
                for w in walls
            ),
            "wall_segment_count": len(segments),
            "door_count": len(doors),
            "window_candidate_count": len(windows),
        },
        "verification": verification,
        "warnings": warnings,
        "architectural_usability_verified": False,
    }

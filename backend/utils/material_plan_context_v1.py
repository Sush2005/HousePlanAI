
import json

from pathlib import Path
from collections import Counter

from utils.material_schema_v1 import (
    SUPPORTED_ROOM_TYPES,
)


CONTEXT_VERSION = "1.0"


# ============================================================
# 1. LOAD ARCHITECTURAL FLOOR PLAN
# ============================================================

def load_architectural_floorplan(file_path):

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Floor plan not found: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8-sig",
    ) as file:

        floorplan = json.load(file)

    if not isinstance(floorplan, dict):
        raise ValueError("Invalid floor plan format.")

    if floorplan.get("success") is not True:
        raise ValueError(
            "Floor plan generation was unsuccessful."
        )

    return floorplan


# ============================================================
# 2. EXTRACT ROOM INFORMATION
# ============================================================

def extract_rooms(geometry):

    rooms = []

    for room in geometry["rooms"]:

        dimensions = room["geometry_feet"]

        rooms.append({
            "room_id": room["room_id"],

            "room_type": room["room_type"],

            "size": room.get("size"),

            "width_ft": round(
                dimensions["width"], 2
            ),

            "length_ft": round(
                dimensions["length"], 2
            ),

            "area_sqft": round(
                dimensions["area_sqft"], 2
            ),

            "is_outdoor_space": room.get(
                "is_outdoor_space", False
            ),

            "is_architectural_space": room.get(
                "is_architectural_space", False
            ),

            "attached_to": room.get(
                "attached_to"
            ),

            "internal_door_ids": [],

            "window_ids": [],

            "has_main_entrance": False,

            "supported_for_recommendation": (
                room["room_type"]
                in SUPPORTED_ROOM_TYPES
                and room["room_type"] != "Building"
            ),
        })

    return rooms


# ============================================================
# 3. EXTRACT DOOR INFORMATION
# ============================================================

def extract_doors(door_plan):

    doors = []

    internal_doors = door_plan.get(
        "internal_doors", []
    )

    main_entrance = door_plan.get(
        "main_entrance"
    )

    all_doors = list(internal_doors)

    if main_entrance:
        all_doors.append(main_entrance)

    for door in all_doors:

        doors.append({
            "door_id": door["door_id"],

            "door_type": door["door_type"],

            "room_a": door["room_a"],

            "room_b": door["room_b"],

            "width_inches": door["width_inches"],

            "width_ft": round(
                door["width_ft"], 2
            ),

            "swing_clearance_verified": door.get(
                "swing_clearance_verified",
                False,
            ),
        })

    return doors


# ============================================================
# 4. EXTRACT WINDOW INFORMATION
# ============================================================

def extract_windows(architectural_walls):

    windows = []

    for window in architectural_walls.get(
        "windows", []
    ):

        windows.append({
            "window_id": window["window_id"],

            "wall_id": window["wall_id"],

            "room_id": window["room_id"],

            "width_inches": window["width_inches"],

            "width_ft": round(
                window["width_inches"] / 12,
                2,
            ),

            "candidate_only": window.get(
                "candidate_only", True
            ),

            "ventilation_verified": window.get(
                "ventilation_verified", False
            ),
        })

    return windows


# ============================================================
# 5. ASSOCIATE DOORS AND WINDOWS WITH ROOMS
# ============================================================

def associate_room_openings(
    rooms,
    doors,
    windows,
):

    room_map = {
        room["room_id"]: room
        for room in rooms
    }

    if len(room_map) != len(rooms):
        raise ValueError("Duplicate room IDs.")

    for door in doors:

        for room_id in {
            door["room_a"],
            door["room_b"],
        }:

            if room_id == "EXTERIOR":
                continue

            if room_id not in room_map:
                raise ValueError(
                    f"Unknown door room: {room_id}"
                )

            room = room_map[room_id]

            if door["door_type"] == "main_entrance":

                room["has_main_entrance"] = True

            elif door["door_type"] == "internal":

                room["internal_door_ids"].append(
                    door["door_id"]
                )

    for window in windows:

        room_id = window["room_id"]

        if room_id not in room_map:
            raise ValueError(
                f"Unknown window room: {room_id}"
            )

        room_map[room_id]["window_ids"].append(
            window["window_id"]
        )

    for room in rooms:

        room["internal_door_count"] = len(
            room["internal_door_ids"]
        )

        room["window_count"] = len(
            room["window_ids"]
        )

        room["has_window_candidate"] = (
            room["window_count"] > 0
        )

    return rooms


# ============================================================
# 6. GENERATE CONTEXT WARNINGS
# ============================================================

def generate_context_warnings(
    rooms,
    doors,
    windows,
):

    warnings = []

    ventilation_sensitive_rooms = {
        "LivingRoom",
        "MasterRoom",
        "CommonRoom",
        "Kitchen",
        "Bathroom",
        "DiningRoom",
    }

    for room in rooms:

        if not room["supported_for_recommendation"]:

            warnings.append(
                f"Unsupported material recommendation "
                f"room type: {room['room_type']} "
                f"({room['room_id']})."
            )

        if (
            room["room_type"]
            in ventilation_sensitive_rooms
            and not room["is_outdoor_space"]
            and not room["has_window_candidate"]
        ):

            warnings.append(
                f"{room['room_id']} has no planned "
                f"window candidate. Ventilation "
                f"requires professional review."
            )

    if any(
        window["candidate_only"]
        for window in windows
    ):

        warnings.append(
            "Window candidates are preliminary "
            "and require architectural verification."
        )

    if any(
        not window["ventilation_verified"]
        for window in windows
    ):

        warnings.append(
            "Window ventilation performance "
            "has not been verified."
        )

    if any(
        not door["swing_clearance_verified"]
        for door in doors
    ):

        warnings.append(
            "Door swing clearance has not "
            "been verified."
        )

    warnings.append(
        "Material recommendations are advisory "
        "and are not construction specifications."
    )

    return warnings


# ============================================================
# 7. BUILD COMPLETE MATERIAL PLAN CONTEXT
# ============================================================

def build_material_plan_context(floorplan):

    if isinstance(floorplan, (str, Path)):

        floorplan = load_architectural_floorplan(
            floorplan
        )

    if not isinstance(floorplan, dict):
        raise ValueError("Invalid floor plan.")

    if floorplan.get("success") is not True:
        raise ValueError(
            "Successful floor plan required."
        )

    geometry = floorplan["geometry"]

    plot = geometry["plot"]

    footprint = geometry["building_footprint"]

    area_summary = geometry["area_summary"]

    door_plan = floorplan["door_plan"]

    architectural_walls = floorplan[
        "architectural_walls"
    ]

    if door_plan.get("success") is not True:
        raise ValueError("Successful door plan required.")

    if architectural_walls.get("success") is not True:
        raise ValueError("Successful wall plan required.")

    rooms = extract_rooms(geometry)

    if not rooms:
        raise ValueError("Floor plan contains no rooms.")

    doors = extract_doors(door_plan)

    windows = extract_windows(
        architectural_walls
    )

    rooms = associate_room_openings(
        rooms,
        doors,
        windows,
    )

    indoor_rooms = [
        room for room in rooms
        if not room["is_outdoor_space"]
    ]

    outdoor_spaces = [
        room for room in rooms
        if room["is_outdoor_space"]
    ]

    room_counts = dict(
        Counter(
            room["room_type"]
            for room in rooms
        )
    )

    bedroom_count = (
        room_counts.get("MasterRoom", 0)
        + room_counts.get("CommonRoom", 0)
    )

    walls = architectural_walls.get(
        "walls", []
    )

    warnings = generate_context_warnings(
        rooms,
        doors,
        windows,
    )

    return {
        "version": CONTEXT_VERSION,

        "success": True,

        "house_type": (
            f"{bedroom_count}BHK"
            if bedroom_count
            else "Residential house"
        ),

        "plot": {
            "width_ft": plot["width_ft"],
            "length_ft": plot["length_ft"],
            "area_sqft": plot["area_sqft"],
            "facing": plot.get("facing"),
        },

        "building": {
            "width_ft": footprint["width_ft"],
            "length_ft": footprint["length_ft"],
            "area_sqft": footprint["area_sqft"],
        },

        "area_summary": area_summary,

        "rooms": rooms,

        "indoor_rooms": indoor_rooms,

        "outdoor_spaces": outdoor_spaces,

        "room_counts": room_counts,

        "room_count": len(rooms),

        "indoor_room_count": len(indoor_rooms),

        "outdoor_space_count": len(outdoor_spaces),

        "bedroom_count": bedroom_count,

        "doors": doors,

        "door_count": len(doors),

        "internal_door_count": sum(
            door["door_type"] == "internal"
            for door in doors
        ),

        "main_entrance_count": sum(
            door["door_type"] == "main_entrance"
            for door in doors
        ),

        "windows": windows,

        "window_count": len(windows),

        "wall_count": len(walls),

        "exterior_wall_count": sum(
            wall["wall_type"] == "exterior"
            for wall in walls
        ),

        "interior_wall_count": sum(
            wall["wall_type"] == "interior"
            for wall in walls
        ),

        "warnings": warnings,

        "engineering_verified": False,

        "construction_ready": False,
    }

import json

from pathlib import Path
from copy import deepcopy

from utils.architectural_accessibility_v2 import (
    analyze_architectural_accessibility,
    find_privacy_aware_paths,
)


GENERATED_DIRECTORY = (
    Path(__file__).resolve().parents[1]
    / "generated"
)


def make_room(
    room_id,
    room_type,
    x,
    y,
    width,
    length,
    attached_to=None,
):

    return {
        "room_id": room_id,
        "room_type": room_type,
        "is_outdoor_space": False,
        "attached_to": attached_to,

        "geometry_inches": {
            "x": x,
            "y": y,
            "width": width,
            "length": length,
        },
    }


def make_geometry(rooms, width, length):

    return {
        "building_footprint": {
            "x": 0,
            "y": 0,
            "width": width,
            "length": length,
        },
        "rooms": rooms,
    }


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # ACTUAL COMPACT HOUSEPLAN
    # ========================================================

    print("\n===== ACTUAL COMPACT HOUSEPLAN =====")

    response = json.loads(
        (
            GENERATED_DIRECTORY
            / "compact_houseplan_v2.json"
        ).read_text(encoding="utf-8")
    )

    geometry = response["geometry"]

    original = deepcopy(geometry)

    result = analyze_architectural_accessibility(
        geometry
    )

    check("Analysis successful", result["success"])

    check(
        "Original geometry unchanged",
        geometry == original,
    )

    check(
        "Eight indoor rooms retained",
        result["indoor_room_count"] == 8,
    )

    check(
        "Outdoor spaces excluded",
        "garden_1" not in result["connectivity_graph"]
        and "parking_1" not in result["connectivity_graph"],
    )

    check(
        "Shared walls detected",
        len(result["shared_walls"]) > 0,
    )

    graph = result["connectivity_graph"]

    check(
        "Living room connected to master",
        "master_1" in graph["living_1"],
    )

    check(
        "Living room connected to common bath",
        "bath_1" in graph["living_1"],
    )

    check(
        "Attached bath connected only to master",
        graph["attached_bath"] == ["master_1"],
    )

    check(
        "Attached bathroom potentially accessible",
        "attached_bath"
        in result["potentially_accessible_rooms"],
    )

    check(
        "Attached bathroom privacy preserved",
        result["attached_bathrooms"][0][
            "exclusive_owner_connection"
        ],
    )

    check(
        "Main entrance candidate found",
        result["preferred_entrance"] is not None,
    )

    check(
        "Front entrance preferred",
        result["preferred_entrance"]["side"]
        == "front",
    )

    check(
        "All rooms geometrically reachable",
        len(result["geometrically_reachable_rooms"])
        == 8,
    )

    check(
        "Dining room accessibility problem detected",
        "dining_1" in result["privacy_blocked_rooms"],
    )

    check(
        "Common bedroom accessibility problem detected",
        "common_1" in result["privacy_blocked_rooms"],
    )

    check(
        "Kitchen accessibility problem detected",
        "kitchen_1" in result["privacy_blocked_rooms"],
    )

    check(
        "Pooja room accessibility problem detected",
        "pooja_1" in result["privacy_blocked_rooms"],
    )

    check(
        "Four rooms potentially accessible",
        len(result["potentially_accessible_rooms"])
        == 4,
    )

    check(
        "Geometry repair recommended",
        result["geometry_repair_required"],
    )

    check(
        "Doors not falsely generated",
        not result["doors_generated"],
    )

    check(
        "Circulation not falsely verified",
        not result["circulation_verified"],
    )

    # ========================================================
    # ACCESSIBLE COMPACT GEOMETRY
    # ========================================================

    print("\n===== ACCESSIBLE COMPACT GEOMETRY =====")

    accessible_geometry = make_geometry(
        [
            make_room(
                "living", "LivingRoom",
                0, 120, 240, 120
            ),
            make_room(
                "bedroom", "CommonRoom",
                0, 0, 120, 120
            ),
            make_room(
                "kitchen", "Kitchen",
                120, 0, 120, 120
            ),
        ],
        240,
        240,
    )

    accessible = analyze_architectural_accessibility(
        accessible_geometry
    )

    check(
        "All rooms potentially accessible",
        accessible["all_rooms_potentially_accessible"],
    )

    check(
        "100 percent potential accessibility",
        accessible[
            "potential_accessibility_percentage"
        ] == 100,
    )

    check(
        "No geometry repair required",
        not accessible["geometry_repair_required"],
    )

    check(
        "Direct bedroom access",
        accessible["privacy_aware_paths"]["bedroom"]
        == ["living", "bedroom"],
    )

    check(
        "Direct kitchen access",
        accessible["privacy_aware_paths"]["kitchen"]
        == ["living", "kitchen"],
    )

    # ========================================================
    # CORNER CONTACT
    # ========================================================

    print("\n===== CORNER CONTACT =====")

    corner_geometry = make_geometry(
        [
            make_room(
                "living", "LivingRoom",
                0, 0, 120, 120
            ),
            make_room(
                "bedroom", "CommonRoom",
                120, 120, 120, 120
            ),
        ],
        240,
        240,
    )

    corner = analyze_architectural_accessibility(
        corner_geometry
    )

    check(
        "Corner contact is not a doorway",
        corner["connectivity_graph"]["living"] == [],
    )

    check(
        "Disconnected bedroom detected",
        "bedroom" in corner["disconnected_rooms"],
    )

    # ========================================================
    # INSUFFICIENT SHARED WALL
    # ========================================================

    print("\n===== INSUFFICIENT SHARED WALL =====")

    narrow_geometry = make_geometry(
        [
            make_room(
                "living", "LivingRoom",
                0, 0, 120, 120
            ),
            make_room(
                "bedroom", "CommonRoom",
                120, 100, 120, 120
            ),
        ],
        240,
        240,
    )

    narrow = analyze_architectural_accessibility(
        narrow_geometry
    )

    check(
        "20-inch shared boundary detected",
        narrow["shared_walls"][0][
            "shared_length_inches"
        ] == 20,
    )

    check(
        "Insufficient boundary rejected",
        not narrow["shared_walls"][0][
            "potential_door_boundary"
        ],
    )

    check(
        "No false connection",
        narrow["connectivity_graph"]["living"] == [],
    )

    # ========================================================
    # PRIVACY-AWARE TRAVERSAL
    # ========================================================

    print("\n===== PRIVACY-AWARE TRAVERSAL =====")

    rooms = {
        "living": {
            "room_id": "living",
            "room_type": "LivingRoom",
            "attached_to": None,
        },
        "bedroom": {
            "room_id": "bedroom",
            "room_type": "MasterRoom",
            "attached_to": None,
        },
        "bath": {
            "room_id": "bath",
            "room_type": "Bathroom",
            "attached_to": "bedroom",
        },
        "kitchen": {
            "room_id": "kitchen",
            "room_type": "Kitchen",
            "attached_to": None,
        },
    }

    test_graph = {
        "living": ["bedroom"],
        "bedroom": ["living", "bath", "kitchen"],
        "bath": ["bedroom"],
        "kitchen": ["bedroom"],
    }

    paths = find_privacy_aware_paths(
        rooms,
        test_graph,
        "living",
    )

    check(
        "Private bedroom accessible",
        "bedroom" in paths,
    )

    check(
        "Attached bathroom exception supported",
        paths["bath"]
        == ["living", "bedroom", "bath"],
    )

    check(
        "Kitchen through bedroom rejected",
        "kitchen" not in paths,
    )

    # ========================================================
    # INVALID GEOMETRY
    # ========================================================

    print("\n===== INVALID GEOMETRY =====")

    invalid = deepcopy(accessible_geometry)

    invalid["rooms"][1]["geometry_inches"]["y"] = 60

    try:

        analyze_architectural_accessibility(invalid)

    except ValueError:

        check("Overlapping rooms rejected", True)

    else:

        check("Overlapping rooms rejected", False)

    # ========================================================
    # EXPORT
    # ========================================================

    print("\n===== EXPORT =====")

    output_path = (
        GENERATED_DIRECTORY
        / "architectural_accessibility_v2.json"
    )

    output_path.write_text(
        json.dumps(
            result,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    check(
        "Accessibility report exported",
        output_path.is_file(),
    )

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n===== ACCESSIBILITY SUMMARY =====")

    summary = {
        "indoor_room_count": result[
            "indoor_room_count"
        ],

        "shared_wall_count": len(
            result["shared_walls"]
        ),

        "allowed_connection_count": len(
            result["allowed_edges"]
        ),

        "preferred_entrance": result[
            "preferred_entrance"
        ],

        "connectivity_graph": result[
            "connectivity_graph"
        ],

        "privacy_aware_paths": result[
            "privacy_aware_paths"
        ],

        "potentially_accessible_rooms": result[
            "potentially_accessible_rooms"
        ],

        "privacy_blocked_rooms": result[
            "privacy_blocked_rooms"
        ],

        "disconnected_rooms": result[
            "disconnected_rooms"
        ],

        "potential_accessibility_percentage": result[
            "potential_accessibility_percentage"
        ],

        "geometry_repair_required": result[
            "geometry_repair_required"
        ],

        "recommendations": result[
            "recommendations"
        ],
    }

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "All architectural accessibility tests passed!"
    )


if __name__ == "__main__":

    main()
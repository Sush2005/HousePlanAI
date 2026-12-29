
"""
HousePlan AI - Architectural Rendering Tests V2
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.architectural_wall_generator_v2 import (
    extract_unique_walls,
    generate_architectural_walls,
    split_wall_at_openings,
    verify_wall_openings,
)

from utils.architectural_floorplan_renderer_v2 import (
    generate_architectural_floorplan,
)

TEST_COUNT = 0


def check(description, condition):

    global TEST_COUNT

    assert condition, description

    TEST_COUNT += 1

    print(f"Test {TEST_COUNT}: {description} - PASS")


def expect_error(function):

    try:
        function()
    except ValueError:
        return True

    return False


def load_response():

    path = Path(
        "generated/accessibility_repaired_houseplan_v2.json"
    )

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def make_room(room_id, x, y, width, length):

    return {
        "room_id": room_id,
        "room_type": "LivingRoom",
        "is_outdoor_space": False,
        "geometry_inches": {
            "x": x,
            "y": y,
            "width": width,
            "length": length,
        },
    }


def run_tests():

    response = load_response()

    original = deepcopy(response)

    geometry = response["geometry"]
    door_plan = response["door_plan"]

    print("\n===== INPUT VALIDATION =====")

    check(
        "Original response successful",
        response["success"],
    )

    check(
        "Original geometry verified",
        response["verification"]["success"],
    )

    check(
        "Original door plan verified",
        door_plan["verification"]["success"],
    )

    print("\n===== WALL GENERATION =====")

    result = generate_architectural_walls(
        geometry,
        door_plan,
    )

    walls = result["walls"]
    segments = result["wall_segments"]
    summary = result["summary"]

    check("Wall generation successful", result["success"])

    check(
        "Original input unchanged",
        response == original,
    )

    check(
        "Exterior walls generated",
        summary["exterior_wall_count"] > 0,
    )

    check(
        "Interior walls generated",
        summary["interior_wall_count"] > 0,
    )

    check(
        "All wall IDs unique",
        len({w["wall_id"] for w in walls}) == len(walls),
    )

    check(
        "All walls have positive lengths",
        all(w["end"] > w["start"] for w in walls),
    )

    check(
        "Exterior thickness preserved",
        all(
            w["thickness_inches"] == 9
            for w in walls
            if w["wall_type"] == "exterior"
        ),
    )

    check(
        "Interior thickness preserved",
        all(
            w["thickness_inches"] == 4.5
            for w in walls
            if w["wall_type"] == "interior"
        ),
    )

    check(
        "Garden excluded from wall ownership",
        all("garden_1" not in w["owners"] for w in walls),
    )

    check(
        "Parking excluded from wall ownership",
        all("parking_1" not in w["owners"] for w in walls),
    )

    exterior_length = sum(
        w["length_inches"]
        for w in walls
        if w["wall_type"] == "exterior"
    )

    building = geometry["building_footprint"]

    check(
        "Complete exterior perimeter preserved",
        exterior_length == 2 * (
            building["width"] + building["length"]
        ),
    )

    print("\n===== DOOR AND WINDOW OPENINGS =====")

    check("All eight doors preserved", len(result["doors"]) == 8)

    check(
        "Original door coordinates preserved",
        result["doors"] == (
            door_plan["internal_doors"]
            + [door_plan["main_entrance"]]
        ),
    )

    check(
        "Seven internal doors preserved",
        sum(
            d["door_type"] == "internal"
            for d in result["doors"]
        ) == 7,
    )

    check(
        "Main entrance preserved",
        sum(
            d["door_type"] == "main_entrance"
            for d in result["doors"]
        ) == 1,
    )

    check(
        "Window candidates generated",
        len(result["windows"]) > 0,
    )

    check(
        "Windows restricted to exterior walls",
        all(
            next(
                w for w in walls
                if w["wall_id"] == window["wall_id"]
            )["wall_type"] == "exterior"
            for window in result["windows"]
        ),
    )

    check(
        "Windows not falsely verified",
        all(
            w["candidate_only"]
            and not w["ventilation_verified"]
            for w in result["windows"]
        ),
    )

    check(
        "All wall segments have positive lengths",
        all(s["end"] > s["start"] for s in segments),
    )

    check(
        "Wall coverage verified",
        result["verification"]["wall_coverage_verified"],
    )

    check(
        "Opening consistency verified",
        result["verification"]["opening_consistency_verified"],
    )

    check(
        "No wall verification errors",
        not result["verification"]["errors"],
    )

    check(
        "Living-to-dining clearance warning generated",
        any("door_4:" in w for w in result["warnings"]),
    )

    check(
        "Dining-to-master clearance warning generated",
        any("door_5:" in w for w in result["warnings"]),
    )

    print("\n===== OPTIONAL WINDOWS =====")

    no_windows = generate_architectural_walls(
        geometry,
        door_plan,
        include_windows=False,
    )

    check(
        "Window generation can be disabled",
        len(no_windows["windows"]) == 0,
    )

    check(
        "Doors preserved without windows",
        len(no_windows["doors"]) == 8,
    )

    print("\n===== SYNTHETIC GEOMETRY =====")

    synthetic = {
        "building_footprint": {
            "x": 0,
            "y": 0,
            "width": 240,
            "length": 120,
        },
        "rooms": [
            make_room("room_a", 0, 0, 120, 120),
            make_room("room_b", 120, 0, 120, 120),
        ],
    }

    synthetic_walls = extract_unique_walls(synthetic)

    shared = [
        w for w in synthetic_walls
        if set(w["owners"]) == {"room_a", "room_b"}
    ]

    check(
        "Shared wall generated only once",
        len(shared) == 1,
    )

    check(
        "Shared wall length correct",
        shared[0]["length_inches"] == 120,
    )

    check(
        "Shared wall coordinate correct",
        shared[0]["coordinate"] == 120,
    )

    check(
        "Synthetic exterior perimeter correct",
        sum(
            w["length_inches"]
            for w in synthetic_walls
            if w["wall_type"] == "exterior"
        ) == 720,
    )

    test_openings = [
        {
            "opening_id": "test_door",
            "opening_type": "door",
            "start": 40,
            "end": 72,
        }
    ]

    split = split_wall_at_openings(
        shared[0],
        test_openings,
    )

    check(
        "Opening produces two wall segments",
        len(split) == 2,
    )

    check(
        "Wall length conserved after opening",
        sum(s["length_inches"] for s in split) + 32 == 120,
    )

    check(
        "Opening coordinates preserved",
        split[0]["end"] == 40
        and split[1]["start"] == 72,
    )

    check(
        "Overlapping openings rejected",
        expect_error(
            lambda: split_wall_at_openings(
                shared[0],
                [
                    {"start": 20, "end": 60},
                    {"start": 50, "end": 80},
                ],
            )
        ),
    )

    invalid = deepcopy(synthetic)

    invalid["rooms"][1]["geometry_inches"]["x"] = 100

    check(
        "Overlapping room geometry rejected",
        expect_error(
            lambda: extract_unique_walls(invalid)
        ),
    )

    invalid_doors = deepcopy(door_plan)

    invalid_doors["internal_doors"][0]["coordinate"] += 1

    check(
        "Door outside its wall rejected",
        expect_error(
            lambda: generate_architectural_walls(
                geometry,
                invalid_doors,
            )
        ),
    )

    broken_segments = deepcopy(segments)

    broken_segments.pop()

    broken_report = verify_wall_openings(
        walls,
        broken_segments,
        result["openings_by_wall"],
    )

    check(
        "Missing wall segment detected",
        not broken_report["success"],
    )

    print("\n===== ARCHITECTURAL EXPORT =====")

    output = generate_architectural_floorplan(
        response,
        "generated/architectural_visualizations_v2",
    )

    check("Rendering successful", output["success"])

    check(
        "Original geometry unchanged after rendering",
        response == original,
    )

    check(
        "All ten spaces retained",
        len(output["geometry"]["rooms"]) == 10,
    )

    check("Walls rendered", output["walls_rendered"])

    check("Doors rendered", output["doors_rendered"])

    check(
        "Original door connectivity preserved",
        output["door_plan"]["verification"][
            "door_accessibility_percentage"
        ] == 100,
    )

    check(
        "Swing clearance not falsely verified",
        not output["swing_clearance_verified"],
    )

    check(
        "Outdoor access not falsely verified",
        not output["outdoor_access_verified"],
    )

    check(
        "Architectural usability not falsely verified",
        not output["architectural_usability_verified"],
    )

    for extension in ("png", "svg", "json"):

        path = Path(output["files"][extension])

        check(
            f"{extension.upper()} export exists",
            path.is_file() and path.stat().st_size > 0,
        )

    check(
        "PNG file signature valid",
        Path(output["files"]["png"]).read_bytes()[:8]
        == b"\x89PNG\r\n\x1a\n",
    )

    check(
        "SVG contains drawing",
        "<svg" in Path(
            output["files"]["svg"]
        ).read_text(encoding="utf-8"),
    )

    saved = json.loads(
        Path(output["files"]["json"]).read_text(
            encoding="utf-8"
        )
    )

    check(
        "Exported geometry matches original",
        saved["geometry"] == geometry,
    )

    print("\n===== ARCHITECTURAL SUMMARY =====")

    print(json.dumps({
        "wall_summary": summary,
        "verification": result["verification"],
        "warnings": result["warnings"],
        "files": output["files"],
        "tests_passed": TEST_COUNT,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")
    print(f"Tests passed: {TEST_COUNT}")
    print("All architectural rendering tests passed!")


if __name__ == "__main__":
    run_tests()

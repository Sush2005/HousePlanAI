"""
HousePlan AI - Floor Plan Visualization Tests
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.floorplan_visualizer_v1 import (
    load_geometry_response,
    extract_rectangle,
    rectangle_to_feet,
    prepare_visualization_geometry,
    generate_floorplan_visualizations,
)


BACKEND_DIRECTORY = (
    Path(__file__).resolve().parents[1]
)

INPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "optimized_houseplan_v1.json"
)

OUTPUT_DIRECTORY = (
    BACKEND_DIRECTORY
    / "generated"
    / "visualizations_v1"
)


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. INPUT LOADING
    # ========================================================

    print("\n===== INPUT GEOMETRY =====")

    check(
        "Optimized geometry file exists",
        INPUT_PATH.is_file(),
    )

    response = load_geometry_response(
        INPUT_PATH
    )

    original_response = deepcopy(response)

    check(
        "Solver response successful",
        response["success"],
    )

    check(
        "Geometry verified",
        response["verification"]["success"],
    )

    check(
        "Baseline geometry available",
        "baseline_geometry" in response,
    )

    # ========================================================
    # 2. UNIT CONVERSION
    # ========================================================

    print("\n===== UNIT CONVERSION =====")

    rectangle = extract_rectangle({
        "x": 24,
        "y": 36,
        "width": 144,
        "length": 168,
    })

    converted = rectangle_to_feet(
        rectangle
    )

    check(
        "X coordinate converted correctly",
        converted["x"] == 2,
    )

    check(
        "Y coordinate converted correctly",
        converted["y"] == 3,
    )

    check(
        "Width converted correctly",
        converted["width"] == 12,
    )

    check(
        "Length converted correctly",
        converted["length"] == 14,
    )

    # ========================================================
    # 3. VISUALIZATION PREPARATION
    # ========================================================

    print("\n===== VISUALIZATION PREPARATION =====")

    optimized = prepare_visualization_geometry(
        response["geometry"]
    )

    baseline = prepare_visualization_geometry(
        response["baseline_geometry"]
    )

    check(
        "Plot width is 60 ft",
        optimized["plot_width"] == 60,
    )

    check(
        "Plot length is 70 ft",
        optimized["plot_length"] == 70,
    )

    check(
        "All ten optimized rooms preserved",
        len(optimized["rooms"]) == 10,
    )

    check(
        "All ten baseline rooms preserved",
        len(baseline["rooms"]) == 10,
    )

    original_rooms = {
        room["room_id"]: room
        for room in response["geometry"]["rooms"]
    }

    for room in optimized["rooms"]:

        room_id = room["room_id"]

        original = original_rooms[
            room_id
        ]["geometry_inches"]

        rectangle = room["rectangle"]

        for quantity in (
            "x",
            "y",
            "width",
            "length",
        ):

            check(
                f"{room_id}: {quantity} preserved",
                abs(
                    rectangle[quantity] * 12
                    - original[quantity]
                ) < 1e-6,
            )

    # ========================================================
    # 4. OUTDOOR SPACES
    # ========================================================

    print("\n===== OUTDOOR SPACES =====")

    rooms = {
        room["room_id"]: room
        for room in optimized["rooms"]
    }

    check(
        "Garden remains outdoor",
        rooms["garden_1"]["is_outdoor_space"],
    )

    check(
        "Parking remains outdoor",
        rooms["parking_1"]["is_outdoor_space"],
    )

    check(
        "Pooja room remains indoor",
        not rooms["pooja_1"]["is_outdoor_space"],
    )

    # ========================================================
    # 5. MANDATORY ORDER PRESERVATION
    # ========================================================

    print("\n===== MANDATORY ROOM ORDER =====")

    ordered_rooms = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    for first, second in zip(
        ordered_rooms,
        ordered_rooms[1:],
    ):

        check(
            f"{first} appears before {second}",
            rooms[first]["rectangle"]["x_end"]
            <= rooms[second]["rectangle"]["x"]
            + 1e-6,
        )

    # ========================================================
    # 6. GENERATE VISUALIZATIONS
    # ========================================================

    print("\n===== VISUALIZATION EXPORT =====")

    report = generate_floorplan_visualizations(
        response,
        OUTPUT_DIRECTORY,
    )

    check(
        "Visualization successful",
        report["success"],
    )

    check(
        "Six output files generated",
        report["total_files"] == 6,
    )

    for name, file_path in report["files"].items():

        path = Path(file_path)

        check(
            f"{name}: file exists",
            path.is_file(),
        )

        check(
            f"{name}: file not empty",
            path.stat().st_size > 0,
        )

        if path.suffix == ".png":

            check(
                f"{name}: valid PNG signature",
                path.read_bytes()[:8]
                == b"\x89PNG\r\n\x1a\n",
            )

        elif path.suffix == ".svg":

            check(
                f"{name}: valid SVG content",
                "<svg" in path.read_text(
                    encoding="utf-8"
                ),
            )

    # ========================================================
    # 7. GEOMETRY INTEGRITY
    # ========================================================

    print("\n===== GEOMETRY INTEGRITY =====")

    check(
        "Original solver response unchanged",
        response == original_response,
    )

    check(
        "Geometry modification not performed",
        not report["geometry_modified"],
    )

    check(
        "Doors not falsely rendered",
        not report["doors_rendered"],
    )

    # ========================================================
    # SAVE REPORT
    # ========================================================

    report["tests_passed"] = passed

    report_path = (
        OUTPUT_DIRECTORY
        / "visualization_report_v1.json"
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\n===== VISUALIZATION SUMMARY =====")

    print(
        json.dumps(
            report,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll floor plan visualization tests passed!"
    )


if __name__ == "__main__":

    main()
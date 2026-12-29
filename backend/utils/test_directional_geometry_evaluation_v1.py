
import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    calculate_directional_rectangle_geometry,
    evaluate_binary_directional_geometry,
    evaluate_directional_axis_region,
    evaluate_regional_directional_geometry,
    evaluate_central_directional_geometry,
)


def rectangle(x, y, width, length):

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }


def expect_value_error(function, *args):

    try:

        function(*args)

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError."
    )


def main():

    print(
        "\n===== DIRECTIONAL GEOMETRY "
        "EVALUATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # ======================================
    # Rectangle geometry
    # ======================================

    room = rectangle(12, 24, 120, 144)

    geometry = (
        calculate_directional_rectangle_geometry(
            room
        )
    )

    check(
        "Rectangle boundary calculation",
        geometry["x_end"] == 132
        and geometry["y_end"] == 168,
    )

    check(
        "Doubled center calculation",
        geometry["center_x2"] == 144
        and geometry["center_y2"] == 192,
    )

    odd = rectangle(0, 0, 121, 145)

    geometry = (
        calculate_directional_rectangle_geometry(
            odd
        )
    )

    check(
        "Half-inch center preservation",
        geometry["center_x2"] == 121
        and geometry["center_y2"] == 145,
    )

    corrupted = {
        **room,
        "x_end": 9999,
        "y_end": 9999,
        "center_x2": 9999,
        "center_y2": 9999,
    }

    geometry = (
        calculate_directional_rectangle_geometry(
            corrupted
        )
    )

    check(
        "Untrusted derived geometry ignored",
        geometry["x_end"] == 132
        and geometry["center_x2"] == 144,
    )

    expect_value_error(
        calculate_directional_rectangle_geometry,
        {"x": 0, "y": 0},
    )

    check("Missing geometry rejection", True)

    expect_value_error(
        calculate_directional_rectangle_geometry,
        rectangle(-1, 0, 120, 120),
    )

    check("Negative coordinate rejection", True)

    expect_value_error(
        calculate_directional_rectangle_geometry,
        rectangle(0, 0, 0, 120),
    )

    check("Zero dimension rejection", True)

    expect_value_error(
        calculate_directional_rectangle_geometry,
        rectangle(0, 0, 120.5, 120),
    )

    check("Non-integer geometry rejection", True)


    # ======================================
    # Binary directional relationships
    # ======================================

    source = rectangle(0, 0, 120, 120)

    target = rectangle(144, 144, 120, 120)

    binary_cases = [

        ("left_of", source, target),

        ("right_of", target, source),

        ("behind", source, target),

        ("in_front_of", target, source),
    ]

    for relation, a, b in binary_cases:

        result = (
            evaluate_binary_directional_geometry(
                relation,
                a,
                b,
            )
        )

        check(
            f"Valid {relation}",
            result["satisfied"]
            and result["signed_gap"] == 24
            and result["violation_distance"] == 0,
        )

        reversed_result = (
            evaluate_binary_directional_geometry(
                relation,
                b,
                a,
            )
        )

        check(
            f"Invalid {relation}",
            not reversed_result["satisfied"]
            and reversed_result[
                "violation_distance"
            ] == 264,
        )


    touching = rectangle(120, 0, 120, 120)

    result = evaluate_binary_directional_geometry(
        "left_of",
        source,
        touching,
    )

    check(
        "Exact directional boundary",
        result["satisfied"]
        and result["signed_gap"] == 0,
    )

    overlapping = rectangle(119, 144, 120, 120)

    result = evaluate_binary_directional_geometry(
        "left_of",
        source,
        overlapping,
    )

    check(
        "One-inch directional violation",
        not result["satisfied"]
        and result["violation_distance"] == 1,
    )

    expect_value_error(
        evaluate_binary_directional_geometry,
        "near",
        source,
        target,
    )

    check("Unsupported binary direction", True)


    # ======================================
    # Regional axis evaluation
    # ======================================

    result = evaluate_directional_axis_region(
        240, 0, 360, "left"
    )

    check(
        "Exact left-third boundary",
        result["satisfied"],
    )

    result = evaluate_directional_axis_region(
        241, 0, 360, "left"
    )

    check(
        "Half-inch regional violation",
        not result["satisfied"]
        and result["violation_distance"] == 0.5,
    )

    result = evaluate_directional_axis_region(
        200, 0, 361, "left"
    )

    check(
        "Non-divisible plot dimension",
        result["satisfied"],
    )

    result = evaluate_directional_axis_region(
        360, 0, 360, "middle"
    )

    check(
        "Middle-third evaluation",
        result["satisfied"],
    )

    result = evaluate_directional_axis_region(
        600, 0, 360, None
    )

    check(
        "Unrestricted axis",
        result["satisfied"]
        and result["violation_distance"] == 0,
    )

    expect_value_error(
        evaluate_directional_axis_region,
        100, 0, 360, "invalid",
    )

    check("Invalid axis region rejection", True)


    # ======================================
    # All nine regional locations
    # ======================================

    plot = {
        "width": 360,
        "length": 480,
    }

    regional_cases = {

        "left": (0, 180),

        "right": (240, 180),

        "rear": (120, 0),

        "front": (120, 360),

        "rear_left": (0, 0),

        "rear_right": (240, 0),

        "front_left": (0, 360),

        "front_right": (240, 360),

        "center": (120, 180),
    }

    for location, (x, y) in regional_cases.items():

        result = (
            evaluate_regional_directional_geometry(
                rectangle(x, y, 120, 120),
                plot,
                location,
            )
        )

        check(
            f"Regional {location}",
            result["satisfied"]
            and result["violation_distance"] == 0,
        )


    result = evaluate_regional_directional_geometry(
        rectangle(240, 360, 120, 120),
        plot,
        "rear_left",
    )

    check(
        "Two-axis regional violation",
        not result["satisfied"]
        and result["violation_distance"] == 440,
    )

    result = evaluate_regional_directional_geometry(
        rectangle(0, 180, 168, 120),
        plot,
        "left",
    )

    check(
        "Center-based regional flexibility",
        result["satisfied"]
        and result["room_geometry"]["x_end"] > 120,
    )

    expect_value_error(
        evaluate_regional_directional_geometry,
        room,
        plot,
        "northeast",
    )

    check(
        "Unnormalized geographic location rejection",
        True,
    )


    # ======================================
    # Central placement
    # ======================================

    building = rectangle(
        60, 60, 360, 360
    )

    central_room = rectangle(
        180, 180, 120, 120
    )

    result = evaluate_central_directional_geometry(
        central_room,
        building,
        "building",
    )

    check(
        "Building-relative central placement",
        result["satisfied"],
    )

    large_plot = rectangle(
        0, 0, 720, 960
    )

    result = evaluate_central_directional_geometry(
        central_room,
        large_plot,
        "plot",
    )

    check(
        "Building center differs from plot center",
        not result["satisfied"]
        and result["violation_distance"] == 80,
    )

    garden = rectangle(
        300, 420, 120, 120
    )

    result = evaluate_central_directional_geometry(
        garden,
        large_plot,
        "plot",
    )

    check(
        "Plot-relative outdoor central placement",
        result["satisfied"],
    )

    boundary_room = rectangle(
        120, 120, 120, 120
    )

    result = evaluate_central_directional_geometry(
        boundary_room,
        building,
        "building",
    )

    check(
        "Exact central region boundary",
        result["satisfied"],
    )

    invalid_room = rectangle(
        60, 60, 120, 120
    )

    result = evaluate_central_directional_geometry(
        invalid_room,
        building,
        "building",
    )

    check(
        "Central violation measurement",
        not result["satisfied"]
        and result["violation_distance"] == 120
        and result["violation_distance_ft"] == 10,
    )

    expect_value_error(
        evaluate_central_directional_geometry,
        central_room,
        building,
        "unknown",
    )

    check("Invalid reference frame rejection", True)


    # ======================================
    # Preservation and serialization
    # ======================================

    original_room = deepcopy(room)

    original_plot = deepcopy(plot)

    result = evaluate_regional_directional_geometry(
        room,
        plot,
        "left",
    )

    check(
        "Input preservation",
        room == original_room
        and plot == original_plot,
    )

    serialized = json.dumps(result)

    restored = json.loads(serialized)

    check(
        "JSON serialization",
        restored == result,
    )

    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== DIRECTIONAL GEOMETRY "
        "EVALUATION SUMMARY ====="
    )

    print("Tests passed:", passed)

    print("Binary directional types:", 4)

    print("Regional locations:", 9)

    print("Central reference frames:", 2)

    print("CP-SAT executions:", 0)

    print(
        "\nAll directional geometry "
        "evaluation tests passed!"
    )


if __name__ == "__main__":

    main()

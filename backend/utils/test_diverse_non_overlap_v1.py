
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    check_preliminary_spatial_feasibility,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    get_global_non_overlap_summary,
    verify_solved_non_overlap,
    verify_solved_practical_dimensions,
    verify_solved_mandatory_areas,
    verify_solved_plot_containment,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# 1. Retrieve existing test configuration
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


# ==========================================
# 2. Build fundamental constraint model
# ==========================================

def build_fundamental_model(raw_spec):

    context = build_geometry_model(
        deepcopy(raw_spec)
    )

    feasibility = (
        check_preliminary_spatial_feasibility(
            context
        )
    )

    assert feasibility["success"], (
        feasibility["violations"]
    )

    add_all_plot_boundary_constraints(
        context
    )

    add_all_practical_dimension_constraints(
        context
    )

    add_global_non_overlap_constraint(
        context
    )

    return context, feasibility


# ==========================================
# 3. Solve and verify a house configuration
# ==========================================

def test_house_configuration(name, raw_spec):

    context, feasibility = (
        build_fundamental_model(raw_spec)
    )

    solver = create_cp_sat_solver({
        "timeout_seconds": 30.0,
    })

    status = solver.solve(
        context["model"]
    )

    status_name = solver.status_name(
        status
    )

    assert status_name in (
        "OPTIMAL",
        "FEASIBLE",
    ), f"Solver status: {status_name}"

    # Independent verification.

    boundary_report = (
        verify_solved_plot_containment(
            context,
            solver,
        )
    )

    area_report = (
        verify_solved_mandatory_areas(
            context,
            solver,
        )
    )

    dimension_report = (
        verify_solved_practical_dimensions(
            context,
            solver,
        )
    )

    overlap_report = (
        verify_solved_non_overlap(
            context,
            solver,
        )
    )

    assert boundary_report["success"], (
        boundary_report["violations"]
    )

    assert area_report["success"], (
        area_report["violations"]
    )

    assert dimension_report["success"], (
        dimension_report["violations"]
    )

    assert overlap_report["success"], (
        overlap_report["violations"]
    )

    assert overlap_report[
        "total_pairwise_overlap_area"
    ] == 0

    # Verify complete room-pair coverage.

    total_rooms = len(
        context["room_ids"]
    )

    expected_pairs = (
        total_rooms * (total_rooms - 1) // 2
    )

    assert overlap_report[
        "checked_pairs"
    ] == expected_pairs

    summary = get_global_non_overlap_summary(
        context
    )

    assert summary["all_rooms_covered"]

    assert summary["global_constraints"] == 1

    # Calculate actual occupied rectangle area.

    rectangles = overlap_report["rectangles"]

    occupied_area = sum(
        room["area"]
        for room in rectangles
    )

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    assert occupied_area <= plot_area

    unoccupied_area = (
        plot_area - occupied_area
    )

    utilization = (
        occupied_area / plot_area * 100
    )

    # Prepare serializable result.

    result = {
        "name": name,
        "status": status_name,
        "preliminary_status": (
            feasibility["status"]
        ),
        "total_rooms": total_rooms,
        "checked_pairs": expected_pairs,
        "plot_containment_valid": (
            boundary_report["success"]
        ),
        "mandatory_areas_valid": (
            area_report["success"]
        ),
        "practical_dimensions_valid": (
            dimension_report["success"]
        ),
        "non_overlap_valid": (
            overlap_report["success"]
        ),
        "overlap_violations": (
            overlap_report["violation_count"]
        ),
        "plot_area_sqft": plot_area / 144,
        "occupied_area_sqft": (
            occupied_area / 144
        ),
        "unoccupied_area_sqft": (
            unoccupied_area / 144
        ),
        "utilization_percent": utilization,
        "solve_time": solver.wall_time,
        "rectangles": rectangles,
    }

    # Ensure compatibility with future
    # JSON export and API responses.

    json.dumps(result)

    return result


# ==========================================
# 4. Display configuration results
# ==========================================

def print_test_result(result):

    print(
        "  Preliminary status:",
        result["preliminary_status"],
    )

    print(
        "  Solver status:",
        result["status"],
    )

    print(
        "  Rooms:",
        result["total_rooms"],
    )

    print(
        "  Checked room pairs:",
        result["checked_pairs"],
    )

    print(
        "  Plot containment:",
        result["plot_containment_valid"],
    )

    print(
        "  Mandatory areas:",
        result["mandatory_areas_valid"],
    )

    print(
        "  Practical dimensions:",
        result["practical_dimensions_valid"],
    )

    print(
        "  Non-overlap:",
        result["non_overlap_valid"],
    )

    print(
        "  Overlap violations:",
        result["overlap_violations"],
    )

    print(
        "  Plot area:",
        f"{result['plot_area_sqft']:.2f} sqft",
    )

    print(
        "  Occupied area:",
        f"{result['occupied_area_sqft']:.2f} sqft",
    )

    print(
        "  Unoccupied area:",
        f"{result['unoccupied_area_sqft']:.2f} sqft",
    )

    print(
        "  Plot utilization:",
        f"{result['utilization_percent']:.2f}%",
    )

    print(
        "  Solve time:",
        f"{result['solve_time']:.4f}s",
    )

    print("\n  Solved room geometry:")

    for room in result["rectangles"]:

        print(
            f"    {room['room_id']} | "
            f"Position: "
            f"({room['x'] / 12:.2f}, "
            f"{room['y'] / 12:.2f}) ft | "
            f"Size: "
            f"{room['width'] / 12:.2f} x "
            f"{room['length'] / 12:.2f} ft"
        )


# ==========================================
# 5. Fix geometry for negative testing
# ==========================================

def fix_room_geometry(
    context,
    room_id,
    x,
    y,
    width,
    length,
):

    model = context["model"]

    variables = context["room_variables"][room_id]

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)


def assert_infeasible(context):

    solver = create_cp_sat_solver()

    status = solver.solve(
        context["model"]
    )

    status_name = solver.status_name(status)

    assert status_name == "INFEASIBLE", (
        f"Expected INFEASIBLE, "
        f"received {status_name}"
    )


# ==========================================
# 6. Negative test: Indoor room overlap
# ==========================================

def test_indoor_overlap():

    context, _ = build_fundamental_model(
        get_case("Standard 2BHK")
    )

    fix_room_geometry(
        context,
        "living_1",
        0, 0, 120, 144,
    )

    fix_room_geometry(
        context,
        "master_1",
        60, 60, 120, 132,
    )

    assert_infeasible(context)


# ==========================================
# 7. Negative test: Indoor-outdoor overlap
# ==========================================

def test_indoor_outdoor_overlap():

    context, _ = build_fundamental_model(
        get_case("Multiple gardens")
    )

    fix_room_geometry(
        context,
        "living_1",
        0, 0, 120, 144,
    )

    fix_room_geometry(
        context,
        "garden_1",
        60, 60, 60, 60,
    )

    assert_infeasible(context)


# ==========================================
# 8. Negative test: Outdoor-outdoor overlap
# ==========================================

def test_outdoor_overlap():

    context, _ = build_fundamental_model(
        get_case("Multiple gardens")
    )

    fix_room_geometry(
        context,
        "garden_1",
        0, 0, 60, 60,
    )

    fix_room_geometry(
        context,
        "garden_2",
        30, 30, 60, 60,
    )

    assert_infeasible(context)


# ==========================================
# 9. Execute all tests
# ==========================================

def main():

    print(
        "\n===== DIVERSE NON-OVERLAP TESTS ====="
    )

    passed = 0
    failed = 0

    total_rooms = 0
    total_pairs = 0
    total_overlap_violations = 0
    total_solve_time = 0.0

    failed_cases = []

    # Positive configuration tests.

    for index, case in enumerate(
        VALID_CASES,
        start=1,
    ):

        name, raw_spec, validator = case

        try:

            result = test_house_configuration(
                name,
                raw_spec,
            )

            print(
                f"\nTest {index}: {name} - PASS"
            )

            print_test_result(result)

            passed += 1

            total_rooms += result["total_rooms"]

            total_pairs += result["checked_pairs"]

            total_overlap_violations += (
                result["overlap_violations"]
            )

            total_solve_time += (
                result["solve_time"]
            )

        except Exception as error:

            failed += 1

            failed_cases.append({
                "name": name,
                "error": str(error),
            })

            print(
                f"\nTest {index}: {name} - FAIL"
            )

            print("  Error:", error)

    # Negative configuration tests.

    print("\n===== NEGATIVE OVERLAP TESTS =====")

    negative_tests = [
        (
            "Indoor room overlap rejection",
            test_indoor_overlap,
        ),
        (
            "Indoor-outdoor overlap rejection",
            test_indoor_outdoor_overlap,
        ),
        (
            "Outdoor-outdoor overlap rejection",
            test_outdoor_overlap,
        ),
    ]

    for index, test in enumerate(
        negative_tests,
        start=len(VALID_CASES) + 1,
    ):

        name, test_function = test

        try:

            test_function()

            passed += 1

            print(
                f"Test {index}: {name} - PASS"
            )

        except Exception as error:

            failed += 1

            failed_cases.append({
                "name": name,
                "error": str(error),
            })

            print(
                f"Test {index}: {name} - FAIL"
            )

            print("  Error:", error)

    # Final report.

    total_tests = (
        len(VALID_CASES)
        + len(negative_tests)
    )

    print(
        "\n===== DIVERSE NON-OVERLAP SUMMARY ====="
    )

    print("Total tests:", total_tests)

    print("Passed:", passed)

    print("Failed:", failed)

    print("Total verified rooms:", total_rooms)

    print("Total checked room pairs:", total_pairs)

    print(
        "Total overlap violations:",
        total_overlap_violations,
    )

    print(
        "Total positive-case solve time:",
        f"{total_solve_time:.4f}s",
    )

    print(
        "Success rate:",
        f"{passed / total_tests * 100:.2f}%",
    )

    if failed_cases:

        print("\n===== FAILED CASES =====")

        for case in failed_cases:

            print(
                f"{case['name']}: "
                f"{case['error']}"
            )

    assert failed == 0, (
        f"{failed} tests failed."
    )

    print(
        "\nAll diverse non-overlap tests passed!"
    )


if __name__ == "__main__":

    main()

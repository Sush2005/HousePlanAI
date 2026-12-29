
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    add_all_plot_boundary_constraints,
    add_all_practical_dimension_constraints,
    get_practical_dimension_summary,
    verify_solved_practical_dimensions,
    verify_solved_mandatory_areas,
    verify_solved_plot_containment,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# 1. Test individual house configuration
# ==========================================

def test_house_configuration(name, raw_spec):

    context = build_geometry_model(
        deepcopy(raw_spec)
    )

    # Apply plot boundary constraints.

    add_all_plot_boundary_constraints(
        context
    )

    # Apply practical dimension constraints.

    add_all_practical_dimension_constraints(
        context
    )

    # Solve the model.

    solver = create_cp_sat_solver()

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

    # Independently verify all constraints.

    dimension_report = (
        verify_solved_practical_dimensions(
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

    boundary_report = (
        verify_solved_plot_containment(
            context,
            solver,
        )
    )

    assert dimension_report["success"], (
        dimension_report["violations"]
    )

    assert area_report["success"], (
        area_report["violations"]
    )

    assert boundary_report["success"], (
        boundary_report["violations"]
    )

    summary = get_practical_dimension_summary(
        context
    )

    total_rooms = len(
        context["room_ids"]
    )

    assert summary["all_rooms_covered"]

    assert dimension_report["checked_rooms"] == (
        total_rooms
    )

    assert summary["total_practical_constraints"] == (
        total_rooms * 4
    )

    # Calculate combined room area.

    total_room_area = sum(
        room["area_sqft"]
        for room in dimension_report["rooms"]
    )

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
        / 144
    )

    area_ratio = (
        total_room_area / plot_area
    ) * 100

    return {
        "name": name,
        "status": status_name,
        "total_rooms": total_rooms,
        "practical_constraints": (
            summary["total_practical_constraints"]
        ),
        "dimension_valid": (
            dimension_report["success"]
        ),
        "area_valid": area_report["success"],
        "boundary_valid": (
            boundary_report["success"]
        ),
        "overridden_rooms": (
            summary["overridden_rooms"]
        ),
        "total_room_area": total_room_area,
        "plot_area": plot_area,
        "area_ratio": area_ratio,
        "solve_time": solver.wall_time,
        "rooms": dimension_report["rooms"],
    }


# ==========================================
# 2. Display individual test result
# ==========================================

def print_test_result(result):

    print("  Solver status:", result["status"])

    print("  Rooms:", result["total_rooms"])

    print(
        "  Practical constraints:",
        result["practical_constraints"],
    )

    print(
        "  Dimensions valid:",
        result["dimension_valid"],
    )

    print(
        "  Mandatory areas valid:",
        result["area_valid"],
    )

    print(
        "  Plot containment valid:",
        result["boundary_valid"],
    )

    print(
        "  Combined room area:",
        f"{result['total_room_area']:.2f} sqft",
    )

    print(
        "  Plot area:",
        f"{result['plot_area']:.2f} sqft",
    )

    print(
        "  Room-to-plot area ratio:",
        f"{result['area_ratio']:.2f}%",
    )

    print(
        "  Overridden rooms:",
        result["overridden_rooms"],
    )

    print(
        "  Solve time:",
        f"{result['solve_time']:.4f}s",
    )

    print("\n  Solved room dimensions:")

    for room in result["rooms"]:

        print(
            f"    {room['room_id']} | "
            f"{room['width_ft']:.2f} x "
            f"{room['length_ft']:.2f} ft | "
            f"{room['area_sqft']:.2f} sqft"
        )


# ==========================================
# 3. Execute diverse configuration tests
# ==========================================

def main():

    print(
        "\n===== DIVERSE PRACTICAL "
        "DIMENSION TESTS ====="
    )

    passed = 0

    failed = 0

    total_verified_rooms = 0

    total_constraints = 0

    failed_cases = []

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

            total_verified_rooms += (
                result["total_rooms"]
            )

            total_constraints += (
                result["practical_constraints"]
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

    # Final summary.

    total_tests = len(VALID_CASES)

    success_rate = (
        passed / total_tests * 100
    )

    print(
        "\n===== DIVERSE TEST SUMMARY ====="
    )

    print("Total tests:", total_tests)

    print("Passed:", passed)

    print("Failed:", failed)

    print(
        "Total verified rooms:",
        total_verified_rooms,
    )

    print(
        "Total practical constraints:",
        total_constraints,
    )

    print(
        "Success rate:",
        f"{success_rate:.2f}%",
    )

    if failed_cases:

        print("\n===== FAILED CASES =====")

        for case in failed_cases:

            print(
                f"{case['name']}: "
                f"{case['error']}"
            )

    assert failed == 0, (
        f"{failed} diverse configurations failed."
    )

    print(
        "\nAll diverse practical "
        "dimension tests passed!"
    )


if __name__ == "__main__":

    main()


from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    build_fundamental_geometry_model,
    validate_fundamental_constraint_coverage,
    get_fundamental_model_statistics,
    create_cp_sat_solver,
    verify_solved_plot_containment,
    verify_solved_mandatory_areas,
    verify_solved_practical_dimensions,
    verify_solved_non_overlap,
    verify_solved_spatial_separation,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
    INVALID_CASES,
)


# ==========================================
# Test helpers
# ==========================================

def get_case(case_name):

    for name, raw_spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(raw_spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_context(case_name="Standard 2BHK"):

    return build_fundamental_geometry_model(
        get_case(case_name)
    )


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def solve_and_verify(context):

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(context["model"])

    status_name = solver.status_name(status)

    assert status_name in (
        "OPTIMAL",
        "FEASIBLE",
    ), status_name

    reports = [
        verify_solved_plot_containment(
            context, solver
        ),

        verify_solved_mandatory_areas(
            context, solver
        ),

        verify_solved_practical_dimensions(
            context, solver
        ),

        verify_solved_non_overlap(
            context, solver
        ),

        verify_solved_spatial_separation(
            context, solver
        ),
    ]

    assert all(
        report["success"]
        for report in reports
    ), reports

    return solver, status_name


def main():

    print(
        "\n===== FUNDAMENTAL MODEL "
        "BUILDER TESTS ====="
    )

    # Test 1: Unified model creation

    context = make_context()

    assert context["fundamental_model"][
        "initialized"
    ]

    print("Test 1: Unified model creation - PASS")


    # Test 2: Model metadata

    metadata = context["fundamental_model"]

    assert metadata["version"] == "1.0"

    assert metadata["stage"] == (
        "fundamental_geometry"
    )

    print("Test 2: Model metadata - PASS")


    # Test 3: Preliminary feasibility

    assert context[
        "preliminary_feasibility"
    ]["success"]

    assert context[
        "preliminary_feasibility"
    ]["status"] == "PRELIMINARY_PASS"

    print("Test 3: Preliminary feasibility - PASS")


    # Test 4: Complete constraint coverage

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    assert coverage["success"]

    assert coverage["total_checks"] == 8

    assert coverage["passed_checks"] == 8

    print("Test 4: Complete coverage - PASS")


    # Test 5: CP-SAT model validation

    assert not context["model"].validate()

    print("Test 5: Model validation - PASS")


    # Test 6: Indoor-only configuration

    stats = get_fundamental_model_statistics(
        context
    )

    assert stats["total_rooms"] == 6

    assert stats["indoor_rooms"] == 6

    assert stats["outdoor_rooms"] == 0

    print("Test 6: Indoor-only configuration - PASS")


    # Test 7: Multiple outdoor spaces

    garden_context = make_context(
        "Multiple gardens"
    )

    stats = get_fundamental_model_statistics(
        garden_context
    )

    assert stats["total_rooms"] == 8

    assert stats["indoor_rooms"] == 6

    assert stats["outdoor_rooms"] == 2

    print("Test 7: Multiple outdoor spaces - PASS")


    # Test 8: Geometry variable statistics

    assert stats["room_geometry_variables"] == 72

    assert stats["building_geometry_variables"] == 9

    assert stats["room_intervals"] == 16

    assert stats["building_intervals"] == 2

    print("Test 8: Geometry statistics - PASS")


    # Test 9: Separate room and building intervals

    assert len(garden_context["x_intervals"]) == 8

    assert len(garden_context["y_intervals"]) == 8

    assert "x_interval" in (
        garden_context["building_variables"]
    )

    assert "y_interval" in (
        garden_context["building_variables"]
    )

    print("Test 9: Interval preservation - PASS")


    # Test 10: Successful solving and verification

    solver, status = solve_and_verify(
        garden_context
    )

    print("Test 10: Combined verification - PASS")


    # Test 11: Custom solver configuration

    custom_context = (
        build_fundamental_geometry_model(
            get_case("Standard 2BHK"),
            config={
                "timeout_seconds": 15.0,
                "num_search_workers": 1,
                "random_seed": 100,
                "log_search_progress": False,
            },
        )
    )

    assert custom_context["config"][
        "timeout_seconds"
    ] == 15.0

    assert custom_context["config"][
        "num_search_workers"
    ] == 1

    assert custom_context["config"][
        "random_seed"
    ] == 100

    print("Test 11: Custom configuration - PASS")


    # Test 12: Original specification preservation

    raw_spec = get_case("Multiple gardens")

    original_spec = deepcopy(raw_spec)

    preserved_context = (
        build_fundamental_geometry_model(
            raw_spec
        )
    )

    assert raw_spec == original_spec

    print("Test 12: Input preservation - PASS")


    # Test 13: Independent solver contexts

    context_a = make_context()

    context_b = make_context()

    assert context_a["model"] is not (
        context_b["model"]
    )

    before = len(
        context_b["model"].proto.constraints
    )

    context_a["model"].add(
        context_a["room_variables"][
            "living_1"
        ]["x"] == 0
    )

    assert len(
        context_b["model"].proto.constraints
    ) == before

    print("Test 13: Independent contexts - PASS")


    # Test 14: Incomplete model rejection

    incomplete_context = build_geometry_model(
        get_case("Standard 2BHK")
    )

    expect_value_error(
        lambda: get_fundamental_model_statistics(
            incomplete_context
        )
    )

    print("Test 14: Incomplete model rejection - PASS")


    # Test 15: Missing constraint registry coverage

    corrupted_context = make_context()

    corrupted_context["constraint_registry"] = [
        entry
        for entry in corrupted_context[
            "constraint_registry"
        ]
        if entry["category"] != "plot_boundary"
    ]

    coverage = (
        validate_fundamental_constraint_coverage(
            corrupted_context
        )
    )

    assert not coverage["success"]

    assert "plot_boundaries" in (
        coverage["failed_checks"]
    )

    print("Test 15: Missing coverage detection - PASS")


    # Test 16: JSON serialization

    json.dumps(
        get_fundamental_model_statistics(
            garden_context
        )
    )

    print("Test 16: JSON serialization - PASS")


    # Test 17: Extensible model

    extended_context = make_context()

    variables = extended_context[
        "room_variables"
    ]["living_1"]

    extended_context["model"].add(
        variables["x"] == 0
    )

    extended_solver, extended_status = (
        solve_and_verify(extended_context)
    )

    assert extended_solver.value(
        variables["x"]
    ) == 0

    print("Test 17: Model extensibility - PASS")


    # Test 18: Invalid specification rejection

    for name, raw_spec in INVALID_CASES:

        expect_value_error(
            lambda spec=raw_spec:
                build_fundamental_geometry_model(
                    deepcopy(spec)
                )
        )

    print("Test 18: Invalid specifications - PASS")


    # Test 19: Diverse unified model testing

    print("\n--- Diverse unified models ---")

    total_rooms = 0

    total_coverage_checks = 0

    for name, raw_spec, validator in VALID_CASES:

        diverse_context = (
            build_fundamental_geometry_model(
                deepcopy(raw_spec)
            )
        )

        diverse_solver, diverse_status = (
            solve_and_verify(diverse_context)
        )

        diverse_stats = (
            get_fundamental_model_statistics(
                diverse_context
            )
        )

        assert diverse_stats["coverage"]["success"]

        total_rooms += diverse_stats["total_rooms"]

        total_coverage_checks += (
            diverse_stats["coverage"]["passed_checks"]
        )

        print(
            f"  {name} | "
            f"Rooms: {diverse_stats['total_rooms']} | "
            f"{diverse_status} - PASS"
        )

    assert total_rooms == 75

    assert total_coverage_checks == 88

    print("Test 19: Diverse unified models - PASS")


    # ==========================================
    # Final summary
    # ==========================================

    stats = get_fundamental_model_statistics(
        garden_context
    )

    print(
        "\n===== FUNDAMENTAL MODEL SUMMARY ====="
    )

    print("Solver status:", status)

    print("Model version:", stats["version"])

    print("Model stage:", stats["stage"])

    print("Total rooms:", stats["total_rooms"])

    print("Indoor rooms:", stats["indoor_rooms"])

    print("Outdoor rooms:", stats["outdoor_rooms"])

    print(
        "Room geometry variables:",
        stats["room_geometry_variables"],
    )

    print(
        "Building geometry variables:",
        stats["building_geometry_variables"],
    )

    print(
        "CP-SAT variables:",
        stats["model_variable_count"],
    )

    print(
        "CP-SAT constraints:",
        stats["model_constraint_count"],
    )

    print(
        "Registered constraints:",
        stats["registered_constraint_count"],
    )

    print(
        "Preliminary status:",
        stats["preliminary_status"],
    )

    print(
        "Coverage checks:",
        f"{stats['coverage']['passed_checks']}/"
        f"{stats['coverage']['total_checks']}",
    )

    print("Model valid:", stats["model_valid"])

    print(
        "\n===== CONSTRAINT CATEGORIES ====="
    )

    for category, count in sorted(
        stats["constraint_categories"].items()
    ):

        print(f"{category}: {count}")

    print("\n===== DIVERSE SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms verified:", total_rooms)

    print(
        "Total coverage checks:",
        total_coverage_checks,
    )

    print(
        "\nAll fundamental model builder "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

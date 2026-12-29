
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    build_fundamental_geometry_model,
    create_cp_sat_solver,
    combine_fundamental_verification_reports,
    get_fundamental_verification_area_summary,
    verify_fundamental_geometry,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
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


def make_context(case_name="Multiple gardens"):

    return build_fundamental_geometry_model(
        get_case(case_name)
    )


def solve(context):

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(
        context["model"]
    )

    assert solver.status_name(status) in (
        "OPTIMAL",
        "FEASIBLE",
    )

    return solver


def expect_value_error(function):

    try:

        function()

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def main():

    print(
        "\n===== FUNDAMENTAL GEOMETRY "
        "VERIFICATION TESTS ====="
    )

    context = make_context()

    solver = solve(context)

    report = verify_fundamental_geometry(
        context,
        solver,
    )


    # Test 1: Unified verification

    assert report["success"]

    print("Test 1: Unified verification - PASS")


    # Test 2: Verification metadata

    assert report["version"] == "1.0"

    assert report["model_stage"] == (
        "fundamental_geometry"
    )

    assert report["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    )

    print("Test 2: Verification metadata - PASS")


    # Test 3: All geometry checks

    assert report["geometry_valid"]

    assert report["total_geometry_checks"] == 5

    assert report["passed_geometry_checks"] == 5

    assert not report["failed_geometry_checks"]

    print("Test 3: Geometry checks - PASS")


    # Test 4: All coverage checks

    assert report["constraint_coverage_valid"]

    assert report["total_coverage_checks"] == 8

    assert report["passed_coverage_checks"] == 8

    print("Test 4: Coverage checks - PASS")


    # Test 5: Zero violations

    assert report["violation_count"] == 0

    assert not report["violations"]

    assert not report["failed_checks"]

    print("Test 5: Zero violations - PASS")


    # Test 6: Room classification

    assert report["total_rooms"] == 8

    assert report["indoor_rooms"] == 6

    assert report["outdoor_rooms"] == 2

    print("Test 6: Room classification - PASS")


    # Test 7: Detailed report preservation

    assert set(report["reports"]) == {
        "plot_containment",
        "mandatory_areas",
        "practical_dimensions",
        "global_non_overlap",
        "spatial_separation",
    }

    assert all(
        item["success"]
        for item in report["reports"].values()
    )

    print("Test 7: Detailed reports - PASS")


    # Test 8: Area consistency

    areas = report["area_summary"]

    assert abs(
        areas["plot_area_sqft"] - 1750
    ) < 1e-6

    assert abs(
        areas["building_area_sqft"]
        - areas["indoor_area_sqft"]
        - areas["unallocated_building_area_sqft"]
    ) < 1e-6

    assert abs(
        areas["plot_area_sqft"]
        - areas["allocated_plot_area_sqft"]
        - areas["unallocated_plot_area_sqft"]
    ) < 1e-6

    assert report["area_summary_verified"]

    print("Test 8: Area consistency - PASS")


    # Test 9: Utilization statistics

    assert 0 < (
        areas["building_utilization_percent"]
    ) <= 100

    assert 0 < (
        areas["plot_utilization_percent"]
    ) <= 100

    assert areas["outdoor_overlap_area_sqft"] == 0

    print("Test 9: Utilization statistics - PASS")


    # Test 10: Individual verification failure

    corrupted_reports = deepcopy(
        report["reports"]
    )

    corrupted_reports[
        "global_non_overlap"
    ]["success"] = False

    corrupted_reports[
        "global_non_overlap"
    ]["violations"] = [
        {
            "type": "room_overlap",
            "room_a": "living_1",
            "room_b": "master_1",
        }
    ]

    corrupted_reports[
        "global_non_overlap"
    ]["violation_count"] = 1

    combined = (
        combine_fundamental_verification_reports(
            corrupted_reports,
            report["coverage"],
        )
    )

    assert not combined["success"]

    assert not combined["geometry_valid"]

    assert combined["constraint_coverage_valid"]

    assert combined["passed_geometry_checks"] == 4

    assert combined["failed_geometry_checks"] == [
        "global_non_overlap"
    ]

    assert combined["violation_count"] == 1

    assert combined["violations"][0][
        "verification_check"
    ] == "global_non_overlap"

    print("Test 10: Geometry failure handling - PASS")


    # Test 11: Coverage failure

    corrupted_coverage = deepcopy(
        report["coverage"]
    )

    corrupted_coverage["success"] = False

    corrupted_coverage["passed_checks"] = 7

    corrupted_coverage["failed_checks"] = [
        "plot_boundaries"
    ]

    corrupted_coverage["checks"][
        "plot_boundaries"
    ] = False

    combined = (
        combine_fundamental_verification_reports(
            report["reports"],
            corrupted_coverage,
        )
    )

    assert not combined["success"]

    assert combined["geometry_valid"]

    assert not combined["constraint_coverage_valid"]

    assert combined["violation_count"] == 1

    assert "constraint_coverage" in (
        combined["failed_checks"]
    )

    print("Test 11: Coverage failure handling - PASS")


    # Test 12: Multiple simultaneous failures

    combined = (
        combine_fundamental_verification_reports(
            corrupted_reports,
            corrupted_coverage,
        )
    )

    assert not combined["success"]

    assert not combined["geometry_valid"]

    assert not combined["constraint_coverage_valid"]

    assert combined["violation_count"] == 2

    assert len(combined["failed_checks"]) == 2

    print("Test 12: Multiple failures - PASS")


    # Test 13: Incomplete verification reports

    incomplete_reports = deepcopy(
        report["reports"]
    )

    incomplete_reports.pop("mandatory_areas")

    expect_value_error(
        lambda:
            combine_fundamental_verification_reports(
                incomplete_reports,
                report["coverage"],
            )
    )

    print("Test 13: Missing report rejection - PASS")


    # Test 14: Inconsistent violation count

    inconsistent_reports = deepcopy(
        corrupted_reports
    )

    inconsistent_reports[
        "global_non_overlap"
    ]["violation_count"] = 0

    expect_value_error(
        lambda:
            combine_fundamental_verification_reports(
                inconsistent_reports,
                report["coverage"],
            )
    )

    print("Test 14: Inconsistent report rejection - PASS")


    # Test 15: Original report preservation

    original_reports = deepcopy(
        report["reports"]
    )

    combined = (
        combine_fundamental_verification_reports(
            report["reports"],
            report["coverage"],
        )
    )

    assert report["reports"] == original_reports

    combined["reports"][
        "plot_containment"
    ]["success"] = False

    assert report["reports"][
        "plot_containment"
    ]["success"]

    print("Test 15: Report preservation - PASS")


    # Test 16: Incomplete model rejection

    incomplete_context = build_geometry_model(
        get_case("Standard 2BHK")
    )

    expect_value_error(
        lambda: verify_fundamental_geometry(
            incomplete_context,
            solver,
        )
    )

    print("Test 16: Incomplete model rejection - PASS")


    # Test 17: Infeasible solution rejection

    infeasible_context = make_context()

    variables = infeasible_context[
        "room_variables"
    ]["living_1"]

    infeasible_context["model"].add(
        variables["x"] == -1
    )

    infeasible_solver = create_cp_sat_solver()

    status = infeasible_solver.solve(
        infeasible_context["model"]
    )

    assert infeasible_solver.status_name(
        status
    ) == "INFEASIBLE"

    expect_value_error(
        lambda: verify_fundamental_geometry(
            infeasible_context,
            infeasible_solver,
        )
    )

    print("Test 17: Infeasible solution rejection - PASS")


    # Test 18: Indoor-only verification

    indoor_context = make_context(
        "Standard 2BHK"
    )

    indoor_solver = solve(indoor_context)

    indoor_report = verify_fundamental_geometry(
        indoor_context,
        indoor_solver,
    )

    assert indoor_report["success"]

    assert indoor_report["indoor_rooms"] == 6

    assert indoor_report["outdoor_rooms"] == 0

    assert indoor_report["area_summary"][
        "outdoor_area_sqft"
    ] == 0

    print("Test 18: Indoor-only verification - PASS")


    # Test 19: JSON serialization

    json.dumps(report)

    print("Test 19: JSON serialization - PASS")


    # Test 20: Zero denominator protection

    zero_area_report = {
        "plot_area_sqft": 0,
        "building_area_sqft": 0,
        "indoor_area_sqft": 0,
        "outdoor_area_sqft": 0,
        "unallocated_building_area_sqft": 0,
        "unallocated_plot_area_sqft": 0,
        "total_outdoor_overlap_area_sqft": 0,
    }

    zero_summary = (
        get_fundamental_verification_area_summary(
            zero_area_report
        )
    )

    assert zero_summary[
        "building_utilization_percent"
    ] is None

    assert zero_summary[
        "plot_utilization_percent"
    ] is None

    print("Test 20: Zero denominator protection - PASS")


    # Test 21: Diverse unified verification

    print("\n--- Diverse unified verification ---")

    total_rooms = 0

    total_geometry_checks = 0

    total_coverage_checks = 0

    total_violations = 0

    for name, raw_spec, validator in VALID_CASES:

        diverse_context = (
            build_fundamental_geometry_model(
                deepcopy(raw_spec)
            )
        )

        diverse_solver = solve(
            diverse_context
        )

        diverse_report = (
            verify_fundamental_geometry(
                diverse_context,
                diverse_solver,
            )
        )

        assert diverse_report["success"]

        total_rooms += diverse_report[
            "total_rooms"
        ]

        total_geometry_checks += diverse_report[
            "passed_geometry_checks"
        ]

        total_coverage_checks += diverse_report[
            "passed_coverage_checks"
        ]

        total_violations += diverse_report[
            "violation_count"
        ]

        print(
            f"  {name} | "
            f"Geometry: "
            f"{diverse_report['passed_geometry_checks']}/5 | "
            f"Coverage: "
            f"{diverse_report['passed_coverage_checks']}/8 "
            f"- PASS"
        )

    assert total_rooms == 75

    assert total_geometry_checks == 55

    assert total_coverage_checks == 88

    assert total_violations == 0

    print("Test 21: Diverse unified verification - PASS")


    # ==========================================
    # Final summary
    # ==========================================

    print(
        "\n===== UNIFIED VERIFICATION SUMMARY ====="
    )

    print("Solver status:", report["solver_status"])

    print("Success:", report["success"])

    print("Geometry valid:", report["geometry_valid"])

    print(
        "Constraint coverage valid:",
        report["constraint_coverage_valid"],
    )

    print("Total rooms:", report["total_rooms"])

    print("Indoor rooms:", report["indoor_rooms"])

    print("Outdoor rooms:", report["outdoor_rooms"])

    print(
        "Geometry checks:",
        f"{report['passed_geometry_checks']}/5",
    )

    print(
        "Coverage checks:",
        f"{report['passed_coverage_checks']}/8",
    )

    print("Violations:", report["violation_count"])

    print("Failed checks:", report["failed_checks"])

    print("\n===== AREA SUMMARY =====")

    for key, value in report["area_summary"].items():

        if isinstance(value, float):

            print(f"{key}: {value:.2f}")

        else:

            print(f"{key}: {value}")

    print("\n===== DIVERSE VERIFICATION SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms:", total_rooms)

    print("Geometry checks:", total_geometry_checks)

    print("Coverage checks:", total_coverage_checks)

    print("Total violations:", total_violations)

    print(
        "\nAll fundamental geometry "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()


from copy import deepcopy
import json
from time import perf_counter

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    create_cp_sat_solver,
    check_preliminary_spatial_feasibility,
    add_all_plot_boundary_constraints,
    validate_mandatory_area_domains,
    add_all_practical_dimension_constraints,
    add_global_non_overlap_constraint,
    initialize_spatial_zone_information,
    create_building_footprint_variables,
    add_all_indoor_containment_constraints,
    add_outdoor_exclusion_constraints,
    get_indoor_containment_summary,
    get_outdoor_exclusion_summary,
    verify_solved_plot_containment,
    verify_solved_mandatory_areas,
    verify_solved_practical_dimensions,
    verify_solved_non_overlap,
    verify_solved_spatial_separation,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# 1. Solver configuration
# ==========================================

SOLVER_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


# ==========================================
# 2. Build complete spatial separation model
# ==========================================

def build_separation_test_context(raw_spec):

    context = build_geometry_model(
        deepcopy(raw_spec),
        config=SOLVER_CONFIG,
    )

    preliminary = (
        check_preliminary_spatial_feasibility(
            context
        )
    )

    if not preliminary["success"]:

        raise ValueError(
            f"Preliminary feasibility failed: "
            f"{preliminary['violations']}"
        )

    # Fundamental constraints.

    add_all_plot_boundary_constraints(context)

    validate_mandatory_area_domains(context)

    add_all_practical_dimension_constraints(
        context
    )

    add_global_non_overlap_constraint(context)

    # Building and spatial zones.

    initialize_spatial_zone_information(context)

    create_building_footprint_variables(context)

    add_all_indoor_containment_constraints(
        context
    )

    add_outdoor_exclusion_constraints(context)

    # Final CP-SAT model validation.

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(validation_error)

    return context


# ==========================================
# 3. Run independent verification
# ==========================================

def run_combined_verification(context, solver):

    reports = {
        "plot_containment":
            verify_solved_plot_containment(
                context, solver
            ),

        "mandatory_areas":
            verify_solved_mandatory_areas(
                context, solver
            ),

        "practical_dimensions":
            verify_solved_practical_dimensions(
                context, solver
            ),

        "global_non_overlap":
            verify_solved_non_overlap(
                context, solver
            ),

        "spatial_separation":
            verify_solved_spatial_separation(
                context, solver
            ),
    }

    failed_checks = [
        name
        for name, report in reports.items()
        if not report["success"]
    ]

    return {
        "success": not failed_checks,

        "total_checks": len(reports),

        "passed_checks": (
            len(reports) - len(failed_checks)
        ),

        "failed_checks": failed_checks,

        "total_violations": sum(
            report["violation_count"]
            for report in reports.values()
        ),

        "reports": reports,
    }


# ==========================================
# 4. Evaluate a single configuration
# ==========================================

def evaluate_configuration(name, raw_spec):

    build_start = perf_counter()

    context = build_separation_test_context(
        raw_spec
    )

    build_time = perf_counter() - build_start

    solver = create_cp_sat_solver(
        SOLVER_CONFIG
    )

    solve_start = perf_counter()

    status = solver.solve(context["model"])

    solve_time = perf_counter() - solve_start

    status_name = solver.status_name(status)

    # Do not read solver variables unless
    # a valid solution is available.

    if status_name not in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        return {
            "name": name,
            "success": False,
            "status": status_name,
            "build_time_seconds": build_time,
            "solve_time_seconds": solve_time,
            "reason": (
                "No verified solution available."
            ),
        }

    verification = run_combined_verification(
        context,
        solver,
    )

    separation = verification["reports"][
        "spatial_separation"
    ]

    indoor_summary = (
        get_indoor_containment_summary(context)
    )

    outdoor_summary = (
        get_outdoor_exclusion_summary(context)
    )

    plot_area = separation["plot_area_sqft"]

    building_area = separation[
        "building_area_sqft"
    ]

    indoor_area = separation[
        "indoor_area_sqft"
    ]

    outdoor_area = separation[
        "outdoor_area_sqft"
    ]

    indoor_count = separation[
        "checked_indoor_rooms"
    ]

    outdoor_count = separation[
        "checked_outdoor_rooms"
    ]

    expected_indoor_constraints = (
        4 * indoor_count + 1
    )

    expected_outdoor_constraints = (
        2 if outdoor_count else 0
    )

    coverage_valid = (
        indoor_summary["all_indoor_rooms_covered"]
        and indoor_summary["area_capacity_applied"]
        and outdoor_summary["all_outdoor_rooms_covered"]
        and indoor_summary["total_constraints"]
        == expected_indoor_constraints
        and outdoor_summary["total_constraints"]
        == expected_outdoor_constraints
    )

    return {
        "name": name,

        "success": (
            verification["success"]
            and coverage_valid
        ),

        "status": status_name,

        "indoor_rooms": indoor_count,

        "outdoor_rooms": outdoor_count,

        "total_rooms": (
            indoor_count + outdoor_count
        ),

        "plot_area_sqft": plot_area,

        "building_area_sqft": building_area,

        "indoor_area_sqft": indoor_area,

        "outdoor_area_sqft": outdoor_area,

        "unallocated_building_area_sqft":
            separation[
                "unallocated_building_area_sqft"
            ],

        "unallocated_plot_area_sqft":
            separation[
                "unallocated_plot_area_sqft"
            ],

        "building_utilization_percent": (
            indoor_area / building_area * 100
        ),

        "plot_utilization_percent": (
            (building_area + outdoor_area)
            / plot_area * 100
        ),

        "outdoor_overlap_area_sqft":
            separation[
                "total_outdoor_overlap_area_sqft"
            ],

        "indoor_constraints":
            indoor_summary["total_constraints"],

        "outdoor_constraints":
            outdoor_summary["total_constraints"],

        "constraint_coverage_valid":
            coverage_valid,

        "verification_checks":
            verification["total_checks"],

        "passed_verification_checks":
            verification["passed_checks"],

        "failed_checks":
            verification["failed_checks"],

        "total_violations":
            verification["total_violations"],

        "build_time_seconds": build_time,

        "solve_time_seconds": solve_time,
    }


# ==========================================
# 5. Print individual results
# ==========================================

def print_configuration_result(result):

    print(
        f"\n--- {result['name']} ---"
    )

    print("Solver status:", result["status"])

    if result["status"] not in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        print("Reason:", result["reason"])

        print("Result: FAIL")

        return

    print(
        "Indoor rooms:",
        result["indoor_rooms"],
    )

    print(
        "Outdoor rooms:",
        result["outdoor_rooms"],
    )

    print(
        "Plot area:",
        f"{result['plot_area_sqft']:.2f} sqft",
    )

    print(
        "Building footprint:",
        f"{result['building_area_sqft']:.2f} sqft",
    )

    print(
        "Indoor area:",
        f"{result['indoor_area_sqft']:.2f} sqft",
    )

    print(
        "Outdoor area:",
        f"{result['outdoor_area_sqft']:.2f} sqft",
    )

    print(
        "Building utilization:",
        f"{result['building_utilization_percent']:.2f}%",
    )

    print(
        "Plot utilization:",
        f"{result['plot_utilization_percent']:.2f}%",
    )

    print(
        "Indoor constraints:",
        result["indoor_constraints"],
    )

    print(
        "Outdoor constraints:",
        result["outdoor_constraints"],
    )

    print(
        "Constraint coverage:",
        result["constraint_coverage_valid"],
    )

    print(
        "Verification checks:",
        f"{result['passed_verification_checks']}/"
        f"{result['verification_checks']}",
    )

    print(
        "Violations:",
        result["total_violations"],
    )

    print(
        "Outdoor overlap:",
        f"{result['outdoor_overlap_area_sqft']:.2f} sqft",
    )

    print(
        "Model building time:",
        f"{result['build_time_seconds']:.4f}s",
    )

    print(
        "Solving time:",
        f"{result['solve_time_seconds']:.4f}s",
    )

    print(
        "Result:",
        "PASS" if result["success"] else "FAIL",
    )


# ==========================================
# 6. Generate aggregate results
# ==========================================

def summarize_results(results):

    solved_results = [
        result
        for result in results
        if result["status"] in (
            "OPTIMAL",
            "FEASIBLE",
        )
    ]

    passed_results = [
        result
        for result in results
        if result["success"]
    ]

    failed_results = [
        result
        for result in results
        if not result["success"]
    ]

    total_solve_time = sum(
        result["solve_time_seconds"]
        for result in results
    )

    return {
        "total_configurations": len(results),

        "passed_configurations":
            len(passed_results),

        "failed_configurations":
            len(failed_results),

        "optimal_solutions": sum(
            result["status"] == "OPTIMAL"
            for result in results
        ),

        "feasible_solutions": sum(
            result["status"] == "FEASIBLE"
            for result in results
        ),

        "total_indoor_rooms": sum(
            result["indoor_rooms"]
            for result in solved_results
        ),

        "total_outdoor_rooms": sum(
            result["outdoor_rooms"]
            for result in solved_results
        ),

        "total_rooms": sum(
            result["total_rooms"]
            for result in solved_results
        ),

        "total_indoor_constraints": sum(
            result["indoor_constraints"]
            for result in solved_results
        ),

        "total_outdoor_constraints": sum(
            result["outdoor_constraints"]
            for result in solved_results
        ),

        "total_verification_checks": sum(
            result["verification_checks"]
            for result in solved_results
        ),

        "passed_verification_checks": sum(
            result["passed_verification_checks"]
            for result in solved_results
        ),

        "total_violations": sum(
            result["total_violations"]
            for result in solved_results
        ),

        "total_outdoor_overlap_area_sqft": sum(
            result["outdoor_overlap_area_sqft"]
            for result in solved_results
        ),

        "total_solve_time_seconds":
            total_solve_time,

        "average_solve_time_seconds": (
            total_solve_time / len(results)
            if results else 0
        ),

        "failed_cases": [
            {
                "name": result["name"],
                "status": result["status"],
                "failed_checks":
                    result.get("failed_checks", []),
                "reason":
                    result.get("reason"),
            }
            for result in failed_results
        ],
    }


# ==========================================
# 7. Main test runner
# ==========================================

def main():

    print(
        "\n===== DIVERSE SPATIAL "
        "SEPARATION TESTS ====="
    )

    results = []

    for name, raw_spec, validator in VALID_CASES:

        result = evaluate_configuration(
            name,
            raw_spec,
        )

        results.append(result)

        print_configuration_result(result)

    summary = summarize_results(results)

    # Confirm that reports are JSON serializable.

    json.dumps({
        "results": results,
        "summary": summary,
    })

    print(
        "\n===== DIVERSE SPATIAL "
        "SEPARATION SUMMARY ====="
    )

    for key, value in summary.items():

        if isinstance(value, float):

            print(f"{key}: {value:.4f}")

        else:

            print(f"{key}: {value}")

    # Final aggregate assertions.

    assert summary["total_configurations"] == 11

    assert summary["failed_configurations"] == 0, (
        summary["failed_cases"]
    )

    assert summary["passed_configurations"] == 11

    assert summary["total_indoor_rooms"] == 70

    assert summary["total_outdoor_rooms"] == 5

    assert summary["total_rooms"] == 75

    assert summary["total_indoor_constraints"] == 291

    assert summary["total_outdoor_constraints"] == 6

    assert summary["total_verification_checks"] == 55

    assert summary["passed_verification_checks"] == 55

    assert summary["total_violations"] == 0

    assert (
        summary["total_outdoor_overlap_area_sqft"]
        == 0
    )

    print(
        "\nAll diverse spatial separation "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

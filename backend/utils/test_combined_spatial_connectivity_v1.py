
"""
Combined Indoor-Outdoor Connectivity Tests
============================================

Stage 4 - Milestone 6 - Step 6.7.3
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_connectivity_information,
    get_spatial_connectivity_summary,
    execute_directional_solver,
    extract_solved_directional_geometry,
    verify_spatial_connectivity_geometry,
    verify_solved_spatial_connectivity,
    verify_geometry_with_spatial_connectivity,
)

from utils.test_spatial_connectivity_classification_v1 import (
    create_context,
    LIVING,
    MASTER,
    KITCHEN,
    BATHROOM,
    GARDEN,
    PARKING,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def solve_context(context):

    execution = execute_directional_solver(
        context
    )

    assert execution["result"]["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    ), execution["result"]

    return execution["solver"]


def main():

    print(
        "\n===== COMBINED SPATIAL "
        "CONNECTIVITY TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. COMBINED MODEL PREPARATION
    # ========================================================

    print("\n--- Combined model preparation ---")

    context = create_context()

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    initialize_spatial_connectivity_information(
        context
    )

    summary = get_spatial_connectivity_summary(
        context
    )

    check(
        "Six mandatory requirements prepared",
        summary["total_requirements"] == 6,
    )

    check(
        "Three perimeter requirements prepared",
        summary["perimeter_contact_requirements"] == 3,
    )

    check(
        "Two unique perimeter contacts",
        summary["unique_perimeter_contacts"] == 2,
    )

    check(
        "Perimeter verification implemented",
        summary["perimeter_verification_implemented"],
    )

    check(
        "Mathematical model valid",
        not context["model"].validate(),
    )

    # ========================================================
    # 2. ACTUAL CP-SAT SOLVING
    # ========================================================

    print("\n--- Actual CP-SAT solving ---")

    solver = solve_context(context)

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    rectangles = geometry["rectangles"]
    building = geometry["building"]

    check(
        "Six room geometries extracted",
        len(rectangles) == 6,
    )

    check(
        "Building footprint extracted",
        building["width"] > 0
        and building["length"] > 0,
    )

    report = verify_solved_spatial_connectivity(
        context,
        solver,
    )

    check(
        "Feasible solver status",
        report["solver_status"] in (
            "OPTIMAL",
            "FEASIBLE",
        ),
    )

    check(
        "Actual CP-SAT geometry verified",
        report["geometry_source"]
        == "cp_sat_solution",
    )

    check(
        "Perimeter verification successful",
        report["success"],
    )

    check(
        "Three perimeter requirements verified",
        report["total_perimeter_requirements"] == 3,
    )

    check(
        "All three requirements passed",
        report["passed_perimeter_requirements"] == 3,
    )

    check(
        "No failed perimeter requirements",
        report["failed_perimeter_requirements"] == 0,
    )

    check(
        "Two unique perimeter contacts verified",
        report["verified_unique_perimeter_contacts"] == 2,
    )

    check(
        "Zero failed unique contacts",
        report["failed_unique_perimeter_contacts"] == 0,
    )

    check(
        "Full perimeter satisfaction",
        report["perimeter_satisfaction_percentage"]
        == 100.0,
    )

    check(
        "No perimeter violations",
        report["violation_count"] == 0,
    )

    # ========================================================
    # 3. INDIVIDUAL REQUIREMENT VERIFICATION
    # ========================================================

    print("\n--- Individual perimeter requirements ---")

    for requirement in report["reports"]:

        label = (
            requirement["source"]
            + " -> "
            + requirement["target"]
        )

        check(
            f"{label}: requirement satisfied",
            requirement["success"],
        )

        check(
            f"{label}: indoor containment valid",
            requirement["indoor_contained"],
        )

        check(
            f"{label}: outdoor exclusion valid",
            requirement["outdoor_excluded"],
        )

        check(
            f"{label}: shared boundary valid",
            requirement["shared_boundary_satisfied"],
        )

        check(
            f"{label}: building perimeter valid",
            requirement["perimeter_contact_satisfied"],
        )

        check(
            f"{label}: minimum contact length valid",
            all(
                boundary["shared_length"] >= 36
                for boundary in requirement[
                    "perimeter_boundaries"
                ]
            ),
        )

    # ========================================================
    # 4. SEMANTIC CONTACT REUSE
    # ========================================================

    print("\n--- Semantic contact reuse ---")

    garden_reports = [
        item
        for item in report["reports"]
        if item["outdoor_room"] == GARDEN
    ]

    check(
        "Two garden requirements preserved",
        len(garden_reports) == 2,
    )

    check(
        "Garden access and attachment share contact",
        len({
            item["contact_id"]
            for item in garden_reports
        }) == 1,
    )

    check(
        "Both garden requirements verified",
        all(
            item["success"]
            for item in garden_reports
        ),
    )

    check(
        "Original relationship types preserved",
        {
            item["relationship_type"]
            for item in garden_reports
        } == {"access", "attachment"},
    )

    # ========================================================
    # 5. COMBINED VERIFICATION
    # ========================================================

    print("\n--- Combined verification layers ---")

    combined = (
        verify_geometry_with_spatial_connectivity(
            context,
            solver,
        )
    )

    check(
        "Combined verification successful",
        combined["success"],
    )

    check(
        "Fundamental geometry verified",
        combined["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        combined["directional_verified"],
    )

    check(
        "Perimeter connectivity verified",
        combined["perimeter_connectivity_verified"],
    )

    check(
        "Zero combined perimeter violations",
        combined["perimeter_violation_count"] == 0,
    )

    check(
        "Full connectivity verification remains pending",
        not combined["all_connectivity_verified"],
    )

    check(
        "Doors not falsely verified",
        not combined["doors_verified"],
    )

    # ========================================================
    # 6. INDEPENDENT GEOMETRY TAMPERING
    # ========================================================

    print("\n--- Independent geometry tampering ---")

    modified = deepcopy(rectangles)

    # Move garden entirely beyond the building.
    # This intentionally invalidates living-garden
    # connectivity.

    modified[GARDEN]["x"] = (
        building["x"]
        + building["width"]
        + rectangles[LIVING]["width"]
        + 100
    )

    tampered = verify_spatial_connectivity_geometry(
        context,
        modified,
        building,
    )

    check(
        "Tampered geometry rejected",
        not tampered["success"],
    )

    check(
        "Two garden requirements failed",
        tampered["failed_perimeter_requirements"] == 2,
    )

    check(
        "Only one unique contact failed",
        tampered["failed_unique_perimeter_contacts"] == 1,
    )

    check(
        "Parking requirement remains valid",
        tampered["passed_perimeter_requirements"] == 1,
    )

    check(
        "Garden violations identified",
        all(
            GARDEN in (
                violation["source"],
                violation["target"],
            )
            for violation in tampered["violations"]
        ),
    )

    # ========================================================
    # 7. MISSING GEOMETRY
    # ========================================================

    print("\n--- Missing geometry validation ---")

    incomplete = deepcopy(rectangles)

    del incomplete[GARDEN]

    check(
        "Missing required rectangle rejected",
        raises_value_error(
            lambda: verify_spatial_connectivity_geometry(
                context,
                incomplete,
                building,
            )
        ),
    )

    uninitialized = create_context()

    check(
        "Uninitialized spatial information rejected",
        raises_value_error(
            lambda: verify_spatial_connectivity_geometry(
                uninitialized,
                rectangles,
                building,
            )
        ),
    )

    # ========================================================
    # 8. NO PERIMETER REQUIREMENTS
    # ========================================================

    print("\n--- Empty perimeter requirements ---")

    empty_context = create_context(
        include_requirements=False
    )

    initialize_spatial_connectivity_information(
        empty_context
    )

    empty_solver = solve_context(
        empty_context
    )

    empty_report = (
        verify_solved_spatial_connectivity(
            empty_context,
            empty_solver,
        )
    )

    check(
        "Empty perimeter configuration feasible",
        empty_report["solver_status"] in (
            "OPTIMAL",
            "FEASIBLE",
        ),
    )

    check(
        "Empty verification successful",
        empty_report["success"],
    )

    check(
        "Zero perimeter requirements",
        empty_report["total_perimeter_requirements"] == 0,
    )

    check(
        "Zero unique perimeter contacts",
        empty_report["unique_perimeter_contacts"] == 0,
    )

    check(
        "Zero violations for empty configuration",
        empty_report["violation_count"] == 0,
    )

    check(
        "Empty mandatory requirements satisfied",
        empty_report[
            "perimeter_satisfaction_percentage"
        ] == 100.0,
    )

    # ========================================================
    # 9. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original garden geometry unchanged",
        rectangles[GARDEN]["x"]
        != modified[GARDEN]["x"],
    )

    check(
        "Verification report JSON serialization",
        json.loads(json.dumps(report)) == report,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    compact_summary = {
        key: value
        for key, value in report.items()
        if key != "reports"
    }

    print(
        "\n===== COMBINED SPATIAL "
        "CONNECTIVITY SUMMARY ====="
    )

    print(json.dumps(compact_summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll combined spatial connectivity "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

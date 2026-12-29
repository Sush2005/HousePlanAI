
"""
Mandatory Connectivity Verification Tests
==========================================

Stage 4 - Milestone 6 - Step 6.8.2
"""

import json
import math

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_connectivity_information,
    collect_mandatory_connectivity_requirements,
    get_verification_contact_key,
    verify_mandatory_connectivity_geometry,
    verify_solved_mandatory_connectivity,
    extract_solved_directional_geometry,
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

from utils.test_combined_spatial_connectivity_v1 import (
    solve_context,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def main():

    print(
        "\n===== MANDATORY CONNECTIVITY "
        "VERIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. REQUIREMENT COLLECTION
    # ========================================================

    print("\n--- Mandatory requirement collection ---")

    context = create_context()

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    requirements = (
        collect_mandatory_connectivity_requirements(
            context
        )
    )

    check(
        "Six mandatory requirements collected",
        len(requirements) == 6,
    )

    check(
        "All collected requirements mandatory",
        all(
            requirement["priority"] == "hard"
            for requirement in requirements
        ),
    )

    check(
        "Two adjacency requirements",
        sum(
            item["verification_category"] == "adjacency"
            for item in requirements
        ) == 2,
    )

    check(
        "One connection requirement",
        sum(
            item["verification_category"] == "connection"
            for item in requirements
        ) == 1,
    )

    check(
        "One access requirement",
        sum(
            item["verification_category"] == "access"
            for item in requirements
        ) == 1,
    )

    check(
        "Two attachment requirements",
        sum(
            item["verification_category"] == "attachment"
            for item in requirements
        ) == 2,
    )

    check(
        "Collection independent of spatial initialization",
        "spatial_connectivity_information" not in context,
    )

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    # ========================================================
    # 2. CANONICAL CONTACT KEYS
    # ========================================================

    print("\n--- Canonical verification contact keys ---")

    garden_requirements = [
        item for item in requirements
        if {item["source"], item["target"]}
        == {LIVING, GARDEN}
    ]

    check(
        "Two living-garden requirements preserved",
        len(garden_requirements) == 2,
    )

    check(
        "Equivalent reversed contacts share key",
        get_verification_contact_key(
            garden_requirements[0]
        )
        == get_verification_contact_key(
            garden_requirements[1]
        ),
    )

    check(
        "Five unique geometric contacts",
        len({
            get_verification_contact_key(item)
            for item in requirements
        }) == 5,
    )

    forward = {
        "source": LIVING,
        "target": GARDEN,
        "minimum_required": 36,
        "allowed_sides": ["right"],
    }

    reverse = {
        "source": GARDEN,
        "target": LIVING,
        "minimum_required": 36,
        "allowed_sides": ["left"],
    }

    check(
        "Restricted reversed sides normalized",
        get_verification_contact_key(forward)
        == get_verification_contact_key(reverse),
    )

    check(
        "Different minimum creates different key",
        get_verification_contact_key(forward)
        != get_verification_contact_key({
            **forward,
            "minimum_required": 48,
        }),
    )

    check(
        "Different side creates different key",
        get_verification_contact_key(forward)
        != get_verification_contact_key({
            **forward,
            "allowed_sides": ["left"],
        }),
    )

    check(
        "Self-contact key rejected",
        raises_value_error(
            lambda: get_verification_contact_key({
                **forward,
                "target": LIVING,
            })
        ),
    )

    # ========================================================
    # 3. ACTUAL CP-SAT SOLUTION
    # ========================================================

    print("\n--- Mandatory connectivity solving ---")

    initialize_spatial_connectivity_information(
        context
    )

    solver = solve_context(context)

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    rectangles = geometry["rectangles"]
    building = geometry["building"]

    original_rectangles = deepcopy(rectangles)

    report = verify_solved_mandatory_connectivity(
        context,
        solver,
    )

    check(
        "Mandatory verification successful",
        report["success"],
    )

    check(
        "Actual solved geometry verified",
        report["geometry_source"] == "cp_sat_solution",
    )

    check(
        "Feasible solver status",
        report["solver_status"] in (
            "OPTIMAL",
            "FEASIBLE",
        ),
    )

    check(
        "Six mandatory requirements evaluated",
        report["total_mandatory_requirements"] == 6,
    )

    check(
        "All six requirements passed",
        report["passed_mandatory_requirements"] == 6,
    )

    check(
        "Zero failed requirements",
        report["failed_mandatory_requirements"] == 0,
    )

    check(
        "Full mandatory satisfaction",
        report["mandatory_satisfaction_percentage"]
        == 100.0,
    )

    check(
        "Five unique contacts",
        report["unique_geometric_contacts"] == 5,
    )

    check(
        "Five unique contacts verified",
        report["verified_unique_contacts"] == 5,
    )

    check(
        "Zero failed unique contacts",
        report["failed_unique_contacts"] == 0,
    )

    check(
        "Zero mandatory violations",
        report["violation_count"] == 0,
    )

    # ========================================================
    # 4. CATEGORY-WISE VERIFICATION
    # ========================================================

    print("\n--- Category-wise verification ---")

    expected_categories = {
        "adjacency": 2,
        "connection": 1,
        "access": 1,
        "attachment": 2,
    }

    for category, expected in expected_categories.items():

        summary = report["category_summary"][category]

        check(
            f"{category}: total correct",
            summary["total"] == expected,
        )

        check(
            f"{category}: all requirements passed",
            summary["passed"] == expected,
        )

        check(
            f"{category}: zero failures",
            summary["failed"] == 0,
        )

        check(
            f"{category}: full satisfaction",
            summary["satisfaction_percentage"] == 100.0,
        )

    # ========================================================
    # 5. SPATIAL AND DIRECT ACCESS SUMMARY
    # ========================================================

    print("\n--- Spatial and direct access summary ---")

    check(
        "Two indoor-indoor requirements",
        report["spatial_counts"]["indoor_indoor"] == 2,
    )

    check(
        "Three indoor-outdoor requirements",
        report["spatial_counts"]["indoor_outdoor"] == 3,
    )

    check(
        "One outdoor-outdoor requirement",
        report["spatial_counts"]["outdoor_outdoor"] == 1,
    )

    check(
        "Four direct access requirements",
        report["direct_access_requirements"] == 4,
    )

    check(
        "All direct access geometry ready",
        report["direct_access_geometry_ready"] == 4,
    )

    check(
        "Zero unready direct access requirements",
        report["direct_access_geometry_not_ready"] == 0,
    )

    check(
        "Four pending semantic door requirements",
        report["door_requirements_pending"] == 4,
    )

    check(
        "Actual doors not falsely verified",
        not report["doors_verified"],
    )

    check(
        "Constraint coverage not falsely verified",
        not report["constraint_coverage_verified"],
    )

    # ========================================================
    # 6. TAMPERED GARDEN GEOMETRY
    # ========================================================

    print("\n--- Tampered garden geometry ---")

    modified = deepcopy(rectangles)

    modified[GARDEN]["x"] = max(
        rectangle["x"] + rectangle["width"]
        for rectangle in rectangles.values()
    ) + 100

    tampered = verify_mandatory_connectivity_geometry(
        context,
        modified,
        building,
    )

    check(
        "Disconnected garden rejected",
        not tampered["success"],
    )

    check(
        "Three garden requirements failed",
        tampered["failed_mandatory_requirements"] == 3,
    )

    check(
        "Three unrelated requirements remain valid",
        tampered["passed_mandatory_requirements"] == 3,
    )

    check(
        "Two unique geometric contacts failed",
        tampered["failed_unique_contacts"] == 2,
    )

    check(
        "Mandatory satisfaction reduced to 50 percent",
        tampered["mandatory_satisfaction_percentage"]
        == 50.0,
    )

    check(
        "One adjacency failed",
        tampered["category_summary"]["adjacency"]["failed"]
        == 1,
    )

    check(
        "One access failed",
        tampered["category_summary"]["access"]["failed"]
        == 1,
    )

    check(
        "One attachment failed",
        tampered["category_summary"]["attachment"]["failed"]
        == 1,
    )

    check(
        "Parking connection remains valid",
        tampered["category_summary"]["connection"]["passed"]
        == 1,
    )

    check(
        "Two direct access requirements not ready",
        tampered["direct_access_geometry_not_ready"] == 2,
    )

    check(
        "All violations identify garden",
        all(
            GARDEN in (
                item["source"],
                item["target"],
            )
            for item in tampered["violations"]
        ),
    )

    # ========================================================
    # 7. TAMPERED BATHROOM GEOMETRY
    # ========================================================

    print("\n--- Tampered bathroom geometry ---")

    modified = deepcopy(rectangles)

    modified[BATHROOM]["x"] = max(
        rectangle["x"] + rectangle["width"]
        for rectangle in rectangles.values()
    ) + 100

    bathroom_report = (
        verify_mandatory_connectivity_geometry(
            context,
            modified,
            building,
        )
    )

    check(
        "Disconnected bathroom rejected",
        not bathroom_report["success"],
    )

    check(
        "Only one mandatory requirement failed",
        bathroom_report["failed_mandatory_requirements"]
        == 1,
    )

    check(
        "Five mandatory requirements remain valid",
        bathroom_report["passed_mandatory_requirements"]
        == 5,
    )

    check(
        "Bathroom attachment failure identified",
        bathroom_report["violations"][0]["source"]
        == BATHROOM
        and bathroom_report["violations"][0]["target"]
        == MASTER,
    )

    check(
        "Mandatory satisfaction approximately 83.33 percent",
        math.isclose(
            bathroom_report[
                "mandatory_satisfaction_percentage"
            ],
            5 / 6 * 100,
        ),
    )

    # ========================================================
    # 8. MISSING GEOMETRY
    # ========================================================

    print("\n--- Missing geometry validation ---")

    incomplete = deepcopy(rectangles)

    del incomplete[GARDEN]

    check(
        "Missing required room rejected",
        raises_value_error(
            lambda: verify_mandatory_connectivity_geometry(
                context,
                incomplete,
                building,
            )
        ),
    )

    check(
        "Missing building geometry rejected",
        raises_value_error(
            lambda: verify_mandatory_connectivity_geometry(
                context,
                rectangles,
            )
        ),
    )

    # ========================================================
    # 9. EMPTY MANDATORY REQUIREMENTS
    # ========================================================

    print("\n--- Empty mandatory requirements ---")

    empty_context = create_context(
        include_requirements=False
    )

    empty_solver = solve_context(empty_context)

    empty_report = (
        verify_solved_mandatory_connectivity(
            empty_context,
            empty_solver,
        )
    )

    check(
        "Empty mandatory configuration accepted",
        empty_report["success"],
    )

    check(
        "Zero mandatory requirements",
        empty_report["total_mandatory_requirements"] == 0,
    )

    check(
        "Zero unique contacts",
        empty_report["unique_geometric_contacts"] == 0,
    )

    check(
        "Zero mandatory violations",
        empty_report["violation_count"] == 0,
    )

    check(
        "Empty requirements considered satisfied",
        empty_report["mandatory_satisfaction_percentage"]
        == 100.0,
    )

    check(
        "Zero pending door requirements",
        empty_report["door_requirements_pending"] == 0,
    )

    # ========================================================
    # 10. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original solved rectangles unchanged",
        rectangles == original_rectangles,
    )

    check(
        "Mandatory report JSON serializable",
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
        "\n===== MANDATORY CONNECTIVITY "
        "VERIFICATION SUMMARY ====="
    )

    print(json.dumps(compact_summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll mandatory connectivity "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()

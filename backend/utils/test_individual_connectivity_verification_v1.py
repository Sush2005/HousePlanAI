
"""
Individual Connectivity Verification Tests
===========================================

Stage 4 - Milestone 6 - Step 6.8.1
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    initialize_spatial_connectivity_information,
    get_spatial_connectivity_summary,
    verify_individual_connectivity_requirement,
    verify_solved_connectivity_requirement,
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
        "\n===== INDIVIDUAL CONNECTIVITY "
        "VERIFICATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. PREPARE AND SOLVE MODEL
    # ========================================================

    print("\n--- Model preparation ---")

    context = create_context()

    initialize_spatial_connectivity_information(
        context
    )

    summary = get_spatial_connectivity_summary(
        context
    )

    requirements = [
        requirement
        for group in summary["groups"].values()
        for requirement in group
    ]

    solver = solve_context(context)

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    rectangles = geometry["rectangles"]
    building = geometry["building"]

    original_rectangles = deepcopy(rectangles)
    original_building = deepcopy(building)
    original_requirements = deepcopy(requirements)

    check(
        "Six mandatory requirements available",
        len(requirements) == 6,
    )

    check(
        "Six room rectangles extracted",
        len(rectangles) == 6,
    )

    check(
        "Building geometry available",
        building["width"] > 0
        and building["length"] > 0,
    )

    # ========================================================
    # 2. VERIFY EVERY INDIVIDUAL REQUIREMENT
    # ========================================================

    print("\n--- Individual requirement verification ---")

    reports = []

    for requirement in requirements:

        report = verify_individual_connectivity_requirement(
            context,
            requirement,
            rectangles,
            building,
        )

        reports.append(report)

        label = (
            requirement["type"]
            + ": "
            + requirement["source"]
            + " -> "
            + requirement["target"]
        )

        check(
            f"{label}: geometry satisfied",
            report["geometry_satisfied"],
        )

        check(
            f"{label}: shared boundary satisfied",
            report["shared_boundary_satisfied"],
        )

        check(
            f"{label}: valid boundary available",
            report["matching_boundary_count"] >= 1,
        )

        check(
            f"{label}: minimum length satisfied",
            all(
                boundary["shared_length"]
                >= report["minimum_required"]
                for boundary in report[
                    "matching_boundaries"
                ]
            ),
        )

        check(
            f"{label}: original direction preserved",
            report["source"] == requirement["source"]
            and report["target"] == requirement["target"],
        )

        check(
            f"{label}: no violations",
            report["violation_count"] == 0,
        )

    # ========================================================
    # 3. RELATIONSHIP SEMANTICS
    # ========================================================

    print("\n--- Relationship semantics ---")

    adjacency_reports = [
        report for report in reports
        if report["relationship_type"] == "adjacent_to"
    ]

    direct_access_reports = [
        report for report in reports
        if report["requires_direct_access"]
    ]

    attachment_reports = [
        report for report in reports
        if report["relationship_type"] == "attachment"
    ]

    check(
        "Two adjacency requirements verified",
        len(adjacency_reports) == 2,
    )

    check(
        "Adjacency does not require direct access",
        all(
            not report["requires_direct_access"]
            for report in adjacency_reports
        ),
    )

    check(
        "Adjacency has no pending door requirement",
        all(
            not report["door_planning_pending"]
            for report in adjacency_reports
        ),
    )

    check(
        "Four direct access requirements verified",
        len(direct_access_reports) == 4,
    )

    check(
        "Direct access geometry ready",
        all(
            report["direct_access_geometry_ready"]
            for report in direct_access_reports
        ),
    )

    check(
        "Actual door planning remains pending",
        all(
            report["door_planning_pending"]
            for report in direct_access_reports
        ),
    )

    check(
        "Two attachment requirements verified",
        len(attachment_reports) == 2,
    )

    check(
        "All attachments remain mandatory",
        all(
            report["priority"] == "hard"
            for report in attachment_reports
        ),
    )

    check(
        "No actual doors falsely verified",
        all(
            not report["doors_verified"]
            for report in reports
        ),
    )

    # ========================================================
    # 4. SPATIAL CLASSIFICATION
    # ========================================================

    print("\n--- Spatial connectivity verification ---")

    indoor_reports = [
        report for report in reports
        if report["connectivity_type"] == "indoor_indoor"
    ]

    perimeter_reports = [
        report for report in reports
        if report["connectivity_type"] == "indoor_outdoor"
    ]

    outdoor_reports = [
        report for report in reports
        if report["connectivity_type"] == "outdoor_outdoor"
    ]

    check(
        "Two indoor-indoor requirements verified",
        len(indoor_reports) == 2,
    )

    check(
        "Three indoor-outdoor requirements verified",
        len(perimeter_reports) == 3,
    )

    check(
        "One outdoor-outdoor requirement verified",
        len(outdoor_reports) == 1,
    )

    check(
        "All perimeter contacts satisfied",
        all(
            report["perimeter_contact_satisfied"]
            for report in perimeter_reports
        ),
    )

    check(
        "Indoor contacts do not require perimeter",
        all(
            not report["requires_perimeter_contact"]
            for report in indoor_reports
        ),
    )

    check(
        "Outdoor contacts do not require perimeter",
        all(
            not report["requires_perimeter_contact"]
            for report in outdoor_reports
        ),
    )

    # ========================================================
    # 5. SOLVED GEOMETRY WRAPPER
    # ========================================================

    print("\n--- Solved geometry verification ---")

    for requirement in requirements:

        report = verify_solved_connectivity_requirement(
            context,
            solver,
            requirement,
        )

        check(
            "Solved requirement verified: "
            + requirement["type"],
            report["success"]
            and report["geometry_source"]
            == "cp_sat_solution",
        )

    # ========================================================
    # 6. INVALID GEOMETRY
    # ========================================================

    print("\n--- Independent geometry tampering ---")

    kitchen_requirement = next(
        requirement
        for requirement in requirements
        if requirement["type"] == "adjacent_to"
        and KITCHEN in (
            requirement["source"],
            requirement["target"],
        )
    )

    modified = deepcopy(rectangles)

    modified[KITCHEN]["x"] = (
        rectangles[LIVING]["x"]
        + rectangles[LIVING]["width"]
        + 100
    )

    report = verify_individual_connectivity_requirement(
        context,
        kitchen_requirement,
        modified,
        building,
    )

    check(
        "Disconnected adjacency rejected",
        not report["success"],
    )

    check(
        "Shared boundary failure identified",
        not report["shared_boundary_satisfied"],
    )

    check(
        "Correct violation recorded",
        "shared_boundary_requirement_failed"
        in report["violations"],
    )

    garden_requirement = next(
        requirement
        for requirement in requirements
        if requirement["type"] == "access"
        and requirement["target"] == GARDEN
    )

    modified = deepcopy(rectangles)

    modified[GARDEN]["x"] = (
        building["x"]
        + building["width"]
        + 100
    )

    report = verify_individual_connectivity_requirement(
        context,
        garden_requirement,
        modified,
        building,
    )

    check(
        "Disconnected garden access rejected",
        not report["success"],
    )

    check(
        "Perimeter failure identified",
        not report["perimeter_contact_satisfied"],
    )

    check(
        "Direct access geometry not ready",
        not report["direct_access_geometry_ready"],
    )

    # ========================================================
    # 7. SOFT REQUIREMENT EVALUATION
    # ========================================================

    print("\n--- Soft requirement evaluation ---")

    soft_requirement = {
        "type": "adjacent_to",
        "source": KITCHEN,
        "target": LIVING,
        "priority": "soft",
        "weight": 8,
    }

    report = verify_individual_connectivity_requirement(
        context,
        soft_requirement,
        rectangles,
        building,
    )

    check(
        "Satisfied soft requirement evaluated",
        report["geometry_satisfied"],
    )

    check(
        "Soft priority preserved",
        report["priority"] == "soft",
    )

    modified = deepcopy(rectangles)

    modified[KITCHEN]["x"] = (
        rectangles[LIVING]["x"]
        + rectangles[LIVING]["width"]
        + 100
    )

    report = verify_individual_connectivity_requirement(
        context,
        soft_requirement,
        modified,
        building,
    )

    check(
        "Unsatisfied soft preference detected",
        not report["geometry_satisfied"],
    )

    check(
        "Unsatisfied preference remains soft",
        report["priority"] == "soft",
    )

    # ========================================================
    # 8. INVALID REQUIREMENTS
    # ========================================================

    print("\n--- Invalid requirements ---")

    def verify(requirement, room_geometry=None):

        return verify_individual_connectivity_requirement(
            context,
            requirement,
            rectangles
            if room_geometry is None
            else room_geometry,
            building,
        )

    check(
        "Unknown source rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "source": "unknown_room",
            })
        ),
    )

    check(
        "Unknown target rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "target": "unknown_room",
            })
        ),
    )

    check(
        "Self-connectivity rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "target": kitchen_requirement["source"],
            })
        ),
    )

    check(
        "Unsupported relationship rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "type": "near",
            })
        ),
    )

    check(
        "Invalid priority rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "priority": "invalid",
            })
        ),
    )

    check(
        "Zero minimum rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "minimum_required": 0,
            })
        ),
    )

    check(
        "Invalid contact side rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "allowed_sides": ["diagonal"],
            })
        ),
    )

    check(
        "Incorrect direct access semantics rejected",
        raises_value_error(
            lambda: verify({
                **kitchen_requirement,
                "requires_direct_access": True,
            })
        ),
    )

    check(
        "Missing room geometry rejected",
        raises_value_error(
            lambda: verify(
                kitchen_requirement,
                {},
            )
        ),
    )

    check(
        "Missing perimeter geometry rejected",
        raises_value_error(
            lambda: verify_individual_connectivity_requirement(
                context,
                garden_requirement,
                rectangles,
            )
        ),
    )

    bathroom_requirement = next(
        requirement
        for requirement in requirements
        if requirement["type"] == "attachment"
        and requirement["source"] == BATHROOM
    )

    check(
        "Incorrect attachment parent rejected",
        raises_value_error(
            lambda: verify({
                **bathroom_requirement,
                "target": LIVING,
            })
        ),
    )

    check(
        "Soft attachment rejected",
        raises_value_error(
            lambda: verify({
                **bathroom_requirement,
                "priority": "soft",
            })
        ),
    )

    # ========================================================
    # 9. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original rectangles unchanged",
        rectangles == original_rectangles,
    )

    check(
        "Original building unchanged",
        building == original_building,
    )

    check(
        "Original requirements unchanged",
        requirements == original_requirements,
    )

    check(
        "Reports JSON serializable",
        json.loads(json.dumps(reports)) == reports,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    final_summary = {
        "total_requirements": len(reports),

        "passed_requirements": sum(
            report["success"]
            for report in reports
        ),

        "failed_requirements": sum(
            not report["success"]
            for report in reports
        ),

        "indoor_indoor_requirements":
            len(indoor_reports),

        "indoor_outdoor_requirements":
            len(perimeter_reports),

        "outdoor_outdoor_requirements":
            len(outdoor_reports),

        "direct_access_requirements":
            len(direct_access_reports),

        "attachment_requirements":
            len(attachment_reports),

        "doors_verified": False,
    }

    print(
        "\n===== INDIVIDUAL CONNECTIVITY "
        "SUMMARY ====="
    )

    print(json.dumps(final_summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll individual connectivity "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()

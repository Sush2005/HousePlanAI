
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    add_all_regional_relationship_constraints,
    add_all_central_relationship_constraints,
    verify_directional_geometry,
    verify_solved_directional_geometry,
    verify_fundamental_and_directional_geometry,
    extract_solved_directional_geometry,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    make_context,
    make_relationship,
    solve_verified,
    expect_value_error,
)

from utils.test_regional_constraints_v1 import (
    make_regional_relationship,
)

from utils.test_central_constraints_v1 import (
    make_central_relationship,
)

from utils.test_directional_verification_report_v1 import (
    make_geometry,
    make_building,
    get_valid_relationships,
)


# ==========================================
# 1. Test helpers
# ==========================================

def add_directional_constraints(context):

    add_all_horizontal_relationship_constraints(
        context
    )

    add_all_vertical_relationship_constraints(
        context
    )

    add_all_regional_relationship_constraints(
        context
    )

    add_all_central_relationship_constraints(
        context
    )

    return context


def build_test_context(raw_spec):

    context = build_fundamental_geometry_model(
        deepcopy(raw_spec),
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_directional_constraints(context)

    return context


def solve_and_verify(context):

    solver = solve_verified(context)

    report = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    assert report["success"], report

    assert report["fundamental_verified"]

    assert report["directional_verified"]

    assert report["hard_violation_count"] == 0

    return solver, report


# ==========================================
# 2. Main tests
# ==========================================

def main():

    print(
        "\n===== DIVERSE DIRECTIONAL "
        "VERIFICATION TESTS ====="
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
    # 3. Positive verification tests
    # ======================================

    context = make_context(
        get_valid_relationships()
    )

    add_directional_constraints(context)

    solver, report = solve_and_verify(context)

    check(
        "Complete positive verification",
        report["success"]
        and report[
            "passed_verification_layers"
        ] == 2,
    )

    check(
        "All hard directions satisfied",
        report[
            "hard_directional_satisfaction"
        ] == 100,
    )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    manual_report = verify_directional_geometry(
        context,
        geometry["rectangles"],
        geometry["building"],
    )

    solved_report = verify_solved_directional_geometry(
        context,
        solver,
    )

    check(
        "Manual and solved verification agreement",
        manual_report["evaluations"]
        == solved_report["evaluations"]
        and manual_report["hard_summary"]
        == solved_report["hard_summary"],
    )

    check(
        "Complete relationship accounting",
        manual_report["total_input_relationships"]
        == (
            manual_report[
                "total_evaluated_relationships"
            ]
            + manual_report[
                "total_deferred_relationships"
            ]
        ),
    )


    # ======================================
    # 4. Negative geometry verification
    # ======================================

    context = make_context(
        get_valid_relationships()
    )

    rectangles = make_geometry()

    building = make_building()

    baseline = verify_directional_geometry(
        context,
        rectangles,
        building,
    )

    check(
        "Valid manual geometry baseline",
        baseline["success"],
    )


    # Move kitchen to the wrong horizontal side.

    invalid = deepcopy(rectangles)

    invalid["kitchen_1"]["x"] = 240

    report = verify_directional_geometry(
        context,
        invalid,
        building,
    )

    check(
        "Horizontal corruption detected",
        not report["success"]
        and any(
            item["category"] == "horizontal"
            for item in report["hard_violations"]
        ),
    )


    # Move kitchen toward the front.

    invalid = deepcopy(rectangles)

    invalid["kitchen_1"]["y"] = 300

    report = verify_directional_geometry(
        context,
        invalid,
        building,
    )

    check(
        "Vertical corruption detected",
        not report["success"]
        and any(
            item["category"] == "vertical"
            for item in report["hard_violations"]
        ),
    )


    # Move master bedroom to the wrong region.

    invalid = deepcopy(rectangles)

    invalid["master_1"]["x"] = 0

    invalid["master_1"]["y"] = 300

    report = verify_directional_geometry(
        context,
        invalid,
        building,
    )

    check(
        "Regional corruption detected",
        not report["success"]
        and any(
            item["category"] == "regional"
            for item in report["hard_violations"]
        ),
    )


    # Move living room away from building center.

    invalid = deepcopy(rectangles)

    invalid["living_1"]["x"] = 0

    invalid["living_1"]["y"] = 0

    report = verify_directional_geometry(
        context,
        invalid,
        building,
    )

    check(
        "Central corruption detected",
        not report["success"]
        and any(
            item["category"] == "central"
            for item in report["hard_violations"]
        ),
    )


    # Corrupt multiple directional requirements.

    invalid = deepcopy(rectangles)

    invalid["kitchen_1"]["x"] = 240

    invalid["kitchen_1"]["y"] = 300

    invalid["master_1"]["x"] = 0

    invalid["master_1"]["y"] = 300

    report = verify_directional_geometry(
        context,
        invalid,
        building,
    )

    check(
        "Multiple directional violations detected",
        not report["success"]
        and report["hard_violation_count"] == 3,
    )

    check(
        "Violation distances are positive",
        all(
            item["violation_distance"] > 0
            for item in report["hard_violations"]
        ),
    )


    # Missing room geometry.

    invalid = deepcopy(rectangles)

    invalid.pop("living_1")

    expect_value_error(
        verify_directional_geometry,
        context,
        invalid,
        building,
    )

    check(
        "Incomplete geometry rejected",
        True,
    )


    # Invalid room dimension.

    invalid = deepcopy(rectangles)

    invalid["kitchen_1"]["width"] = -1

    expect_value_error(
        verify_directional_geometry,
        context,
        invalid,
        building,
    )

    check(
        "Invalid rectangle rejected",
        True,
    )


    # ======================================
    # 5. Mixed hard and soft relationships
    # ======================================

    relationships = get_valid_relationships()

    relationships += [

        make_regional_relationship(
            "master_1",
            "rear_right",
            priority="soft",
            weight=8,
        ),

        make_regional_relationship(
            "kitchen_1",
            "front_right",
            priority="soft",
            weight=2,
        ),
    ]

    context = make_context(relationships)

    report = verify_directional_geometry(
        context,
        make_geometry(),
        make_building(),
    )

    check(
        "Mixed priority verification",
        report["success"]
        and report["hard_violation_count"] == 0
        and report["soft_violation_count"] == 1,
    )

    check(
        "Weighted preference verification",
        report["weighted_soft_summary"][
            "weighted_satisfaction_percentage"
        ] == 80,
    )

    check(
        "Unweighted preference verification",
        report["soft_summary"][
            "satisfaction_percentage"
        ] == 50,
    )


    # ======================================
    # 6. Deferred relationships
    # ======================================

    relationships = get_valid_relationships()

    relationships += [

        {
            "type": "connected",
            "source": "kitchen_1",
            "target": "dining_1",
            "priority": "hard",
        },

        {
            "type": "near",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "soft",
            "weight": 7,
        },
    ]

    context = make_context(relationships)

    add_directional_constraints(context)

    solver, report = solve_and_verify(context)

    check(
        "Deferred relationships preserved",
        report["deferred_relationship_count"] == 2,
    )

    check(
        "Incomplete verification reported",
        not report[
            "all_input_relationships_evaluated"
        ],
    )

    directional = report["directional_report"]

    check(
        "Deferred hard requirement preserved",
        len(
            directional[
                "deferred_relationships"
            ]["hard"]
        ) == 1,
    )

    check(
        "Deferred soft weight preserved",
        directional[
            "deferred_relationships"
        ]["soft"][0]["weight"] == 7,
    )


    # ======================================
    # 7. Diverse configuration verification
    # ======================================

    print(
        "\n--- Diverse configuration verification ---"
    )

    diverse_results = []

    total_rooms = 0

    total_hard = 0

    total_soft = 0

    total_deferred = 0

    total_violations = 0

    for name, raw_spec, validator in VALID_CASES:

        context = build_test_context(raw_spec)

        solver, report = solve_and_verify(context)

        directional = report[
            "directional_report"
        ]

        rooms = report["total_rooms"]

        hard = directional[
            "hard_summary"
        ]["total"]

        soft = directional[
            "soft_summary"
        ]["total"]

        deferred = report[
            "deferred_relationship_count"
        ]

        violations = report[
            "hard_violation_count"
        ]

        assert (
            directional["hard_summary"]["satisfied"]
            == hard
        )

        assert (
            directional["total_input_relationships"]
            == hard + soft + deferred
        )

        assert json.loads(
            json.dumps(report)
        ) == report

        total_rooms += rooms

        total_hard += hard

        total_soft += soft

        total_deferred += deferred

        total_violations += violations

        diverse_results.append({

            "configuration": name,

            "rooms": rooms,

            "solver_status": report[
                "solver_status"
            ],

            "hard_directional": hard,

            "soft_directional": soft,

            "deferred": deferred,

            "hard_violations": violations,

            "success": report["success"],
        })

        check(
            f"{name} | "
            f"Rooms: {rooms} | "
            f"Hard: {hard} | "
            f"Soft: {soft} | "
            f"Deferred: {deferred}",
            report["success"],
        )


    # ======================================
    # 8. Diverse coverage validation
    # ======================================

    check(
        "All diverse configurations verified",
        len(diverse_results)
        == len(VALID_CASES),
    )

    check(
        "Zero diverse hard violations",
        total_violations == 0,
    )

    check(
        "Actual directional coverage",
        total_hard > 0,
    )

    check(
        "Deferred relationship coverage",
        total_deferred > 0,
    )

    check(
        "All solver statuses valid",
        all(
            item["solver_status"]
            in ("OPTIMAL", "FEASIBLE")
            for item in diverse_results
        ),
    )


    # ======================================
    # 9. Augmented diverse configurations
    # ======================================

    print(
        "\n--- Augmented central verification ---"
    )

    augmented_count = 0

    augmented_rooms = 0

    for name, raw_spec, validator in VALID_CASES:

        specification = deepcopy(raw_spec)

        living_id = next(

            room["id"]

            for room in specification["rooms"]

            if room["type"] == "LivingRoom"
        )

        relationships = specification.setdefault(
            "relationships",
            [],
        )

        # Remove any existing central requirement
        # for this living room to avoid duplication.

        relationships[:] = [

            relationship

            for relationship in relationships

            if not (

                relationship["type"] == "central"

                and relationship.get("source")
                == living_id
            )
        ]

        relationships.append({

            "type": "central",

            "source": living_id,

            "priority": "hard",
        })

        context = build_test_context(
            specification
        )

        solver, report = solve_and_verify(context)

        central_evaluations = [

            item

            for item in report[
                "directional_report"
            ]["evaluations"]["hard"]

            if item["type"] == "central"

            and item["source"] == living_id
        ]

        assert len(central_evaluations) == 1

        augmented_count += 1

        augmented_rooms += report["total_rooms"]

        check(
            f"{name} | Hard central verification",
            central_evaluations[0]["satisfied"]
            and central_evaluations[0][
                "evaluation"
            ]["reference_frame"] == "building",
        )


    # ======================================
    # 10. Final verification checks
    # ======================================

    check(
        "Complete augmented coverage",
        augmented_count == len(VALID_CASES),
    )

    check(
        "Diverse result serialization",
        json.loads(
            json.dumps(diverse_results)
        ) == diverse_results,
    )


    # ======================================
    # 11. Summary
    # ======================================

    print(
        "\n===== DIVERSE VERIFICATION SUMMARY ====="
    )

    summary = {

        "configurations": len(diverse_results),

        "room_instances": total_rooms,

        "hard_directional_relationships": (
            total_hard
        ),

        "soft_directional_relationships": (
            total_soft
        ),

        "deferred_relationships": (
            total_deferred
        ),

        "hard_violations": total_violations,

        "augmented_configurations": (
            augmented_count
        ),

        "augmented_room_instances": (
            augmented_rooms
        ),

        "verified_augmented_central": (
            augmented_count
        ),
    }

    print(json.dumps(summary, indent=4))

    print(
        "\n===== CONFIGURATION RESULTS ====="
    )

    for item in diverse_results:

        print(

            f"{item['configuration']} | "

            f"{item['solver_status']} | "

            f"Hard violations: "
            f"{item['hard_violations']}"
        )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "Verification layers: 2"
    )

    print(
        "Total diverse solution configurations:",
        len(diverse_results) + augmented_count,
    )

    print(
        "\nAll diverse directional "
        "verification tests passed!"
    )


if __name__ == "__main__":

    main()

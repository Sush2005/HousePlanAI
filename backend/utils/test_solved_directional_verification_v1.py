
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    create_cp_sat_solver,
    execute_fundamental_solver,
    validate_directional_solution_availability,
    extract_directional_room_rectangles,
    extract_directional_building_rectangle,
    extract_solved_directional_geometry,
    verify_solved_directional_geometry,
    combine_fundamental_directional_reports,
    verify_fundamental_and_directional_geometry,
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    add_all_regional_relationship_constraints,
    add_all_central_relationship_constraints,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    make_context,
    make_relationship,
    expect_value_error,
    solve_verified,
)

from utils.test_regional_constraints_v1 import (
    make_regional_relationship,
)

from utils.test_central_constraints_v1 import (
    make_central_relationship,
    make_outdoor_context,
)

from utils.test_directional_verification_report_v1 import (
    get_valid_relationships,
)


# ==========================================
# Test helpers
# ==========================================

def add_all_directional_constraints(context):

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


def main():

    print(
        "\n===== SOLVED DIRECTIONAL "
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
    # Solution availability
    # ======================================

    context = make_context([])

    solver = solve_verified(context)

    status = (
        validate_directional_solution_availability(
            context,
            solver,
        )
    )

    check(
        "Valid solution availability",
        status in ("OPTIMAL", "FEASIBLE"),
    )


    # Test 2: Missing solver

    expect_value_error(
        validate_directional_solution_availability,
        context,
        None,
    )

    check("Missing solver rejection", True)


    # Test 3: Unexecuted solver

    unexecuted = create_cp_sat_solver(
        TEST_CONFIG
    )

    expect_value_error(
        validate_directional_solution_availability,
        context,
        unexecuted,
    )

    check("Unexecuted solver rejection", True)


    # ======================================
    # Geometry extraction
    # ======================================

    rectangles = (
        extract_directional_room_rectangles(
            context,
            solver,
        )
    )

    check(
        "Complete room extraction",
        set(rectangles)
        == set(context["room_ids"]),
    )

    check(
        "Fundamental rectangle keys",
        all(
            set(room) == {
                "x", "y", "width", "length"
            }
            for room in rectangles.values()
        ),
    )

    check(
        "Integer geometry extraction",
        all(
            type(value) is int
            for room in rectangles.values()
            for value in room.values()
        ),
    )

    check(
        "Positive room dimensions",
        all(
            room["width"] > 0
            and room["length"] > 0
            for room in rectangles.values()
        ),
    )

    building = (
        extract_directional_building_rectangle(
            context,
            solver,
        )
    )

    check(
        "Building rectangle extraction",
        building["width"] > 0
        and building["length"] > 0,
    )

    geometry = (
        extract_solved_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Complete geometry extraction",
        geometry["total_rooms"]
        == len(context["room_ids"])
        and geometry["rectangles"] == rectangles
        and geometry["building"] == building,
    )

    check(
        "Geometry unit preservation",
        geometry["unit"] == "inch",
    )

    check(
        "Geometry JSON serialization",
        json.loads(json.dumps(geometry))
        == geometry,
    )


    # ======================================
    # Empty directional relationships
    # ======================================

    report = verify_solved_directional_geometry(
        context,
        solver,
    )

    check(
        "Empty directional verification",
        report["success"]
        and report[
            "total_evaluated_relationships"
        ] == 0,
    )

    check(
        "Actual solution source",
        report["geometry_source"]
        == "cp_sat_solution"
        and report["solution_available"],
    )


    # ======================================
    # All directional categories
    # ======================================

    relationships = get_valid_relationships()

    context = make_context(relationships)

    add_all_directional_constraints(context)

    solver = solve_verified(context)

    report = verify_solved_directional_geometry(
        context,
        solver,
    )

    check(
        "All hard directional relationships",
        report["success"]
        and report["hard_summary"]["total"] == 4
        and report["hard_summary"]["satisfied"] == 4,
    )

    check(
        "All four categories verified",
        all(
            report["category_reports"][category][
                "hard"
            ]["satisfied"] == 1

            for category in (
                "horizontal",
                "vertical",
                "regional",
                "central",
            )
        ),
    )

    check(
        "Zero hard directional violations",
        report["hard_violation_count"] == 0,
    )


    # ======================================
    # Combined verification
    # ======================================

    combined = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Combined verification success",
        combined["success"]
        and combined["fundamental_verified"]
        and combined["directional_verified"],
    )

    check(
        "Both verification layers passed",
        combined[
            "passed_verification_layers"
        ] == 2
        and not combined[
            "failed_verification_layers"
        ],
    )

    check(
        "Combined hard violation accounting",
        combined["hard_violation_count"] == 0,
    )

    check(
        "Combined report serialization",
        json.loads(json.dumps(combined))
        == combined,
    )


    # ======================================
    # Independent violation detection
    # ======================================

    horizontal = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
    )

    context = make_context([horizontal])

    # Intentionally do not add the requested
    # horizontal constraint.
    #
    # Force the kitchen to the opposite side.

    kitchen = context[
        "room_variables"
    ]["kitchen_1"]

    living = context[
        "room_variables"
    ]["living_1"]

    context["model"].add(

        kitchen["x"] >= living["x_end"]
    )

    solver = solve_verified(context)

    report = verify_solved_directional_geometry(
        context,
        solver,
    )

    check(
        "Unenforced hard violation detected",
        not report["success"]
        and report["hard_violation_count"] == 1,
    )

    combined_failure = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Directional failure rejects combined report",
        not combined_failure["success"]
        and combined_failure[
            "fundamental_verified"
        ]
        and not combined_failure[
            "directional_verified"
        ],
    )

    check(
        "Failed verification layer identification",
        combined_failure[
            "failed_verification_layers"
        ] == ["directional"],
    )

    check(
        "Directional violation attribution",
        combined_failure["hard_violations"][0][
            "verification_layer"
        ] == "directional",
    )


    # ======================================
    # Soft relationship flexibility
    # ======================================

    soft = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
        priority="soft",
        weight=8,
    )

    context = make_context([soft])

    add_all_directional_constraints(context)

    kitchen = context[
        "room_variables"
    ]["kitchen_1"]

    living = context[
        "room_variables"
    ]["living_1"]

    context["model"].add(

        kitchen["x"] >= living["x_end"]
    )

    solver = solve_verified(context)

    soft_report = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Soft violation preserves combined success",
        soft_report["success"]
        and soft_report[
            "soft_directional_violation_count"
        ] == 1,
    )

    check(
        "Actual soft satisfaction measurement",
        soft_report[
            "weighted_soft_directional_satisfaction"
        ] == 0,
    )


    # ======================================
    # Deferred relationship preservation
    # ======================================

    connected = {

        "type": "connected",

        "source": "kitchen_1",

        "target": "dining_1",

        "priority": "hard",
    }

    context = make_context([connected])

    add_all_directional_constraints(context)

    solver = solve_verified(context)

    deferred_report = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Deferred relationship preservation",
        deferred_report[
            "deferred_relationship_count"
        ] == 1,
    )

    check(
        "Incomplete verification explicitly reported",
        deferred_report["success"]
        and not deferred_report[
            "all_input_relationships_evaluated"
        ],
    )


    # ======================================
    # Outdoor central verification
    # ======================================

    garden = make_central_relationship(
        "garden_1"
    )

    context = make_outdoor_context(garden)

    add_all_directional_constraints(context)

    solver = solve_verified(context)

    report = verify_solved_directional_geometry(
        context,
        solver,
    )

    check(
        "Outdoor central solution verification",
        report["success"]
        and report["evaluations"]["hard"][0][
            "evaluation"
        ]["reference_frame"] == "plot",
    )


    # ======================================
    # Infeasible solution rejection
    # ======================================

    context = make_context([horizontal])

    add_all_directional_constraints(context)

    kitchen = context[
        "room_variables"
    ]["kitchen_1"]

    living = context[
        "room_variables"
    ]["living_1"]

    # Contradict the mandatory left-of relation.

    context["model"].add(

        kitchen["x"] >= living["x_end"]
    )

    execution = execute_fundamental_solver(
        context
    )

    check(
        "Contradictory geometry infeasible",
        execution["result"][
            "solver_status"
        ] == "INFEASIBLE",
    )

    expect_value_error(
        extract_solved_directional_geometry,
        context,
        execution["solver"],
    )

    check(
        "Infeasible geometry extraction rejected",
        True,
    )

    expect_value_error(
        verify_solved_directional_geometry,
        context,
        execution["solver"],
    )

    check(
        "Infeasible verification rejected",
        True,
    )


    # ======================================
    # Fundamental failure combination
    # ======================================

    fundamental_failure = deepcopy(
        combined["fundamental_report"]
    )

    fundamental_failure["success"] = False

    fundamental_failure["violations"] = [

        {
            "type": "synthetic_test_violation"
        }
    ]

    directional_success = deepcopy(
        combined["directional_report"]
    )

    result = (
        combine_fundamental_directional_reports(
            fundamental_failure,
            directional_success,
        )
    )

    check(
        "Fundamental failure rejects combined report",
        not result["success"]
        and result["directional_verified"]
        and not result["fundamental_verified"],
    )

    check(
        "Fundamental violation attribution",
        result["hard_violations"][0][
            "verification_layer"
        ] == "fundamental",
    )


    # ======================================
    # Input and model preservation
    # ======================================

    context = make_context(
        get_valid_relationships()
    )

    add_all_directional_constraints(context)

    solver = solve_verified(context)

    original = deepcopy(
        context["prepared_inputs"]
    )

    variable_count = len(
        context["model"].proto.variables
    )

    constraint_count = len(
        context["model"].proto.constraints
    )

    final_report = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    check(
        "Prepared input preservation",
        context["prepared_inputs"] == original,
    )

    check(
        "Mathematical model preservation",
        len(context["model"].proto.variables)
        == variable_count
        and len(context["model"].proto.constraints)
        == constraint_count,
    )

    check(
        "Repeated verification consistency",
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        ) == final_report,
    )


    # ======================================
    # Final summary
    # ======================================

    summary = {

        "success": final_report["success"],

        "solver_status": final_report[
            "solver_status"
        ],

        "total_rooms": final_report[
            "total_rooms"
        ],

        "fundamental_verified": final_report[
            "fundamental_verified"
        ],

        "directional_verified": final_report[
            "directional_verified"
        ],

        "passed_verification_layers": (
            final_report[
                "passed_verification_layers"
            ]
        ),

        "hard_violation_count": final_report[
            "hard_violation_count"
        ],

        "hard_directional_satisfaction": (
            final_report[
                "hard_directional_satisfaction"
            ]
        ),

        "deferred_relationship_count": (
            final_report[
                "deferred_relationship_count"
            ]
        ),
    }

    print(
        "\n===== COMBINED VERIFICATION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("Verification layers:", 2)

    print("Geometry source: Actual CP-SAT solutions")

    print(
        "\nAll solved directional verification "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

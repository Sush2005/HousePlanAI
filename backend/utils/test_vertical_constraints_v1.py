
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    validate_vertical_constraint_prerequisites,
    add_vertical_relationship_constraint,
    add_all_vertical_relationship_constraints,
    get_vertical_constraint_summary,
    add_all_horizontal_relationship_constraints,
    get_horizontal_constraint_summary,
    execute_fundamental_solver,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    get_case,
    make_relationship,
    make_context,
    expect_value_error,
    solve_verified,
    get_room_geometry,
    assert_horizontal_relationship,
)


# ==========================================
# 1. Vertical verification helper
# ==========================================

def assert_vertical_relationship(
    context,
    solver,
    relationship,
):

    source = get_room_geometry(
        context,
        solver,
        relationship["source"],
    )

    target = get_room_geometry(
        context,
        solver,
        relationship["target"],
    )

    if relationship["type"] == "behind":

        assert source["y_end"] <= target["y"]

    elif relationship["type"] == "in_front_of":

        assert source["y"] >= target["y_end"]

    else:

        raise AssertionError(
            "Unexpected vertical relationship."
        )


# ==========================================
# 2. Main tests
# ==========================================

def main():

    print(
        "\n===== VERTICAL CONSTRAINT TESTS ====="
    )

    behind = make_relationship(
        "behind",
        "kitchen_1",
        "living_1",
    )

    in_front = make_relationship(
        "in_front_of",
        "master_1",
        "living_1",
    )


    # Test 1: Valid prerequisites

    context = make_context([behind])

    assert validate_vertical_constraint_prerequisites(
        context
    )

    print("Test 1: Valid prerequisites - PASS")


    # Test 2: Missing initialization

    context = make_context(
        [behind],
        initialize=False,
    )

    expect_value_error(
        validate_vertical_constraint_prerequisites,
        context,
    )

    print("Test 2: Missing initialization - PASS")


    # Test 3: Empty vertical relationships

    context = make_context([])

    before = len(
        context["model"].proto.constraints
    )

    add_all_vertical_relationship_constraints(
        context
    )

    summary = get_vertical_constraint_summary(
        context
    )

    assert summary["initialized"]

    assert summary["total_constraints"] == 0

    assert summary[
        "all_hard_relationships_covered"
    ]

    assert len(
        context["model"].proto.constraints
    ) == before

    print("Test 3: Empty relationships - PASS")


    # Test 4: Behind constraint creation

    context = make_context([behind])

    before = len(
        context["model"].proto.constraints
    )

    add_all_vertical_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.constraints
    ) == before + 1

    print("Test 4: Behind constraint creation - PASS")


    # Test 5: Actual behind placement

    solver = solve_verified(context)

    assert_vertical_relationship(
        context,
        solver,
        behind,
    )

    print("Test 5: Behind placement - PASS")


    # Test 6: In-front-of constraint creation

    context = make_context([in_front])

    add_all_vertical_relationship_constraints(
        context
    )

    summary = get_vertical_constraint_summary(
        context
    )

    assert summary["in_front_of_constraints"] == 1

    assert summary["behind_constraints"] == 0

    print(
        "Test 6: In-front-of constraint creation "
        "- PASS"
    )


    # Test 7: Actual in-front-of placement

    solver = solve_verified(context)

    assert_vertical_relationship(
        context,
        solver,
        in_front,
    )

    print("Test 7: In-front-of placement - PASS")


    # Test 8: Multiple vertical relationships

    relationships = [behind, in_front]

    context = make_context(relationships)

    add_all_vertical_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in relationships:

        assert_vertical_relationship(
            context,
            solver,
            relationship,
        )

    summary = get_vertical_constraint_summary(
        context
    )

    assert summary["total_constraints"] == 2

    assert summary[
        "all_hard_relationships_covered"
    ]

    print("Test 8: Multiple relationships - PASS")


    # Test 9: Transitive vertical ordering

    kitchen = get_room_geometry(
        context,
        solver,
        "kitchen_1",
    )

    living = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    master = get_room_geometry(
        context,
        solver,
        "master_1",
    )

    assert (
        kitchen["y_end"]
        <= living["y"]
        <= living["y_end"]
        <= master["y"]
    )

    print("Test 9: Transitive ordering - PASS")


    # Test 10: Shared boundary contact

    context = make_context([behind])

    add_all_vertical_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["y_end"]

        == variables["living_1"]["y"]
    )

    solver = solve_verified(context)

    assert_vertical_relationship(
        context,
        solver,
        behind,
    )

    print("Test 10: Shared boundary allowed - PASS")


    # Test 11: Reversed placement rejected

    context = make_context([behind])

    add_all_vertical_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["y"]

        >= variables["living_1"]["y_end"]
    )

    execution = execute_fundamental_solver(
        context
    )

    assert execution["result"][
        "solver_status"
    ] == "INFEASIBLE"

    assert not execution["result"][
        "verification_performed"
    ]

    print("Test 11: Reversed placement rejected - PASS")


    # Test 12: Partial vertical overlap rejected

    context = make_context([behind])

    add_all_vertical_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["y_end"]

        == variables["living_1"]["y"] + 1
    )

    execution = execute_fundamental_solver(
        context
    )

    assert execution["result"][
        "solver_status"
    ] == "INFEASIBLE"

    print("Test 12: Vertical overlap rejected - PASS")


    # Test 13: Soft vertical relationship deferred

    soft = make_relationship(
        "behind",
        "kitchen_1",
        "living_1",
        priority="soft",
        weight=8,
    )

    context = make_context([soft])

    before = len(
        context["model"].proto.constraints
    )

    add_all_vertical_relationship_constraints(
        context
    )

    summary = get_vertical_constraint_summary(
        context
    )

    assert summary["total_constraints"] == 0

    assert summary["soft_relationships_deferred"] == 1

    assert len(
        context["model"].proto.constraints
    ) == before

    print("Test 13: Soft relationship deferred - PASS")


    # Test 14: Soft relationship flexibility

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["y"]

        >= variables["living_1"]["y_end"]
    )

    solver = solve_verified(context)

    kitchen = get_room_geometry(
        context,
        solver,
        "kitchen_1",
    )

    living = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    assert kitchen["y"] >= living["y_end"]

    print("Test 14: Soft relationship flexibility - PASS")


    # Test 15: Duplicate initialization

    context = make_context([behind])

    add_all_vertical_relationship_constraints(
        context
    )

    expect_value_error(
        add_all_vertical_relationship_constraints,
        context,
    )

    print("Test 15: Duplicate initialization - PASS")


    # Test 16: Duplicate individual constraint

    context = make_context([behind])

    relationship = context[
        "directional_information"
    ]["hard"]["vertical"][0]

    add_vertical_relationship_constraint(
        context,
        relationship,
    )

    expect_value_error(
        add_vertical_relationship_constraint,
        context,
        relationship,
    )

    print("Test 16: Duplicate constraint rejection - PASS")


    # Test 17: Unregistered relationship

    context = make_context([behind])

    unregistered = {
        **in_front,
        "weight": None,
    }

    expect_value_error(
        add_vertical_relationship_constraint,
        context,
        unregistered,
    )

    print("Test 17: Unregistered relationship - PASS")


    # Test 18: Horizontal relationship rejection

    horizontal = {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "hard",
        "weight": None,
    }

    expect_value_error(
        add_vertical_relationship_constraint,
        context,
        horizontal,
    )

    print(
        "Test 18: Horizontal relationship rejection "
        "- PASS"
    )


    # Test 19: Original input preservation

    context = make_context(
        [behind, in_front]
    )

    original = deepcopy(
        context["prepared_inputs"]["relationships"]
    )

    add_all_vertical_relationship_constraints(
        context
    )

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    print("Test 19: Input preservation - PASS")


    # Test 20: No new geometry variables

    context = make_context(
        [behind, in_front]
    )

    before = len(
        context["model"].proto.variables
    )

    add_all_vertical_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.variables
    ) == before

    print(
        "Test 20: Geometry variable preservation "
        "- PASS"
    )


    # Test 21: Registry coverage

    summary = get_vertical_constraint_summary(
        context
    )

    assert summary["total_hard_vertical"] == 2

    assert summary["total_constraints"] == 2

    assert summary["behind_constraints"] == 1

    assert summary["in_front_of_constraints"] == 1

    assert summary[
        "all_hard_relationships_covered"
    ]

    print("Test 21: Registry coverage - PASS")


    # Test 22: JSON serialization

    json.dumps(summary)

    print("Test 22: JSON serialization - PASS")


    # Test 23: Horizontal and vertical integration

    left = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
    )

    right = make_relationship(
        "right_of",
        "master_1",
        "living_1",
    )

    context = make_context(
        [left, right, behind, in_front]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    add_all_vertical_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in (left, right):

        assert_horizontal_relationship(
            context,
            solver,
            relationship,
        )

    for relationship in (behind, in_front):

        assert_vertical_relationship(
            context,
            solver,
            relationship,
        )

    assert get_horizontal_constraint_summary(
        context
    )["total_constraints"] == 2

    assert get_vertical_constraint_summary(
        context
    )["total_constraints"] == 2

    print(
        "Test 23: Horizontal and vertical integration "
        "- PASS"
    )


    # Test 24: Stale relationship information

    context = make_context([behind])

    context[
        "directional_information"
    ]["hard"]["vertical"].clear()

    expect_value_error(
        validate_vertical_constraint_prerequisites,
        context,
    )

    print("Test 24: Stale information rejection - PASS")


    # Test 25: Indoor and outdoor relationship

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 40

    raw_spec["plot"]["length"] = 60

    raw_spec["rooms"].append({

        "id": "parking_1",

        "type": "Parking",

        "dimensions": {
            "width": 9,
            "length": 16,
            "unit": "ft",
            "mode": "exact",
            "priority": "hard",
        },
    })

    parking_front = make_relationship(
        "in_front_of",
        "parking_1",
        "living_1",
    )

    raw_spec["relationships"] = [
        parking_front
    ]

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_vertical_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_vertical_relationship(
        context,
        solver,
        parking_front,
    )

    print(
        "Test 25: Indoor and outdoor relationship "
        "- PASS"
    )


    # Test 26: Diverse configurations

    print("\n--- Diverse vertical constraints ---")

    total_rooms = 0

    total_vertical = 0

    verified_vertical = 0

    for name, raw_spec, validator in VALID_CASES:

        context = build_fundamental_geometry_model(
            deepcopy(raw_spec),
            config=TEST_CONFIG,
        )

        initialize_directional_information(
            context
        )

        add_all_vertical_relationship_constraints(
            context
        )

        solver = solve_verified(context)

        relationships = context[
            "directional_information"
        ]["hard"]["vertical"]

        for relationship in relationships:

            assert_vertical_relationship(
                context,
                solver,
                relationship,
            )

            verified_vertical += 1

        case_summary = (
            get_vertical_constraint_summary(
                context
            )
        )

        assert case_summary[
            "all_hard_relationships_covered"
        ]

        total_rooms += len(context["room_ids"])

        total_vertical += len(relationships)

        print(
            f"  {name} | "
            f"Vertical: {len(relationships)} "
            f"- PASS"
        )

    assert total_vertical == verified_vertical

    print("Test 26: Diverse configurations - PASS")


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== VERTICAL CONSTRAINT SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== DIVERSE SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms:", total_rooms)

    print(
        "Hard vertical relationships:",
        total_vertical,
    )

    print(
        "Verified vertical relationships:",
        verified_vertical,
    )

    print(
        "Vertical violations:",
        total_vertical - verified_vertical,
    )

    print(
        "\nAll vertical constraint tests passed!"
    )


if __name__ == "__main__":

    main()

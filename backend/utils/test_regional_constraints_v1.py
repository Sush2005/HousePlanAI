
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    validate_regional_constraint_prerequisites,
    add_regional_relationship_constraint,
    add_all_regional_relationship_constraints,
    get_regional_constraint_summary,
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    execute_fundamental_solver,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    make_context,
    make_relationship,
    expect_value_error,
    solve_verified,
    get_room_geometry,
    assert_horizontal_relationship,
)

from utils.test_vertical_constraints_v1 import (
    assert_vertical_relationship,
)


# ==========================================
# Test helpers
# ==========================================

def make_regional_relationship(
    source,
    location,
    priority="hard",
    weight=None,
):

    relationship = {
        "type": "located_in",
        "source": source,
        "location": location,
        "priority": priority,
    }

    if weight is not None:

        relationship["weight"] = weight

    return relationship


def assert_regional_relationship(
    context,
    solver,
    relationship,
):

    room = get_room_geometry(
        context,
        solver,
        relationship["source"],
    )

    # Independently calculate the room center.

    cx = room["x"] + room["width"] / 2

    cy = room["y"] + room["length"] / 2

    width = context["plot"]["width"]

    length = context["plot"]["length"]

    location = relationship["location"]

    tolerance = 1e-9

    left = cx <= width / 3 + tolerance

    right = cx >= 2 * width / 3 - tolerance

    rear = cy <= length / 3 + tolerance

    front = cy >= 2 * length / 3 - tolerance

    middle_x = (
        width / 3 - tolerance
        <= cx
        <= 2 * width / 3 + tolerance
    )

    middle_y = (
        length / 3 - tolerance
        <= cy
        <= 2 * length / 3 + tolerance
    )

    results = {
        "left": left,
        "right": right,
        "rear": rear,
        "front": front,
        "rear_left": left and rear,
        "rear_right": right and rear,
        "front_left": left and front,
        "front_right": right and front,
        "center": middle_x and middle_y,
    }

    assert results[location], {
        "room_id": relationship["source"],
        "location": location,
        "center_x": cx,
        "center_y": cy,
        "plot_width": width,
        "plot_length": length,
    }


# ==========================================
# Main tests
# ==========================================

def main():

    print(
        "\n===== REGIONAL CONSTRAINT TESTS ====="
    )

    rear_right = make_regional_relationship(
        "kitchen_1",
        "rear_right",
    )

    # Test 1: Valid prerequisites

    context = make_context([rear_right])

    assert validate_regional_constraint_prerequisites(
        context
    )

    print("Test 1: Valid prerequisites - PASS")


    # Test 2: Missing initialization

    context = make_context(
        [rear_right],
        initialize=False,
    )

    expect_value_error(
        validate_regional_constraint_prerequisites,
        context,
    )

    print("Test 2: Missing initialization - PASS")


    # Test 3: Empty relationships

    context = make_context([])

    before = len(
        context["model"].proto.constraints
    )

    add_all_regional_relationship_constraints(
        context
    )

    summary = get_regional_constraint_summary(
        context
    )

    assert summary["initialized"]

    assert summary[
        "total_mathematical_constraints"
    ] == 0

    assert summary[
        "all_hard_relationships_covered"
    ]

    assert len(
        context["model"].proto.constraints
    ) == before

    print("Test 3: Empty relationships - PASS")


    # Tests 4-12: All nine regional locations

    locations = {
        "left": 1,
        "right": 1,
        "rear": 1,
        "front": 1,
        "rear_left": 2,
        "rear_right": 2,
        "front_left": 2,
        "front_right": 2,
        "center": 4,
    }

    for index, (location, count) in enumerate(
        locations.items(),
        start=4,
    ):

        relationship = make_regional_relationship(
            "kitchen_1",
            location,
        )

        context = make_context([relationship])

        before = len(
            context["model"].proto.constraints
        )

        add_all_regional_relationship_constraints(
            context
        )

        summary = get_regional_constraint_summary(
            context
        )

        assert summary[
            "total_mathematical_constraints"
        ] == count

        assert len(
            context["model"].proto.constraints
        ) == before + count

        solver = solve_verified(context)

        assert_regional_relationship(
            context,
            solver,
            relationship,
        )

        print(
            f"Test {index}: "
            f"{location} placement - PASS"
        )


    # Test 13: Multiple regional relationships

    relationships = [

        make_regional_relationship(
            "kitchen_1",
            "rear_right",
        ),

        make_regional_relationship(
            "master_1",
            "left",
        ),

        make_regional_relationship(
            "living_1",
            "center",
        ),
    ]

    context = make_context(relationships)

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in relationships:

        assert_regional_relationship(
            context,
            solver,
            relationship,
        )

    summary = get_regional_constraint_summary(
        context
    )

    assert summary[
        "total_relationships_registered"
    ] == 3

    assert summary[
        "total_mathematical_constraints"
    ] == 7

    print("Test 13: Multiple relationships - PASS")


    # Test 14: Exact regional boundary

    left = make_regional_relationship(
        "kitchen_1",
        "left",
    )

    context = make_context([left])

    add_all_regional_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(
        3 * variables["kitchen_1"]["center_x2"]
        == 2 * context["plot"]["width"]
    )

    solver = solve_verified(context)

    assert_regional_relationship(
        context,
        solver,
        left,
    )

    print("Test 14: Exact regional boundary - PASS")


    # Test 15: Wrong regional placement rejected

    context = make_context([left])

    add_all_regional_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(
        3 * variables["kitchen_1"]["center_x2"]
        > 2 * context["plot"]["width"]
    )

    execution = execute_fundamental_solver(
        context
    )

    assert execution["result"][
        "solver_status"
    ] == "INFEASIBLE"

    print("Test 15: Wrong placement rejected - PASS")


    # Test 16: Center-based placement flexibility

    context = make_context([left])

    add_all_regional_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    # Kitchen width = 14 ft.
    # Left region width = 10 ft.
    # The room can extend beyond the region.

    context["model"].add(
        variables["kitchen_1"]["width"] == 168
    )

    context["model"].add(
        variables["kitchen_1"]["x"] == 0
    )

    solver = solve_verified(context)

    assert_regional_relationship(
        context,
        solver,
        left,
    )

    kitchen = get_room_geometry(
        context,
        solver,
        "kitchen_1",
    )

    assert kitchen["x_end"] > (
        context["plot"]["width"] / 3
    )

    print("Test 16: Center-based flexibility - PASS")


    # Test 17: Soft regional relationship deferred

    soft = make_regional_relationship(
        "kitchen_1",
        "left",
        priority="soft",
        weight=8,
    )

    context = make_context([soft])

    before = len(
        context["model"].proto.constraints
    )

    add_all_regional_relationship_constraints(
        context
    )

    summary = get_regional_constraint_summary(
        context
    )

    assert summary[
        "soft_relationships_deferred"
    ] == 1

    assert summary[
        "total_mathematical_constraints"
    ] == 0

    assert len(
        context["model"].proto.constraints
    ) == before

    print("Test 17: Soft relationship deferred - PASS")


    # Test 18: Soft relationship flexibility

    variables = context["room_variables"]

    context["model"].add(
        3 * variables["kitchen_1"]["center_x2"]
        >= 4 * context["plot"]["width"]
    )

    solver = solve_verified(context)

    right = make_regional_relationship(
        "kitchen_1",
        "right",
    )

    assert_regional_relationship(
        context,
        solver,
        right,
    )

    print("Test 18: Soft relationship flexibility - PASS")


    # Test 19: Duplicate initialization

    context = make_context([rear_right])

    add_all_regional_relationship_constraints(
        context
    )

    expect_value_error(
        add_all_regional_relationship_constraints,
        context,
    )

    print("Test 19: Duplicate initialization - PASS")


    # Test 20: Duplicate individual constraint

    context = make_context([rear_right])

    relationship = context[
        "directional_information"
    ]["hard"]["regional"][0]

    add_regional_relationship_constraint(
        context,
        relationship,
    )

    expect_value_error(
        add_regional_relationship_constraint,
        context,
        relationship,
    )

    print("Test 20: Duplicate constraint - PASS")


    # Test 21: Unregistered relationship

    context = make_context([rear_right])

    unregistered = {
        **left,
        "weight": None,
    }

    expect_value_error(
        add_regional_relationship_constraint,
        context,
        unregistered,
    )

    print("Test 21: Unregistered relationship - PASS")


    # Test 22: Non-regional relationship rejection

    horizontal = {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "hard",
        "weight": None,
    }

    expect_value_error(
        add_regional_relationship_constraint,
        context,
        horizontal,
    )

    print("Test 22: Non-regional rejection - PASS")


    # Test 23: Input preservation

    context = make_context(relationships)

    original = deepcopy(
        context["prepared_inputs"]["relationships"]
    )

    add_all_regional_relationship_constraints(
        context
    )

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    print("Test 23: Input preservation - PASS")


    # Test 24: Geometry variable preservation

    context = make_context(relationships)

    before = len(
        context["model"].proto.variables
    )

    add_all_regional_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.variables
    ) == before

    print("Test 24: Geometry variable preservation - PASS")


    # Test 25: Registry coverage

    summary = get_regional_constraint_summary(
        context
    )

    assert summary[
        "all_hard_relationships_covered"
    ]

    assert summary[
        "total_relationships_registered"
    ] == 3

    assert summary[
        "total_mathematical_constraints"
    ] == 7

    assert summary[
        "location_counts"
    ]["rear_right"] == 1

    print("Test 25: Registry coverage - PASS")


    # Test 26: JSON serialization

    json.dumps(summary)

    print("Test 26: JSON serialization - PASS")


    # Test 27: Horizontal, vertical and regional
    # constraints working together.

    left_of = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
    )

    behind = make_relationship(
        "behind",
        "kitchen_1",
        "living_1",
    )

    rear_left = make_regional_relationship(
        "kitchen_1",
        "rear_left",
    )

    context = make_context([
        left_of,
        behind,
        rear_left,
    ])

    add_all_horizontal_relationship_constraints(
        context
    )

    add_all_vertical_relationship_constraints(
        context
    )

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_horizontal_relationship(
        context,
        solver,
        left_of,
    )

    assert_vertical_relationship(
        context,
        solver,
        behind,
    )

    assert_regional_relationship(
        context,
        solver,
        rear_left,
    )

    print("Test 27: Directional integration - PASS")


    # Test 28: Stale regional information

    context = make_context([rear_right])

    context[
        "directional_information"
    ]["hard"]["regional"].clear()

    expect_value_error(
        validate_regional_constraint_prerequisites,
        context,
    )

    print("Test 28: Stale information rejection - PASS")


    # Test 29: Outdoor regional placement

    context = make_context(
        case_name="Multiple gardens"
    )

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    regional_relationships = context[
        "directional_information"
    ]["hard"]["regional"]

    assert len(regional_relationships) > 0

    for relationship in regional_relationships:

        assert_regional_relationship(
            context,
            solver,
            relationship,
        )

    print("Test 29: Garden regional placement - PASS")


    # Test 30: Diverse configurations

    print("\n--- Diverse regional constraints ---")

    total_rooms = 0

    total_regional = 0

    verified_regional = 0

    for name, raw_spec, validator in VALID_CASES:

        context = build_fundamental_geometry_model(
            deepcopy(raw_spec),
            config=TEST_CONFIG,
        )

        initialize_directional_information(
            context
        )

        add_all_regional_relationship_constraints(
            context
        )

        solver = solve_verified(context)

        regional_relationships = context[
            "directional_information"
        ]["hard"]["regional"]

        for relationship in regional_relationships:

            assert_regional_relationship(
                context,
                solver,
                relationship,
            )

            verified_regional += 1

        case_summary = (
            get_regional_constraint_summary(
                context
            )
        )

        assert case_summary[
            "all_hard_relationships_covered"
        ]

        total_rooms += len(context["room_ids"])

        total_regional += len(
            regional_relationships
        )

        print(
            f"  {name} | "
            f"Regional: {len(regional_relationships)} "
            f"- PASS"
        )

    assert total_regional == verified_regional

    print("Test 30: Diverse configurations - PASS")


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== REGIONAL CONSTRAINT SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== DIVERSE SUMMARY =====")

    print("Configurations:", len(VALID_CASES))

    print("Total rooms:", total_rooms)

    print(
        "Hard regional relationships:",
        total_regional,
    )

    print(
        "Verified regional relationships:",
        verified_regional,
    )

    print(
        "Regional violations:",
        total_regional - verified_regional,
    )

    print(
        "\nAll regional constraint tests passed!"
    )


if __name__ == "__main__":

    main()

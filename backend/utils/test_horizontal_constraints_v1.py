
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    validate_horizontal_constraint_prerequisites,
    add_horizontal_relationship_constraint,
    add_all_horizontal_relationship_constraints,
    get_horizontal_constraint_summary,
    execute_fundamental_solver,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


TEST_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


# ==========================================
# Test helpers
# ==========================================

def get_case(case_name):

    for name, spec, validator in VALID_CASES:

        if name == case_name:

            return deepcopy(spec)

    raise ValueError(
        f"Unknown case: {case_name}"
    )


def make_relationship(
    relationship_type,
    source,
    target,
    priority="hard",
    weight=None,
):

    relationship = {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if weight is not None:

        relationship["weight"] = weight

    return relationship


def make_context(
    relationships=None,
    case_name="Standard 2BHK",
    initialize=True,
):

    raw_spec = get_case(case_name)

    if relationships is not None:

        raw_spec["relationships"] = deepcopy(
            relationships
        )

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    if initialize:

        initialize_directional_information(
            context
        )

    return context


def expect_value_error(function, *args):

    try:

        function(*args)

    except ValueError:

        return

    raise AssertionError(
        "Expected ValueError was not raised."
    )


def solve_verified(context):

    execution = execute_fundamental_solver(
        context
    )

    result = execution["result"]

    assert result["success"], result

    assert result["geometry_verified"]

    assert result["solver_status"] in (
        "OPTIMAL",
        "FEASIBLE",
    )

    return execution["solver"]


def get_room_geometry(
    context,
    solver,
    room_id,
):

    variables = context[
        "room_variables"
    ][room_id]

    return {

        key: solver.value(variables[key])

        for key in (
            "x",
            "y",
            "width",
            "length",
            "x_end",
            "y_end",
        )
    }


def assert_horizontal_relationship(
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

    if relationship["type"] == "left_of":

        assert source["x_end"] <= target["x"]

    elif relationship["type"] == "right_of":

        assert source["x"] >= target["x_end"]

    else:

        raise AssertionError(
            "Unexpected relationship type."
        )


# ==========================================
# Main tests
# ==========================================

def main():

    print(
        "\n===== HORIZONTAL CONSTRAINT TESTS ====="
    )

    left_relationship = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
    )

    right_relationship = make_relationship(
        "right_of",
        "master_1",
        "living_1",
    )


    # Test 1: Valid prerequisites

    context = make_context(
        [left_relationship]
    )

    assert (
        validate_horizontal_constraint_prerequisites(
            context
        )
    )

    print(
        "Test 1: Valid prerequisites - PASS"
    )


    # Test 2: Missing initialization

    incomplete = make_context(
        [left_relationship],
        initialize=False,
    )

    expect_value_error(
        validate_horizontal_constraint_prerequisites,
        incomplete,
    )

    print(
        "Test 2: Missing initialization - PASS"
    )


    # Test 3: Empty horizontal relationships

    context = make_context([])

    before = len(
        context["model"].proto.constraints
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    summary = get_horizontal_constraint_summary(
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

    print(
        "Test 3: Empty relationships - PASS"
    )


    # Test 4: Left-of constraint creation

    context = make_context(
        [left_relationship]
    )

    before = len(
        context["model"].proto.constraints
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.constraints
    ) == before + 1

    print(
        "Test 4: Left-of constraint creation - PASS"
    )


    # Test 5: Actual left-of placement

    solver = solve_verified(context)

    assert_horizontal_relationship(
        context,
        solver,
        left_relationship,
    )

    print(
        "Test 5: Left-of placement - PASS"
    )


    # Test 6: Right-of constraint creation

    context = make_context(
        [right_relationship]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    summary = get_horizontal_constraint_summary(
        context
    )

    assert summary["right_of_constraints"] == 1

    assert summary["left_of_constraints"] == 0

    print(
        "Test 6: Right-of constraint creation - PASS"
    )


    # Test 7: Actual right-of placement

    solver = solve_verified(context)

    assert_horizontal_relationship(
        context,
        solver,
        right_relationship,
    )

    print(
        "Test 7: Right-of placement - PASS"
    )


    # Test 8: Multiple horizontal relationships

    relationships = [
        left_relationship,
        right_relationship,
    ]

    context = make_context(relationships)

    add_all_horizontal_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in relationships:

        assert_horizontal_relationship(
            context,
            solver,
            relationship,
        )

    summary = get_horizontal_constraint_summary(
        context
    )

    assert summary["total_constraints"] == 2

    assert summary[
        "all_hard_relationships_covered"
    ]

    print(
        "Test 8: Multiple relationships - PASS"
    )


    # Test 9: Transitive horizontal ordering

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
        kitchen["x_end"]
        <= living["x"]
        <= living["x_end"]
        <= master["x"]
    )

    print(
        "Test 9: Transitive ordering - PASS"
    )


    # Test 10: Shared boundary is allowed

    context = make_context(
        [left_relationship]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["x_end"]

        == variables["living_1"]["x"]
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

    assert kitchen["x_end"] == living["x"]

    print(
        "Test 10: Shared boundary allowed - PASS"
    )


    # Test 11: Reversed placement is infeasible

    context = make_context(
        [left_relationship]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["x"]

        >= variables["living_1"]["x_end"]
    )

    execution = execute_fundamental_solver(
        context
    )

    result = execution["result"]

    assert result["solver_status"] == "INFEASIBLE"

    assert not result["verification_performed"]

    print(
        "Test 11: Reversed placement rejected - PASS"
    )


    # Test 12: Partial horizontal overlap rejected

    context = make_context(
        [left_relationship]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["x_end"]

        == variables["living_1"]["x"] + 1
    )

    execution = execute_fundamental_solver(
        context
    )

    assert execution["result"][
        "solver_status"
    ] == "INFEASIBLE"

    print(
        "Test 12: Horizontal overlap rejected - PASS"
    )


    # Test 13: Soft horizontal relationship deferred

    soft_relationship = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
        priority="soft",
        weight=8,
    )

    context = make_context(
        [soft_relationship]
    )

    before = len(
        context["model"].proto.constraints
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    summary = get_horizontal_constraint_summary(
        context
    )

    assert summary["total_constraints"] == 0

    assert summary["soft_relationships_deferred"] == 1

    assert len(
        context["model"].proto.constraints
    ) == before

    print(
        "Test 13: Soft relationship deferred - PASS"
    )


    # Test 14: Soft relationship is not mandatory

    variables = context["room_variables"]

    context["model"].add(

        variables["kitchen_1"]["x"]

        >= variables["living_1"]["x_end"]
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

    assert kitchen["x"] >= living["x_end"]

    print(
        "Test 14: Soft relationship flexibility - PASS"
    )


    # Test 15: Duplicate initialization rejected

    context = make_context(
        [left_relationship]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    expect_value_error(
        add_all_horizontal_relationship_constraints,
        context,
    )

    print(
        "Test 15: Duplicate initialization - PASS"
    )


    # Test 16: Duplicate individual constraint

    context = make_context(
        [left_relationship]
    )

    relationship = context[
        "directional_information"
    ]["hard"]["horizontal"][0]

    add_horizontal_relationship_constraint(
        context,
        relationship,
    )

    expect_value_error(
        add_horizontal_relationship_constraint,
        context,
        relationship,
    )

    print(
        "Test 16: Duplicate constraint rejection - PASS"
    )


    # Test 17: Unregistered relationship rejection

    context = make_context(
        [left_relationship]
    )

    unregistered = {
        **right_relationship,
        "weight": None,
    }

    expect_value_error(
        add_horizontal_relationship_constraint,
        context,
        unregistered,
    )

    print(
        "Test 17: Unregistered relationship - PASS"
    )


    # Test 18: Vertical relationship rejection

    vertical = {
        "type": "behind",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "hard",
        "weight": None,
    }

    expect_value_error(
        add_horizontal_relationship_constraint,
        context,
        vertical,
    )

    print(
        "Test 18: Vertical relationship rejection - PASS"
    )


    # Test 19: Original input preservation

    context = make_context(
        [left_relationship, right_relationship]
    )

    original = deepcopy(
        context["prepared_inputs"]["relationships"]
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    print(
        "Test 19: Input preservation - PASS"
    )


    # Test 20: No new geometry variables

    context = make_context(
        [left_relationship, right_relationship]
    )

    before = len(
        context["model"].proto.variables
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.variables
    ) == before

    print(
        "Test 20: Geometry variable preservation - PASS"
    )


    # Test 21: Registry coverage

    summary = get_horizontal_constraint_summary(
        context
    )

    assert summary["total_hard_horizontal"] == 2

    assert summary["total_constraints"] == 2

    assert summary["left_of_constraints"] == 1

    assert summary["right_of_constraints"] == 1

    assert summary[
        "all_hard_relationships_covered"
    ]

    print(
        "Test 21: Registry coverage - PASS"
    )


    # Test 22: JSON serialization

    json.dumps(summary)

    print(
        "Test 22: JSON serialization - PASS"
    )


    # Test 23: Existing mixed constraints

    context = make_context(
        case_name="Mixed hard and soft constraints"
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_horizontal_relationship(
        context,
        solver,
        left_relationship,
    )

    mixed_summary = (
        get_horizontal_constraint_summary(
            context
        )
    )

    assert mixed_summary["total_constraints"] == 1

    assert len(
        context["directional_information"]
        ["deferred"]["soft"]
    ) == 2

    print(
        "Test 23: Existing mixed constraints - PASS"
    )


    # Test 24: Stale relationship information

    context = make_context(
        [left_relationship]
    )

    context[
        "directional_information"
    ]["hard"]["horizontal"].clear()

    expect_value_error(
        validate_horizontal_constraint_prerequisites,
        context,
    )

    print(
        "Test 24: Stale information rejection - PASS"
    )


    # Test 25: Diverse configurations

    print(
        "\n--- Diverse horizontal constraints ---"
    )

    total_rooms = 0

    total_horizontal = 0

    verified_horizontal = 0

    for name, raw_spec, validator in VALID_CASES:

        context = build_fundamental_geometry_model(
            deepcopy(raw_spec),
            config=TEST_CONFIG,
        )

        initialize_directional_information(
            context
        )

        add_all_horizontal_relationship_constraints(
            context
        )

        solver = solve_verified(context)

        relationships = context[
            "directional_information"
        ]["hard"]["horizontal"]

        for relationship in relationships:

            assert_horizontal_relationship(
                context,
                solver,
                relationship,
            )

            verified_horizontal += 1

        case_summary = (
            get_horizontal_constraint_summary(
                context
            )
        )

        assert case_summary[
            "all_hard_relationships_covered"
        ]

        total_rooms += len(context["room_ids"])

        total_horizontal += len(relationships)

        print(
            f"  {name} | "
            f"Horizontal: {len(relationships)} "
            f"- PASS"
        )

    assert (
        total_horizontal == verified_horizontal
    )

    print(
        "Test 25: Diverse configurations - PASS"
    )


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== HORIZONTAL CONSTRAINT SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== DIVERSE SUMMARY =====")

    print(
        "Configurations:",
        len(VALID_CASES),
    )

    print("Total rooms:", total_rooms)

    print(
        "Hard horizontal relationships:",
        total_horizontal,
    )

    print(
        "Verified horizontal relationships:",
        verified_horizontal,
    )

    print(
        "Horizontal violations:",
        total_horizontal - verified_horizontal,
    )

    print(
        "\nAll horizontal constraint tests passed!"
    )


if __name__ == "__main__":

    main()

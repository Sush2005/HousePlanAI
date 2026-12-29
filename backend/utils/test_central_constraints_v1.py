
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    validate_central_constraint_prerequisites,
    get_central_reference_frame,
    add_central_relationship_constraint,
    add_all_central_relationship_constraints,
    get_central_constraint_summary,
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    add_all_regional_relationship_constraints,
    execute_fundamental_solver,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    get_case,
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

from utils.test_regional_constraints_v1 import (
    make_regional_relationship,
    assert_regional_relationship,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


# ==========================================
# Test helpers
# ==========================================

def make_central_relationship(
    source,
    priority="hard",
    weight=None,
):

    relationship = {
        "type": "central",
        "source": source,
    }

    if priority is not None:

        relationship["priority"] = priority

    if weight is not None:

        relationship["weight"] = weight

    return relationship


def assert_central_relationship(
    context,
    solver,
    relationship,
):

    room_id = relationship["source"]

    room = get_room_geometry(
        context,
        solver,
        room_id,
    )

    cx = room["x"] + room["width"] / 2

    cy = room["y"] + room["length"] / 2

    # Determine the reference independently.

    if room_id in context[
        "spatial_zones"
    ]["indoor_room_ids"]:

        building = context["building_variables"]

        x = solver.value(building["x"])

        y = solver.value(building["y"])

        width = solver.value(building["width"])

        length = solver.value(building["length"])

    else:

        x = 0

        y = 0

        width = context["plot"]["width"]

        length = context["plot"]["length"]

    tolerance = 1e-9

    assert (

        x + width / 3 - tolerance

        <= cx

        <= x + 2 * width / 3 + tolerance
    )

    assert (

        y + length / 3 - tolerance

        <= cy

        <= y + 2 * length / 3 + tolerance
    )


def make_outdoor_context(relationship):

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 60

    raw_spec["plot"]["length"] = 80

    raw_spec["rooms"].append({

        "id": "garden_1",

        "type": "Garden",

        "dimensions": {
            "width": 8,
            "length": 10,
            "unit": "ft",
            "mode": "exact",
            "priority": "hard",
        },
    })

    raw_spec["relationships"] = [
        relationship
    ]

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    return context


# ==========================================
# Main tests
# ==========================================

def main():

    print(
        "\n===== CENTRAL CONSTRAINT TESTS ====="
    )

    central = make_central_relationship(
        "living_1"
    )


    # Test 1: Valid prerequisites

    context = make_context([central])

    assert validate_central_constraint_prerequisites(
        context
    )

    print("Test 1: Valid prerequisites - PASS")


    # Test 2: Missing initialization

    context = make_context(
        [central],
        initialize=False,
    )

    expect_value_error(
        validate_central_constraint_prerequisites,
        context,
    )

    print("Test 2: Missing initialization - PASS")


    # Test 3: Empty relationships

    context = make_context([])

    before = len(
        context["model"].proto.constraints
    )

    add_all_central_relationship_constraints(
        context
    )

    summary = get_central_constraint_summary(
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


    # Test 4: Indoor reference frame

    context = make_context([central])

    reference = get_central_reference_frame(
        context,
        "living_1",
    )

    assert reference[
        "reference_frame"
    ] == "building"

    print("Test 4: Indoor reference frame - PASS")


    # Test 5: Outdoor reference frame

    garden = make_central_relationship(
        "garden_1"
    )

    context = make_outdoor_context(garden)

    reference = get_central_reference_frame(
        context,
        "garden_1",
    )

    assert reference[
        "reference_frame"
    ] == "plot"

    assert reference["x"] == 0

    assert reference["y"] == 0

    print("Test 5: Outdoor reference frame - PASS")


    # Test 6: Unknown room rejection

    expect_value_error(
        get_central_reference_frame,
        context,
        "unknown_room",
    )

    print("Test 6: Unknown room rejection - PASS")


    # Test 7: Mathematical constraint creation

    context = make_context([central])

    before = len(
        context["model"].proto.constraints
    )

    add_all_central_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.constraints
    ) == before + 4

    summary = get_central_constraint_summary(
        context
    )

    assert summary[
        "total_mathematical_constraints"
    ] == 4

    print("Test 7: Constraint creation - PASS")


    # Test 8: Actual indoor central placement

    solver = solve_verified(context)

    assert_central_relationship(
        context,
        solver,
        central,
    )

    print("Test 8: Indoor central placement - PASS")


    # Test 9: Actual outdoor central placement

    context = make_outdoor_context(garden)

    add_all_central_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_central_relationship(
        context,
        solver,
        garden,
    )

    summary = get_central_constraint_summary(
        context
    )

    assert summary[
        "plot_center_relationships"
    ] == 1

    print("Test 9: Outdoor central placement - PASS")


    # Test 10: Dynamic building offset

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 60

    raw_spec["plot"]["length"] = 80

    raw_spec["relationships"] = [central]

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_central_relationship_constraints(
        context
    )

    building = context["building_variables"]

    model = context["model"]

    # Building occupies x=5..35 ft
    # and y=5..35 ft.

    model.add(building["x"] == 60)

    model.add(building["y"] == 60)

    model.add(building["width"] == 360)

    model.add(building["length"] == 360)

    solver = solve_verified(context)

    assert_central_relationship(
        context,
        solver,
        central,
    )

    room = get_room_geometry(
        context,
        solver,
        "living_1",
    )

    cy = room["y"] + room["length"] / 2

    # Building center region ends at y=25 ft.
    # Plot center region starts at y=26.67 ft.

    assert cy < context["plot"]["length"] / 3

    print("Test 10: Dynamic building offset - PASS")


    # Test 11: Exact central boundary

    context = make_context([central])

    add_all_central_relationship_constraints(
        context
    )

    building = context["building_variables"]

    room = context["room_variables"]["living_1"]

    context["model"].add(

        3 * room["center_x2"]

        == 6 * building["x"]

        + 2 * building["width"]
    )

    solver = solve_verified(context)

    assert_central_relationship(
        context,
        solver,
        central,
    )

    print("Test 11: Exact central boundary - PASS")


    # Test 12: Incorrect central placement

    context = make_context([central])

    add_all_central_relationship_constraints(
        context
    )

    building = context["building_variables"]

    room = context["room_variables"]["living_1"]

    context["model"].add(

        3 * room["center_x2"]

        < 6 * building["x"]

        + 2 * building["width"]
    )

    execution = execute_fundamental_solver(
        context
    )

    assert execution["result"][
        "solver_status"
    ] == "INFEASIBLE"

    print("Test 12: Wrong placement rejected - PASS")


    # Test 13: Default central priority

    default = make_central_relationship(
        "living_1",
        priority=None,
    )

    context = make_context([default])

    information = context[
        "directional_information"
    ]

    assert len(
        information["hard"]["central"]
    ) == 0

    assert len(
        information["soft"]["central"]
    ) == 1

    print("Test 13: Default soft priority - PASS")


    # Test 14: Explicit soft preference

    soft = make_central_relationship(
        "living_1",
        priority="soft",
        weight=9,
    )

    context = make_context([soft])

    information = context[
        "directional_information"
    ]

    assert information[
        "soft"
    ]["central"][0]["weight"] == 9

    print("Test 14: Soft weight preservation - PASS")


    # Test 15: Soft relationship deferred

    before = len(
        context["model"].proto.constraints
    )

    add_all_central_relationship_constraints(
        context
    )

    summary = get_central_constraint_summary(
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

    print("Test 15: Soft relationship deferred - PASS")


    # Test 16: Soft relationship flexibility

    building = context["building_variables"]

    room = context["room_variables"]["living_1"]

    context["model"].add(

        3 * room["center_x2"]

        < 6 * building["x"]

        + 2 * building["width"]
    )

    solver = solve_verified(context)

    print("Test 16: Soft flexibility - PASS")


    # Test 17: Duplicate initialization

    context = make_context([central])

    add_all_central_relationship_constraints(
        context
    )

    expect_value_error(
        add_all_central_relationship_constraints,
        context,
    )

    print("Test 17: Duplicate initialization - PASS")


    # Test 18: Duplicate individual constraint

    context = make_context([central])

    prepared = context[
        "directional_information"
    ]["hard"]["central"][0]

    add_central_relationship_constraint(
        context,
        prepared,
    )

    expect_value_error(
        add_central_relationship_constraint,
        context,
        prepared,
    )

    print("Test 18: Duplicate constraint - PASS")


    # Test 19: Unregistered relationship

    context = make_context([central])

    unregistered = {

        **prepared,

        "source": "kitchen_1",
    }

    expect_value_error(
        add_central_relationship_constraint,
        context,
        unregistered,
    )

    print("Test 19: Unregistered relationship - PASS")


    # Test 20: Non-central relationship rejection

    regional = {

        "type": "located_in",

        "source": "living_1",

        "location": "center",

        "priority": "hard",

        "weight": None,
    }

    expect_value_error(
        add_central_relationship_constraint,
        context,
        regional,
    )

    print("Test 20: Non-central rejection - PASS")


    # Test 21: Input preservation

    context = make_context([central])

    original = deepcopy(
        context["prepared_inputs"]["relationships"]
    )

    add_all_central_relationship_constraints(
        context
    )

    assert context[
        "prepared_inputs"
    ]["relationships"] == original

    print("Test 21: Input preservation - PASS")


    # Test 22: Geometry variable preservation

    context = make_context([central])

    before = len(
        context["model"].proto.variables
    )

    add_all_central_relationship_constraints(
        context
    )

    assert len(
        context["model"].proto.variables
    ) == before

    print("Test 22: Geometry preservation - PASS")


    # Test 23: Multiple central relationships

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 60

    raw_spec["plot"]["length"] = 80

    relationships = [

        central,

        make_central_relationship(
            "dining_1"
        ),
    ]

    raw_spec["relationships"] = relationships

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_central_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in relationships:

        assert_central_relationship(
            context,
            solver,
            relationship,
        )

    summary = get_central_constraint_summary(
        context
    )

    assert summary[
        "total_mathematical_constraints"
    ] == 8

    print("Test 23: Multiple central relationships - PASS")


    # Test 24: Registry coverage

    assert summary[
        "all_hard_relationships_covered"
    ]

    assert summary[
        "building_center_relationships"
    ] == 2

    assert summary[
        "total_relationships_registered"
    ] == 2

    print("Test 24: Registry coverage - PASS")


    # Test 25: JSON serialization

    json.dumps(summary)

    print("Test 25: JSON serialization - PASS")


    # Test 26: Combined directional constraints

    horizontal = make_relationship(
        "left_of",
        "kitchen_1",
        "living_1",
    )

    vertical = make_relationship(
        "behind",
        "kitchen_1",
        "living_1",
    )

    regional = make_regional_relationship(
        "kitchen_1",
        "rear_left",
    )

    context = make_context([

        central,

        horizontal,

        vertical,

        regional,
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

    add_all_central_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_central_relationship(
        context,
        solver,
        central,
    )

    assert_horizontal_relationship(
        context,
        solver,
        horizontal,
    )

    assert_vertical_relationship(
        context,
        solver,
        vertical,
    )

    assert_regional_relationship(
        context,
        solver,
        regional,
    )

    print("Test 26: Directional integration - PASS")


    # Test 27: Stale information rejection

    context = make_context([central])

    context[
        "directional_information"
    ]["hard"]["central"].clear()

    expect_value_error(
        validate_central_constraint_prerequisites,
        context,
    )

    print("Test 27: Stale information rejection - PASS")


    # Test 28: Diverse configurations

    print("\n--- Diverse central constraints ---")

    total_rooms = 0

    verified_central = 0

    total_constraints = 0

    for name, raw_spec, validator in VALID_CASES:

        specification = deepcopy(raw_spec)

        # Add a hard central requirement to
        # every existing valid configuration.

        living_id = next(

            room["id"]

            for room in specification["rooms"]

            if room["type"] == "LivingRoom"
        )

        relationship = make_central_relationship(
            living_id
        )

        specification["relationships"].append(
            relationship
        )

        context = build_fundamental_geometry_model(
            specification,
            config=TEST_CONFIG,
        )

        initialize_directional_information(
            context
        )

        add_all_central_relationship_constraints(
            context
        )

        solver = solve_verified(context)

        central_relationships = context[
            "directional_information"
        ]["hard"]["central"]

        for item in central_relationships:

            assert_central_relationship(
                context,
                solver,
                item,
            )

            verified_central += 1

        case_summary = (
            get_central_constraint_summary(
                context
            )
        )

        assert case_summary[
            "all_hard_relationships_covered"
        ]

        total_constraints += case_summary[
            "total_mathematical_constraints"
        ]

        total_rooms += len(
            context["room_ids"]
        )

        print(

            f"  {name} | "

            f"Central: {len(central_relationships)} "

            "- PASS"
        )

    assert verified_central >= len(VALID_CASES)

    print("Test 28: Diverse configurations - PASS")


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== CENTRAL CONSTRAINT SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== DIVERSE SUMMARY =====")

    print(
        "Configurations:",
        len(VALID_CASES),
    )

    print(
        "Total rooms:",
        total_rooms,
    )

    print(
        "Verified central relationships:",
        verified_central,
    )

    print(
        "Mathematical constraints:",
        total_constraints,
    )

    print(
        "Central violations:",
        0,
    )

    print(
        "\nAll central constraint tests passed!"
    )


if __name__ == "__main__":

    main()

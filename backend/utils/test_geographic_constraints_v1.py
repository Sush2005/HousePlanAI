
from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    initialize_directional_information,
    add_all_regional_relationship_constraints,
    get_regional_constraint_summary,
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    execute_fundamental_solver,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
    get_case,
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


# ==========================================
# 1. Independent expected geographic mapping
# ==========================================

EXPECTED_GEOGRAPHIC_MAPPING = {

    "north": {
        "north": "front",
        "south": "rear",
        "east": "left",
        "west": "right",
        "northeast": "front_left",
        "northwest": "front_right",
        "southeast": "rear_left",
        "southwest": "rear_right",
    },

    "south": {
        "north": "rear",
        "south": "front",
        "east": "right",
        "west": "left",
        "northeast": "rear_right",
        "northwest": "rear_left",
        "southeast": "front_right",
        "southwest": "front_left",
    },

    "east": {
        "north": "right",
        "south": "left",
        "east": "front",
        "west": "rear",
        "northeast": "front_right",
        "northwest": "rear_right",
        "southeast": "front_left",
        "southwest": "rear_left",
    },

    "west": {
        "north": "left",
        "south": "right",
        "east": "rear",
        "west": "front",
        "northeast": "rear_left",
        "northwest": "front_left",
        "southeast": "rear_right",
        "southwest": "front_right",
    },
}


# ==========================================
# 2. Test helpers
# ==========================================

def make_geographic_context(
    facing,
    relationships,
    case_name="Standard 2BHK",
):

    raw_spec = get_case(case_name)

    raw_spec["plot"]["facing"] = facing

    raw_spec["relationships"] = deepcopy(
        relationships
    )

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(
        context
    )

    return context


def assert_geographic_normalization(
    context,
    source,
    direction,
    priority="hard",
):

    facing = context["plot"]["facing"]

    expected_location = (
        EXPECTED_GEOGRAPHIC_MAPPING
        [facing][direction]
    )

    relationships = context[
        "directional_information"
    ][priority]["regional"]

    matches = [

        relationship

        for relationship in relationships

        if relationship["source"] == source

        and relationship["location"]
        == expected_location
    ]

    assert matches, {

        "source": source,

        "facing": facing,

        "direction": direction,

        "expected_location": expected_location,

        "actual_relationships": relationships,
    }

    return matches[0]


def assert_geographic_placement(
    context,
    solver,
    source,
    direction,
):

    relationship = (
        assert_geographic_normalization(
            context,
            source,
            direction,
        )
    )

    assert_regional_relationship(
        context,
        solver,
        relationship,
    )

    return relationship["location"]


# ==========================================
# 3. Main tests
# ==========================================

def main():

    print(
        "\n===== GEOGRAPHIC CONSTRAINT TESTS ====="
    )

    test_number = 0

    orientation_results = []

    total_rooms = 0

    total_mathematical_constraints = 0


    # ======================================
    # Tests 1-32:
    # Every geographic orientation
    # ======================================

    for facing, mapping in (
        EXPECTED_GEOGRAPHIC_MAPPING.items()
    ):

        print(
            f"\n--- {facing.upper()}-FACING PLOT ---"
        )

        for direction, expected in mapping.items():

            relationship = (
                make_regional_relationship(
                    "kitchen_1",
                    direction,
                )
            )

            context = make_geographic_context(
                facing,
                [relationship],
            )

            normalized = (
                assert_geographic_normalization(
                    context,
                    "kitchen_1",
                    direction,
                )
            )

            assert normalized["location"] == expected

            add_all_regional_relationship_constraints(
                context
            )

            solver = solve_verified(context)

            actual_location = (
                assert_geographic_placement(
                    context,
                    solver,
                    "kitchen_1",
                    direction,
                )
            )

            summary = get_regional_constraint_summary(
                context
            )

            assert summary[
                "all_hard_relationships_covered"
            ]

            assert summary[
                "total_relationships_registered"
            ] == 1

            expected_constraints = (
                2 if "_" in expected else 1
            )

            assert summary[
                "total_mathematical_constraints"
            ] == expected_constraints

            room = get_room_geometry(
                context,
                solver,
                "kitchen_1",
            )

            center_x = (
                room["x"] + room["width"] / 2
            )

            center_y = (
                room["y"] + room["length"] / 2
            )

            orientation_results.append({

                "facing": facing,

                "geographic_direction": direction,

                "expected_location": expected,

                "actual_location": actual_location,

                "center_x_ft": center_x / 12,

                "center_y_ft": center_y / 12,

                "verified": True,
            })

            total_rooms += len(
                context["room_ids"]
            )

            total_mathematical_constraints += (
                expected_constraints
            )

            test_number += 1

            print(
                f"Test {test_number}: "
                f"{direction} -> "
                f"{actual_location} - PASS"
            )

    assert test_number == 32


    # ======================================
    # Test 33: Multiple geographic locations
    # ======================================

    relationships = [

        make_regional_relationship(
            "kitchen_1",
            "southeast",
        ),

        make_regional_relationship(
            "master_1",
            "southwest",
        ),

        make_regional_relationship(
            "common_1",
            "northwest",
        ),
    ]

    context = make_geographic_context(
        "east",
        relationships,
    )

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    for relationship in relationships:

        assert_geographic_placement(
            context,
            solver,
            relationship["source"],
            relationship["location"],
        )

    summary = get_regional_constraint_summary(
        context
    )

    assert summary[
        "total_relationships_registered"
    ] == 3

    assert summary[
        "total_mathematical_constraints"
    ] == 6

    print(
        "\nTest 33: Multiple geographic locations "
        "- PASS"
    )


    # ======================================
    # Test 34: Geographic and local regions
    # ======================================

    relationships = [

        make_regional_relationship(
            "kitchen_1",
            "northeast",
        ),

        make_regional_relationship(
            "master_1",
            "rear_left",
        ),
    ]

    context = make_geographic_context(
        "east",
        relationships,
    )

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_geographic_placement(
        context,
        solver,
        "kitchen_1",
        "northeast",
    )

    assert_regional_relationship(
        context,
        solver,
        relationships[1],
    )

    print(
        "Test 34: Geographic and local regions "
        "- PASS"
    )


    # ======================================
    # Test 35: Outdoor geographic placement
    # ======================================

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["width"] = 40

    raw_spec["plot"]["length"] = 60

    raw_spec["plot"]["facing"] = "east"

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

        make_regional_relationship(
            "garden_1",
            "northeast",
        ),
    ]

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_geographic_placement(
        context,
        solver,
        "garden_1",
        "northeast",
    )

    assert "garden_1" in context[
        "spatial_zones"
    ]["outdoor_room_ids"]

    print(
        "Test 35: Outdoor geographic placement "
        "- PASS"
    )


    # ======================================
    # Test 36: Missing facing rejection
    # ======================================

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"].pop("facing", None)

    raw_spec["relationships"] = [

        make_regional_relationship(
            "kitchen_1",
            "northeast",
        ),
    ]

    expect_value_error(
        build_fundamental_geometry_model,
        raw_spec,
    )

    print(
        "Test 36: Missing facing rejection - PASS"
    )


    # ======================================
    # Test 37: Invalid facing rejection
    # ======================================

    raw_spec["plot"]["facing"] = (
        "invalid_direction"
    )

    expect_value_error(
        build_fundamental_geometry_model,
        raw_spec,
    )

    print(
        "Test 37: Invalid facing rejection - PASS"
    )


    # ======================================
    # Test 38: Local regions without facing
    # ======================================

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"].pop("facing", None)

    local_relationship = (
        make_regional_relationship(
            "kitchen_1",
            "rear_right",
        )
    )

    raw_spec["relationships"] = [
        local_relationship
    ]

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_regional_relationship(
        context,
        solver,
        local_relationship,
    )

    print(
        "Test 38: Local regions without facing "
        "- PASS"
    )


    # ======================================
    # Test 39: Contradictory geographic regions
    # ======================================

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["facing"] = "east"

    raw_spec["relationships"] = [

        make_regional_relationship(
            "kitchen_1",
            "north",
        ),

        make_regional_relationship(
            "kitchen_1",
            "south",
        ),
    ]

    expect_value_error(
        build_fundamental_geometry_model,
        raw_spec,
    )

    print(
        "Test 39: Contradictory geographic regions "
        "- PASS"
    )


    # ======================================
    # Test 40: Geographic and local conflict
    # ======================================

    raw_spec["relationships"] = [

        make_regional_relationship(
            "kitchen_1",
            "northeast",
        ),

        make_regional_relationship(
            "kitchen_1",
            "rear_left",
        ),
    ]

    expect_value_error(
        build_fundamental_geometry_model,
        raw_spec,
    )

    print(
        "Test 40: Geographic and local conflict "
        "- PASS"
    )


    # ======================================
    # Test 41: Soft geographic preference
    # ======================================

    soft = make_regional_relationship(
        "kitchen_1",
        "northeast",
        priority="soft",
        weight=8,
    )

    context = make_geographic_context(
        "east",
        [soft],
    )

    normalized = assert_geographic_normalization(
        context,
        "kitchen_1",
        "northeast",
        priority="soft",
    )

    assert normalized["weight"] == 8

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
    ] == 0

    assert summary[
        "soft_relationships_deferred"
    ] == 1

    assert len(
        context["model"].proto.constraints
    ) == before

    print(
        "Test 41: Soft geographic preference "
        "- PASS"
    )


    # ======================================
    # Test 42: Soft geographic flexibility
    # ======================================

    variables = context[
        "room_variables"
    ]["kitchen_1"]

    # Force kitchen into rear-left, opposite
    # to the preferred front-right location.

    context["model"].add(

        3 * variables["center_x2"]
        <= 2 * context["plot"]["width"]
    )

    context["model"].add(

        3 * variables["center_y2"]
        <= 2 * context["plot"]["length"]
    )

    solver = solve_verified(context)

    assert_regional_relationship(
        context,
        solver,
        make_regional_relationship(
            "kitchen_1",
            "rear_left",
        ),
    )

    print(
        "Test 42: Soft geographic flexibility "
        "- PASS"
    )


    # ======================================
    # Test 43: Metric plot compatibility
    # ======================================

    relationship = make_regional_relationship(
        "kitchen_1",
        "northwest",
    )

    context = make_geographic_context(
        "west",
        [relationship],
        case_name="Metric plot",
    )

    add_all_regional_relationship_constraints(
        context
    )

    solver = solve_verified(context)

    assert_geographic_placement(
        context,
        solver,
        "kitchen_1",
        "northwest",
    )

    assert context["plot"]["unit"] == "inch"

    print(
        "Test 43: Metric plot compatibility "
        "- PASS"
    )


    # ======================================
    # Test 44: Combined directional constraints
    # ======================================

    geographic = make_regional_relationship(
        "kitchen_1",
        "southwest",
    )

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

    context = make_geographic_context(
        "east",
        [
            geographic,
            horizontal,
            vertical,
        ],
    )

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

    assert_geographic_placement(
        context,
        solver,
        "kitchen_1",
        "southwest",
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

    print(
        "Test 44: Combined directional constraints "
        "- PASS"
    )


    # ======================================
    # Test 45: Incorrect geographic placement
    # ======================================

    context = make_geographic_context(

        "east",

        [
            make_regional_relationship(
                "kitchen_1",
                "northeast",
            ),
        ],
    )

    add_all_regional_relationship_constraints(
        context
    )

    variables = context[
        "room_variables"
    ]["kitchen_1"]

    # Northeast maps to front-right.
    # Force the kitchen into the left region.

    context["model"].add(

        3 * variables["center_x2"]
        <= 2 * context["plot"]["width"]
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

    print(
        "Test 45: Incorrect geographic placement "
        "- PASS"
    )


    # ======================================
    # Test 46: Original input preservation
    # ======================================

    raw_spec = get_case("Standard 2BHK")

    raw_spec["plot"]["facing"] = "north"

    raw_spec["relationships"] = [

        make_regional_relationship(
            "kitchen_1",
            "northeast",
        ),
    ]

    original = deepcopy(raw_spec)

    context = build_fundamental_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    initialize_directional_information(context)

    add_all_regional_relationship_constraints(
        context
    )

    assert raw_spec == original

    assert raw_spec[
        "relationships"
    ][0]["location"] == "northeast"

    assert_geographic_normalization(
        context,
        "kitchen_1",
        "northeast",
    )

    print(
        "Test 46: Original input preservation "
        "- PASS"
    )


    # ======================================
    # Test 47: JSON serialization
    # ======================================

    json.dumps(orientation_results)

    json.dumps(
        get_regional_constraint_summary(
            context
        )
    )

    print(
        "Test 47: JSON serialization - PASS"
    )


    # ======================================
    # Test 48: Complete orientation coverage
    # ======================================

    verified_combinations = {

        (
            result["facing"],
            result["geographic_direction"],
        )

        for result in orientation_results

        if result["verified"]
    }

    expected_combinations = {

        (facing, direction)

        for facing, mapping in (
            EXPECTED_GEOGRAPHIC_MAPPING.items()
        )

        for direction in mapping
    }

    assert (
        verified_combinations
        == expected_combinations
    )

    assert len(verified_combinations) == 32

    assert all(

        result["expected_location"]
        == result["actual_location"]

        for result in orientation_results
    )

    print(
        "Test 48: Complete orientation coverage "
        "- PASS"
    )


    # ======================================
    # Final summary
    # ======================================

    print(
        "\n===== GEOGRAPHIC CONSTRAINT SUMMARY ====="
    )

    print(
        "Facing directions tested:",
        len(EXPECTED_GEOGRAPHIC_MAPPING),
    )

    print(
        "Compass directions per facing:",
        8,
    )

    print(
        "Orientation combinations:",
        len(orientation_results),
    )

    print(
        "Verified combinations:",
        len(verified_combinations),
    )

    print(
        "Room instances in orientation tests:",
        total_rooms,
    )

    print(
        "Mathematical constraints in orientation tests:",
        total_mathematical_constraints,
    )

    print(
        "Geographic violations:",
        sum(
            not result["verified"]
            for result in orientation_results
        ),
    )

    print(
        "Orientation coverage:",
        "100%",
    )

    print("\n===== ORIENTATION MAPPING RESULTS =====")

    for result in orientation_results:

        print(

            f"{result['facing']:6} | "

            f"{result['geographic_direction']:10} | "

            f"{result['actual_location']:12} | "

            "VERIFIED"
        )

    print(
        "\nAll geographic constraint tests passed!"
    )


if __name__ == "__main__":

    main()

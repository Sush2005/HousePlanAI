
"""
Diverse Advanced Relationship Preparation Tests
================================================

Stage 4 - Milestone 7 - Step 7.1.4
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_connectivity_geometry_model,
    prepare_advanced_relationships,
    initialize_advanced_relationship_information,
    collect_advanced_relationship_records,
    get_advanced_relationship_summary,
)


TEST_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_room(
    room_id,
    room_type,
    size="medium",
    attached_to=None,
):

    room = {
        "id": room_id,
        "type": room_type,
        "size": size,
    }

    if attached_to is not None:

        room["attached_to"] = attached_to

    return room


def make_proximity(
    kind,
    source,
    target,
    distance=None,
    unit="ft",
    priority="hard",
    weight=5,
):

    record = {
        "type": kind,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if distance is not None:

        record["distance"] = distance
        record["unit"] = unit

    if priority == "soft":

        record["weight"] = weight

    return record


def make_between(
    source,
    first_target,
    second_target,
    axis="either",
    priority="hard",
    weight=5,
):

    record = {
        "type": "between",
        "source": source,
        "targets": [
            first_target,
            second_target,
        ],
        "axis": axis,
        "priority": priority,
    }

    if priority == "soft":

        record["weight"] = weight

    return record


def make_sequence(
    rooms,
    direction,
    location=None,
    priority="hard",
    weight=5,
):

    record = {
        "type": "ordered_sequence",
        "rooms": list(rooms),
        "direction": direction,
        "priority": priority,
    }

    if location is not None:

        record["location"] = location

    if priority == "soft":

        record["weight"] = weight

    return record


def make_binary_relationship(
    kind,
    source,
    target,
    priority="hard",
    weight=5,
):

    record = {
        "type": kind,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if priority == "soft":

        record["weight"] = weight

    return record


def make_spec(
    rooms,
    relationships,
    width=80,
    length=100,
    unit="ft",
    facing=None,
):

    plot = {
        "width": width,
        "length": length,
        "unit": unit,
    }

    if facing is not None:

        plot["facing"] = facing

    return {
        "plot": plot,

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": deepcopy(rooms),

        "relationships": deepcopy(relationships),
    }


def standard_rooms():

    return [

        make_room("living_1", "LivingRoom"),

        make_room("master_1", "MasterRoom"),

        make_room("common_1", "CommonRoom"),

        make_room("kitchen_1", "Kitchen"),

        make_room("dining_1", "DiningRoom"),

        make_room("bathroom_1", "Bathroom"),

        make_room("pooja_1", "PoojaRoom"),

        make_room("storage_1", "Storage"),
    ]


def find_record(
    records,
    kind,
    source=None,
    target=None,
):

    matches = [

        record

        for record in records

        if record["type"] == kind

        and (
            source is None
            or record.get("source") == source
        )

        and (
            target is None
            or record.get("target") == target
        )
    ]

    assert len(matches) == 1, (
        f"Expected exactly one matching relationship: "
        f"{kind}, {source}, {target}"
    )

    return matches[0]


def raises_value_error(function):

    try:

        function()

    except ValueError:

        return True

    return False


# ============================================================
# 2. COMMON INTEGRATION VERIFICATION
# ============================================================

def verify_preparation(
    spec,
    expected_hard,
    expected_soft,
    expected_non_advanced,
    check,
):

    original_spec = deepcopy(spec)

    context = build_connectivity_geometry_model(

        spec,

        config=TEST_CONFIG,
    )

    original_relationships = deepcopy(

        context["prepared_inputs"]["relationships"]
    )

    original_variables = len(

        context["model"].proto.variables
    )

    original_constraints = len(

        context["model"].proto.constraints
    )

    original_registry = deepcopy(

        context["constraint_registry"]
    )

    independent_information = (

        prepare_advanced_relationships(context)
    )

    information = (

        initialize_advanced_relationship_information(
            context
        )
    )

    summary = get_advanced_relationship_summary(
        context
    )

    records = collect_advanced_relationship_records(
        information
    )

    check(
        "Original specification unchanged",

        spec == original_spec,
    )

    check(
        "Original prepared relationships unchanged",

        context["prepared_inputs"]["relationships"]
        == original_relationships,
    )

    check(
        "Independent preparation matches initialization",

        independent_information == information,
    )

    check(
        "Correct hard relationship count",

        summary["total_hard_advanced"]
        == expected_hard,
    )

    check(
        "Correct soft relationship count",

        summary["total_soft_advanced"]
        == expected_soft,
    )

    check(
        "Correct total advanced relationship count",

        summary["total_advanced_relationships"]
        == expected_hard + expected_soft,
    )

    check(
        "Correct non-advanced relationship count",

        summary["total_non_advanced_hard"]
        + summary["total_non_advanced_soft"]
        == expected_non_advanced,
    )

    check(
        "All prepared relationships accounted for",

        len(records) + expected_non_advanced

        == len(original_relationships["hard"])

        + len(original_relationships["soft"]),
    )

    check(
        "All hard records have no weight",

        all(

            "weight" not in record

            for record in records

            if record["priority"] == "hard"
        ),
    )

    check(
        "All soft weights are valid",

        all(

            isinstance(record["weight"], int)

            and not isinstance(record["weight"], bool)

            and 1 <= record["weight"] <= 10

            for record in records

            if record["priority"] == "soft"
        ),
    )

    check(
        "No additional CP-SAT variables",

        len(context["model"].proto.variables)
        == original_variables,
    )

    check(
        "No additional mathematical constraints",

        len(context["model"].proto.constraints)
        == original_constraints,
    )

    check(
        "Original constraint registry preserved",

        context["constraint_registry"]
        == original_registry,
    )

    check(
        "Existing CP-SAT model remains valid",

        context["model"].validate() == "",
    )

    check(
        "Advanced constraints not falsely implemented",

        summary["mathematical_constraints_implemented"]
        is False,
    )

    check(
        "Soft optimization not falsely implemented",

        summary["soft_optimization_implemented"]
        is False,
    )

    check(
        "Advanced information JSON serializable",

        isinstance(
            json.dumps(information, allow_nan=False),
            str,
        ),
    )

    check(
        "Summary JSON serializable",

        isinstance(
            json.dumps(summary, allow_nan=False),
            str,
        ),
    )

    return context, records, summary


# ============================================================
# 3. MAIN TEST RUNNER
# ============================================================

def main():

    print(
        "\n===== DIVERSE ADVANCED PREPARATION TESTS ====="
    )

    passed = 0
    completed_cases = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    def start_case(name):

        print(f"\n===== CASE: {name} =====")

    # ========================================================
    # CASE 1: HARD-ONLY RELATIONSHIPS
    # ========================================================

    start_case("Hard-only relationships")

    spec = make_spec(

        standard_rooms(),

        [

            make_proximity(
                "near",
                "kitchen_1",
                "dining_1",
                distance=4,
            ),

            make_proximity(
                "far_from",
                "bathroom_1",
                "kitchen_1",
                distance=10,
            ),

            make_between(
                "pooja_1",
                "living_1",
                "dining_1",
                axis="horizontal",
            ),

            make_sequence(
                [
                    "bathroom_1",
                    "pooja_1",
                    "kitchen_1",
                    "dining_1",
                ],
                "left_to_right",
                location="rear",
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 4, 0, 0, check
    )

    check(
        "Hard-only: two proximity requirements",

        summary["hard_counts"]["proximity"] == 2,
    )

    check(
        "Hard-only: total soft weight is zero",

        summary["total_soft_weight"] == 0,
    )

    check(
        "Hard-only: three ordered pairs",

        summary["hard_ordered_pairs"] == 3,
    )

    completed_cases.append("Hard-only relationships")

    # ========================================================
    # CASE 2: SOFT-ONLY RELATIONSHIPS
    # ========================================================

    start_case("Soft-only relationships")

    spec = make_spec(

        standard_rooms(),

        [

            make_proximity(
                "near",
                "kitchen_1",
                "dining_1",
                priority="soft",
                weight=8,
            ),

            make_proximity(
                "far_from",
                "bathroom_1",
                "kitchen_1",
                priority="soft",
                weight=6,
            ),

            make_between(
                "pooja_1",
                "living_1",
                "dining_1",
                priority="soft",
                weight=7,
            ),

            make_sequence(
                [
                    "master_1",
                    "common_1",
                    "storage_1",
                ],
                "front_to_rear",
                priority="soft",
                weight=9,
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 0, 4, 0, check
    )

    check(
        "Soft-only: total preference weight is 30",

        summary["total_soft_weight"] == 30,
    )

    check(
        "Soft-only: two default proximity distances",

        summary["default_proximity_distances"] == 2,
    )

    check(
        "Soft-only: two ordered pairs",

        summary["soft_ordered_pairs"] == 2,
    )

    check(
        "Soft-only: between preference preserved",

        find_record(
            records, "between", "pooja_1"
        )["weight"] == 7,
    )

    completed_cases.append("Soft-only relationships")

    # ========================================================
    # CASE 3: MULTIPLE PROXIMITY REQUIREMENTS
    # ========================================================

    start_case("Multiple proximity requirements")

    requirements = [

        ("near", "kitchen_1", "dining_1", 3),

        ("near", "living_1", "master_1", 5),

        ("near", "pooja_1", "living_1", 0),

        ("far_from", "bathroom_1", "kitchen_1", 8),

        ("far_from", "storage_1", "master_1", 12),
    ]

    spec = make_spec(

        standard_rooms(),

        [

            make_proximity(
                kind,
                source,
                target,
                distance=distance,
            )

            for kind, source, target, distance

            in requirements
        ],
    )

    context, records, summary = verify_preparation(

        spec, 5, 0, 0, check
    )

    for kind, source, target, distance in requirements:

        record = find_record(
            records, kind, source, target
        )

        check(
            f"{source}/{target}: distance preserved",

            record["distance"] == distance * 12,
        )

        check(
            f"{source}/{target}: operator correct",

            record["distance_operator"]

            == ("<=" if kind == "near" else ">="),
        )

        check(
            f"{source}/{target}: explicit threshold",

            record["distance_source"] == "explicit",
        )

    completed_cases.append("Multiple proximity")

    # ========================================================
    # CASE 4: MULTIPLE BETWEEN RELATIONSHIPS
    # ========================================================

    start_case("Multiple between relationships")

    spec = make_spec(

        standard_rooms(),

        [

            make_between(
                "pooja_1",
                "living_1",
                "dining_1",
                axis="horizontal",
            ),

            make_between(
                "bathroom_1",
                "master_1",
                "common_1",
                axis="vertical",
            ),

            make_between(
                "storage_1",
                "kitchen_1",
                "dining_1",
                axis="either",
                priority="soft",
                weight=8,
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 2, 1, 0, check
    )

    for source, axis in [

        ("pooja_1", "horizontal"),

        ("bathroom_1", "vertical"),

        ("storage_1", "either"),
    ]:

        record = find_record(
            records, "between", source
        )

        check(
            f"{source}: correct between axis",

            record["axis"] == axis,
        )

        check(
            f"{source}: two target rooms preserved",

            len(record["targets"]) == 2,
        )

        check(
            f"{source}: projection overlap preserved",

            record["minimum_projection_overlap"] == 1,
        )

    completed_cases.append("Multiple between")

    # ========================================================
    # CASE 5: ALL FOUR SEQUENCE DIRECTIONS
    # ========================================================

    start_case("All four sequence directions")

    spec = make_spec(

        standard_rooms(),

        [

            make_sequence(
                ["bathroom_1", "pooja_1", "kitchen_1"],
                "left_to_right",
                location="rear",
            ),

            make_sequence(
                ["master_1", "common_1"],
                "right_to_left",
            ),

            make_sequence(
                ["living_1", "dining_1"],
                "front_to_rear",
            ),

            make_sequence(
                ["storage_1", "kitchen_1"],
                "rear_to_front",
                priority="soft",
                weight=8,
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 3, 1, 0, check
    )

    expected_mapping = {

        "left_to_right": "left_of",

        "right_to_left": "right_of",

        "front_to_rear": "in_front_of",

        "rear_to_front": "behind",
    }

    for record in records:

        expected = expected_mapping[
            record["direction"]
        ]

        check(
            f"{record['direction']}: correct binary mapping",

            record["binary_relationship"] == expected,
        )

        check(
            f"{record['direction']}: correct pair count",

            record["pair_count"]
            == len(record["rooms"]) - 1,
        )

        check(
            f"{record['direction']}: all pairs correct",

            all(

                pair["relationship"] == expected

                for pair in record["ordered_pairs"]
            ),
        )

    check(
        "Four hard ordered pairs",

        summary["hard_ordered_pairs"] == 4,
    )

    check(
        "One soft ordered pair",

        summary["soft_ordered_pairs"] == 1,
    )

    completed_cases.append("Four sequence directions")

    # ========================================================
    # CASE 6: GEOGRAPHIC SEQUENCE LOCATIONS
    # ========================================================

    start_case("Geographic sequence locations")

    expected_north_locations = {

        "north": "front",

        "south": "rear",

        "east": "right",

        "west": "left",
    }

    for facing, expected_location in (

        expected_north_locations.items()
    ):

        spec = make_spec(

            standard_rooms(),

            [

                make_sequence(
                    ["bathroom_1", "pooja_1"],
                    "left_to_right",
                    location="north",
                ),
            ],

            facing=facing,
        )

        context, records, summary = verify_preparation(

            spec, 1, 0, 0, check
        )

        record = records[0]

        check(
            f"{facing}-facing: north normalized correctly",

            record["location"] == expected_location,
        )

        check(
            f"{facing}-facing: regional placement retained",

            record["requires_regional_placement"]
            is True,
        )

    completed_cases.append("Geographic sequences")

    # ========================================================
    # CASE 7: METRIC DISTANCE CONVERSION
    # ========================================================

    start_case("Metric distance conversion")

    spec = make_spec(

        standard_rooms(),

        [

            make_proximity(
                "near",
                "kitchen_1",
                "dining_1",
                distance=1,
                unit="m",
            ),

            make_proximity(
                "far_from",
                "bathroom_1",
                "kitchen_1",
                distance=1,
                unit="m",
            ),

            make_proximity(
                "near",
                "living_1",
                "master_1",
                distance=2,
                unit="m",
                priority="soft",
                weight=9,
            ),
        ],

        width=24,

        length=30,

        unit="m",
    )

    context, records, summary = verify_preparation(

        spec, 2, 1, 0, check
    )

    near = find_record(
        records, "near", "kitchen_1"
    )

    far = find_record(
        records, "far_from", "bathroom_1"
    )

    soft_near = find_record(
        records, "near", "living_1"
    )

    check(
        "One-meter near distance rounded down to 39 inches",

        near["distance"] == 39,
    )

    check(
        "One-meter far distance rounded up to 40 inches",

        far["distance"] == 40,
    )

    check(
        "Two-meter near distance rounded down to 78 inches",

        soft_near["distance"] == 78,
    )

    check(
        "Metric distances converted only once",

        all(

            record["distance_unit"] == "inch"

            for record in records
        ),
    )

    check(
        "Metric soft weight preserved",

        soft_near["weight"] == 9,
    )

    completed_cases.append("Metric conversion")

    # ========================================================
    # CASE 8: GARDEN AND PARKING
    # ========================================================

    start_case("Garden and parking relationships")

    rooms = standard_rooms() + [

        make_room(
            "garden_1",
            "Garden",
            attached_to="living_1",
        ),

        make_room(
            "garden_2",
            "Garden",
            attached_to="master_1",
        ),

        make_room(
            "parking_1",
            "Parking",
        ),
    ]

    spec = make_spec(

        rooms,

        [

            make_proximity(
                "near",
                "parking_1",
                "living_1",
                distance=5,
            ),

            make_proximity(
                "far_from",
                "garden_1",
                "parking_1",
                distance=8,
                priority="soft",
                weight=7,
            ),

            make_between(
                "garden_1",
                "parking_1",
                "garden_2",
                axis="horizontal",
            ),

            make_sequence(
                ["garden_1", "parking_1"],
                "left_to_right",
                location="front",
                priority="soft",
                weight=6,
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 2, 2, 0, check
    )

    check(
        "Both gardens and parking retained",

        {

            "garden_1",

            "garden_2",

            "parking_1",

        }.issubset(set(context["room_ids"])),
    )

    check(
        "Outdoor room identities preserved",

        set(

            context["prepared_inputs"]["outdoor_room_ids"]

        ) == {

            "garden_1",

            "garden_2",

            "parking_1",
        },
    )

    check(
        "Both garden attachments preserved",

        len(
            context["prepared_inputs"]["attachments"]
        ) == 2,
    )

    check(
        "Garden and parking between targets preserved",

        find_record(

            records, "between", "garden_1"

        )["targets"] == ["parking_1", "garden_2"],
    )

    check(
        "Outdoor soft sequence weight preserved",

        find_record(

            records, "ordered_sequence"

        )["weight"] == 6,
    )

    completed_cases.append("Garden and parking")

    # ========================================================
    # CASE 9: MIXED ADVANCED AND EXISTING RELATIONSHIPS
    # ========================================================

    start_case("Mixed relationship integration")

    spec = make_spec(

        standard_rooms(),

        [

            make_proximity(
                "near",
                "kitchen_1",
                "dining_1",
                distance=4,
            ),

            make_between(
                "pooja_1",
                "living_1",
                "dining_1",
                priority="soft",
                weight=8,
            ),

            make_sequence(
                ["bathroom_1", "storage_1"],
                "left_to_right",
                location="rear",
            ),

            make_binary_relationship(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),

            make_binary_relationship(
                "connected",
                "living_1",
                "dining_1",
            ),

            make_binary_relationship(
                "adjacent_to",
                "kitchen_1",
                "storage_1",
                priority="soft",
                weight=6,
            ),

            {
                "type": "located_in",
                "source": "master_1",
                "location": "right",
                "priority": "hard",
            },
        ],
    )

    context, records, summary = verify_preparation(

        spec, 2, 1, 4, check
    )

    information = context[
        "advanced_relationship_information"
    ]

    check(
        "Three existing hard relationships retained",

        len(information["non_advanced"]["hard"]) == 3,
    )

    check(
        "One existing soft relationship retained",

        len(information["non_advanced"]["soft"]) == 1,
    )

    check(
        "Existing relationship types preserved",

        {

            record["type"]

            for record

            in information["non_advanced"]["hard"]

        } == {

            "left_of",

            "connected",

            "located_in",
        },
    )

    check(
        "Existing soft adjacency weight preserved",

        information["non_advanced"]["soft"][0]["weight"]
        == 6,
    )

    check(
        "Advanced soft weight counted independently",

        summary["total_soft_weight"] == 8,
    )

    completed_cases.append("Mixed relationships")

    # ========================================================
    # CASE 10: NO ADVANCED RELATIONSHIPS
    # ========================================================

    start_case("No advanced relationships")

    spec = make_spec(

        standard_rooms(),

        [

            make_binary_relationship(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),

            make_binary_relationship(
                "connected",
                "living_1",
                "dining_1",
            ),
        ],
    )

    context, records, summary = verify_preparation(

        spec, 0, 0, 2, check
    )

    check(
        "No advanced records returned",

        records == [],
    )

    check(
        "All advanced relationship type counts are zero",

        all(

            count == 0

            for count

            in summary["relationship_type_counts"].values()
        ),
    )

    completed_cases.append("No advanced relationships")

    # ========================================================
    # CASE 11: INVALID SPECIFICATIONS
    # ========================================================

    start_case("Invalid specifications")

    invalid_requirements = [

        (

            "Unknown proximity target",

            make_proximity(
                "near",
                "living_1",
                "unknown",
            ),
        ),

        (

            "Self-referencing proximity",

            make_proximity(
                "near",
                "living_1",
                "living_1",
            ),
        ),

        (

            "Negative proximity distance",

            make_proximity(
                "near",
                "living_1",
                "kitchen_1",
                distance=-5,
            ),
        ),

        (

            "Repeated between targets",

            make_between(
                "pooja_1",
                "living_1",
                "living_1",
            ),
        ),

        (

            "Invalid between axis",

            make_between(
                "pooja_1",
                "living_1",
                "dining_1",
                axis="diagonal",
            ),
        ),

        (

            "Duplicate sequence rooms",

            make_sequence(
                ["living_1", "living_1"],
                "left_to_right",
            ),
        ),

        (

            "Invalid sequence direction",

            make_sequence(
                ["living_1", "dining_1"],
                "diagonal",
            ),
        ),

        (

            "Invalid soft weight",

            make_proximity(
                "near",
                "living_1",
                "dining_1",
                priority="soft",
                weight=11,
            ),
        ),
    ]

    for name, requirement in invalid_requirements:

        spec = make_spec(

            standard_rooms(),

            [requirement],
        )

        check(
            f"Invalid specification rejected: {name}",

            raises_value_error(

                lambda: build_connectivity_geometry_model(

                    spec,

                    config=TEST_CONFIG,
                )
            ),
        )

    completed_cases.append("Invalid specifications")

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== DIVERSE PREPARATION SUMMARY =====")

    print(

        json.dumps(

            {

                "completed_case_groups":
                    len(completed_cases),

                "completed_cases":
                    completed_cases,

                "tests_passed":
                    passed,

                "mathematical_constraints_tested":
                    False,

                "soft_optimization_tested":
                    False,
            },

            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll diverse advanced preparation tests passed!"
    )


if __name__ == "__main__":

    main()


"""
Advanced Relationship Validation Tests
======================================

Stage 4 - Milestone 7 - Step 7.1.2
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    validate_advanced_room_ids,
    prepare_advanced_relationship,
    prepare_solver_inputs_from_raw_spec,
)


ROOM_IDS = [

    "living_1",
    "master_1",
    "kitchen_1",
    "dining_1",
    "bathroom_1",
    "pooja_1",
    "garden_1",
    "parking_1",
]


def proximity(
    kind="near",
    source="kitchen_1",
    target="dining_1",
    priority="hard",
):

    return {

        "type": kind,

        "source": source,

        "target": target,

        "priority": priority,
    }


def between(axis="horizontal"):

    return {

        "type": "between",

        "source": "pooja_1",

        "targets": [
            "living_1",
            "dining_1",
        ],

        "axis": axis,

        "priority": "hard",
    }


def sequence(direction="left_to_right"):

    return {

        "type": "ordered_sequence",

        "rooms": [
            "bathroom_1",
            "pooja_1",
            "kitchen_1",
            "dining_1",
        ],

        "direction": direction,

        "priority": "hard",
    }


def prepare(record):

    return prepare_advanced_relationship(
        record,
        ROOM_IDS,
    )


def raises_value_error(function):

    try:

        function()

    except ValueError:

        return True

    return False


def main():

    print(
        "\n===== ADVANCED RELATIONSHIP VALIDATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. AVAILABLE ROOM IDENTITIES
    # ========================================================

    check(
        "Valid room identities accepted",

        validate_advanced_room_ids(ROOM_IDS)
        == set(ROOM_IDS),
    )

    for invalid_ids in [

        None,
        "living_1",
        {},
        [],
        ["living_1", "living_1"],
        ["living_1", 123],
        [""],
        ["   "],
    ]:

        check(
            f"Invalid room collection rejected: {invalid_ids}",

            raises_value_error(
                lambda: validate_advanced_room_ids(
                    invalid_ids
                )
            ),
        )

    # ========================================================
    # 2. DEFAULT PROXIMITY DISTANCES
    # ========================================================

    near = prepare(proximity("near"))

    far = prepare(proximity("far_from"))

    check(
        "Near category correct",
        near["category"] == "proximity",
    )

    check(
        "Default near distance",
        near["distance"] == 60,
    )

    check(
        "Near maximum operator",
        near["distance_operator"] == "<=",
    )

    check(
        "Near default distance source",
        near["distance_source"] == "default",
    )

    check(
        "Default far distance",
        far["distance"] == 120,
    )

    check(
        "Far minimum operator",
        far["distance_operator"] == ">=",
    )

    check(
        "Far default distance source",
        far["distance_source"] == "default",
    )

    check(
        "Manhattan distance preserved",
        near["distance_metric"] == "manhattan_boundary",
    )

    check(
        "Distance unit is inch",
        near["distance_unit"] == "inch",
    )

    # ========================================================
    # 3. EXPLICIT PROXIMITY DISTANCES
    # ========================================================

    for kind, distance in [

        ("near", 48),

        ("far_from", 96),

        ("near", 0),

        ("far_from", 0),

        ("near", 1),
    ]:

        record = proximity(kind)

        record.update({

            "distance": distance,

            "distance_unit": "inch",
        })

        result = prepare(record)

        check(
            f"{kind}: explicit distance {distance} preserved",

            result["distance"] == distance,
        )

        check(
            f"{kind}: explicit distance source",

            result["distance_source"] == "explicit",
        )

    # ========================================================
    # 4. INVALID PROXIMITY DISTANCES
    # ========================================================

    for distance in [

        -1,
        2.5,
        "60",
        True,
        None,
        float("inf"),
        float("nan"),
    ]:

        record = proximity()

        record.update({

            "distance": distance,

            "distance_unit": "inch",
        })

        check(
            f"Invalid distance rejected: {distance}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    for unit in [

        "ft",
        "m",
        "",
        None,
    ]:

        record = proximity()

        record.update({

            "distance": 60,

            "distance_unit": unit,
        })

        check(
            f"Invalid prepared distance unit: {unit}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    incomplete = proximity()

    incomplete["distance_ft"] = 5.0

    check(
        "Incomplete distance preparation rejected",

        raises_value_error(
            lambda: prepare(incomplete)
        ),
    )

    # ========================================================
    # 5. INVALID ROOM REFERENCES
    # ========================================================

    for source, target in [

        ("unknown", "dining_1"),

        ("kitchen_1", "unknown"),

        ("kitchen_1", "kitchen_1"),

        (None, "dining_1"),

        ("kitchen_1", []),

        ("", "dining_1"),
    ]:

        record = proximity(
            source=source,
            target=target,
        )

        check(
            f"Invalid proximity references: {source}, {target}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    # ========================================================
    # 6. PRIORITY AND WEIGHT VALIDATION
    # ========================================================

    hard = prepare(proximity())

    check(
        "Hard priority preserved",
        hard["priority"] == "hard",
    )

    check(
        "Hard relationship has no weight",
        "weight" not in hard,
    )

    soft_record = proximity(priority="soft")

    soft = prepare(soft_record)

    check(
        "Soft priority preserved",
        soft["priority"] == "soft",
    )

    check(
        "Default soft weight is five",
        soft["weight"] == 5,
    )

    for weight in [1, 5, 8, 10]:

        record = proximity(priority="soft")

        record["weight"] = weight

        check(
            f"Valid soft weight preserved: {weight}",

            prepare(record)["weight"] == weight,
        )

    for weight in [

        0,
        -1,
        11,
        2.5,
        True,
        "5",
        None,
    ]:

        record = proximity(priority="soft")

        record["weight"] = weight

        check(
            f"Invalid soft weight rejected: {weight}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    for priority in [

        "medium",
        "",
        None,
        [],
    ]:

        record = proximity(priority=priority)

        check(
            f"Invalid priority rejected: {priority}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    hard_with_weight = proximity()

    hard_with_weight["weight"] = 5

    check(
        "Hard relationship with weight rejected",

        raises_value_error(
            lambda: prepare(hard_with_weight)
        ),
    )

# ========================================================
# HARD RELATIONSHIP NULL WEIGHT COMPATIBILITY
# ========================================================

    for record in [

        proximity("near"),

        proximity("far_from"),

        between(),

        sequence(),
    ]:

        record["weight"] = None

        original = deepcopy(record)

        result = prepare(record)

        check(
            f"{record['type']}: null hard weight accepted",

            result["priority"] == "hard",
        )

        check(
            f"{record['type']}: null weight removed",

            "weight" not in result,
        )

        check(
            f"{record['type']}: original record unchanged",

            record == original,
        )


    # Actual weight values must still be rejected.

    for weight in [

        0,
        1,
        5,
        10,
        -1,
        True,
        False,
        "5",
    ]:

        record = proximity()

        record["weight"] = weight

        check(
            f"Non-null hard weight rejected: {weight}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )


    # ========================================================
    # 7. BETWEEN RELATIONSHIPS
    # ========================================================

    for axis in [

        "horizontal",

        "vertical",

        "either",
    ]:

        result = prepare(between(axis))

        check(
            f"Between axis preserved: {axis}",

            result["axis"] == axis,
        )

        check(
            f"Between category correct: {axis}",

            result["category"]
            == "intermediate_placement",
        )

        check(
            f"Between targets preserved: {axis}",

            result["targets"]
            == ["living_1", "dining_1"],
        )

    record = between()

    del record["axis"]

    check(
        "Default between axis is either",

        prepare(record)["axis"] == "either",
    )

    result = prepare(between())

    check(
        "Boundary ordering configured",

        result["placement_mode"]
        == "boundary_ordering",
    )

    check(
        "Minimum projection overlap is one inch",

        result["minimum_projection_overlap"] == 1,
    )

    for axis in [

        "diagonal",
        None,
        [],
        "",
    ]:

        check(
            f"Invalid between axis rejected: {axis}",

            raises_value_error(
                lambda: prepare(between(axis))
            ),
        )

    for targets in [

        [],

        ["living_1"],

        ["living_1", "dining_1", "master_1"],

        ["living_1", "living_1"],

        ["pooja_1", "living_1"],

        ["unknown", "living_1"],

        "living_1",

        None,
    ]:

        record = between()

        record["targets"] = targets

        check(
            f"Invalid between targets rejected: {targets}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    # ========================================================
    # 8. ORDERED SEQUENCES
    # ========================================================

    expected_directions = {

        "left_to_right": (
            "horizontal",
            "left_of",
        ),

        "right_to_left": (
            "horizontal",
            "right_of",
        ),

        "front_to_rear": (
            "vertical",
            "in_front_of",
        ),

        "rear_to_front": (
            "vertical",
            "behind",
        ),
    }

    for direction, expected in (
        expected_directions.items()
    ):

        result = prepare(sequence(direction))

        check(
            f"{direction}: axis correct",

            result["axis"] == expected[0],
        )

        check(
            f"{direction}: binary relationship correct",

            result["binary_relationship"] == expected[1],
        )

        check(
            f"{direction}: four rooms preserved",

            result["room_count"] == 4,
        )

        check(
            f"{direction}: three ordered pairs",

            result["pair_count"] == 3,
        )

        check(
            f"{direction}: pair ordering preserved",

            [

                (pair["source"], pair["target"])

                for pair in result["ordered_pairs"]

            ] == [

                ("bathroom_1", "pooja_1"),

                ("pooja_1", "kitchen_1"),

                ("kitchen_1", "dining_1"),
            ],
        )

        check(
            f"{direction}: all binary relationships correct",

            all(

                pair["relationship"] == expected[1]

                for pair in result["ordered_pairs"]
            ),
        )

    two_room_sequence = sequence()

    two_room_sequence["rooms"] = [
        "kitchen_1",
        "dining_1",
    ]

    check(
        "Two-room sequence accepted",

        prepare(two_room_sequence)["pair_count"] == 1,
    )

    for rooms in [

        [],

        ["living_1"],

        ["living_1", "living_1"],

        ["living_1", "unknown"],

        "living_1",

        None,
    ]:

        record = sequence()

        record["rooms"] = rooms

        check(
            f"Invalid sequence rooms rejected: {rooms}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    for direction in [

        "diagonal",

        None,

        [],

        "",
    ]:

        check(
            f"Invalid sequence direction: {direction}",

            raises_value_error(
                lambda: prepare(sequence(direction))
            ),
        )

    # ========================================================
    # 9. REGIONAL SEQUENCES
    # ========================================================

    for location in [

        "front",

        "rear",

        "left",

        "right",

        "center",

        "front_left",

        "front_right",

        "rear_left",

        "rear_right",
    ]:

        record = sequence()

        record["location"] = location

        result = prepare(record)

        check(
            f"Sequence location preserved: {location}",

            result["location"] == location,
        )

        check(
            f"Regional placement required: {location}",

            result["requires_regional_placement"],
        )

    result = prepare(sequence())

    check(
        "Unrestricted sequence needs no regional placement",

        not result["requires_regional_placement"],
    )

    for location in [

        "unknown",

        "north",

        [],

        "",
    ]:

        record = sequence()

        record["location"] = location

        check(
            f"Invalid prepared sequence location: {location}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    # ========================================================
    # 10. INVALID GENERAL RECORDS
    # ========================================================

    for record in [

        None,

        [],

        "near",

        {},

        {"type": "connected"},

        {"type": "unknown"},
    ]:

        check(
            f"Invalid advanced record rejected: {record}",

            raises_value_error(
                lambda: prepare(record)
            ),
        )

    # ========================================================
    # 11. INPUT MUTATION AND SERIALIZATION
    # ========================================================

    for record in [

        proximity(),

        between(),

        sequence(),
    ]:

        original = deepcopy(record)

        result = prepare(record)

        check(
            f"{record['type']}: original input unchanged",

            record == original,
        )

        check(
            f"{record['type']}: JSON serializable",

            isinstance(
                json.dumps(result, allow_nan=False),
                str,
            ),
        )

    original_sequence = sequence()

    result = prepare(original_sequence)

    result["rooms"].append("modified")

    check(
        "Original sequence room list protected",

        "modified" not in original_sequence["rooms"],
    )

    original_between = between()

    result = prepare(original_between)

    result["targets"].append("modified")

    check(
        "Original between target list protected",

        "modified" not in original_between["targets"],
    )

    # ========================================================
    # 12. REAL SOLVER INPUT PREPARATION INTEGRATION
    # ========================================================

    raw_spec = {

        "plot": {

            "width": 50,

            "length": 60,

            "unit": "ft",
        },

        "building": {

            "total_floors": 1,

            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": [

            {
                "id": room_id,
                "type": room_type,
                "size": "medium",
            }

            for room_id, room_type in [

                ("living_1", "LivingRoom"),

                ("master_1", "MasterRoom"),

                ("kitchen_1", "Kitchen"),

                ("dining_1", "DiningRoom"),

                ("bathroom_1", "Bathroom"),

                ("pooja_1", "PoojaRoom"),
            ]
        ],

        "relationships": [

            {
                "type": "near",
                "source": "kitchen_1",
                "target": "dining_1",
                "distance": 4,
                "unit": "ft",
                "priority": "hard",
            },

            {
                "type": "far_from",
                "source": "bathroom_1",
                "target": "kitchen_1",
                "distance": 8,
                "unit": "ft",
                "priority": "soft",
                "weight": 8,
            },

            {
                "type": "near",
                "source": "living_1",
                "target": "master_1",
                "priority": "soft",
            },

            {
                "type": "between",
                "source": "pooja_1",
                "targets": [
                    "living_1",
                    "dining_1",
                ],
                "axis": "horizontal",
                "priority": "hard",
            },

            {
                "type": "ordered_sequence",
                "rooms": [
                    "bathroom_1",
                    "pooja_1",
                    "kitchen_1",
                    "dining_1",
                ],
                "direction": "left_to_right",
                "location": "rear",
                "priority": "hard",
            },
        ],
    }

    original_spec = deepcopy(raw_spec)

    prepared_inputs = (
        prepare_solver_inputs_from_raw_spec(raw_spec)
    )

    available_ids = [

        room["id"]

        for room in prepared_inputs["rooms"]
    ]

    records = (

        prepared_inputs["relationships"]["hard"]

        + prepared_inputs["relationships"]["soft"]
    )
    print("\n===== DEBUG: REAL PREPARED RELATIONSHIPS =====")

    print(
        json.dumps(
            records,
            indent=4,
            allow_nan=False,
        )
    )
    normalized = [

        prepare_advanced_relationship(
            record,
            available_ids,
        )

        for record in records
    ]

    check(
        "All five real prepared relationships accepted",

        len(normalized) == 5,
    )

    explicit_near = next(

        record for record in normalized

        if record["type"] == "near"

        and record["source"] == "kitchen_1"
    )

    explicit_far = next(

        record for record in normalized

        if record["type"] == "far_from"
    )

    default_near = next(

        record for record in normalized

        if record["type"] == "near"

        and record["source"] == "living_1"
    )

    regional_sequence = next(

        record for record in normalized

        if record["type"] == "ordered_sequence"
    )

    check(
        "Real near distance remains 48 inches",

        explicit_near["distance"] == 48,
    )

    check(
        "Real far distance remains 96 inches",

        explicit_far["distance"] == 96,
    )

    check(
        "Real soft weight preserved",

        explicit_far["weight"] == 8,
    )

    check(
        "Real unspecified near uses default distance",

        default_near["distance"] == 60

        and default_near["distance_source"] == "default",
    )

    check(
        "Original rear sequence preserved",

        regional_sequence["location"] == "rear"

        and regional_sequence["pair_count"] == 3,
    )

    check(
        "Original raw specification unchanged",

        raw_spec == original_spec,
    )
    check(
    "All normalized hard relationships have no weight",

    all(
        "weight" not in record

        for record in normalized

        if record["priority"] == "hard"
    ),
)

    check(
        "Original prepared hard relationships retain null weights",

        all(
            "weight" in record
            and record["weight"] is None

            for record in records

            if record["priority"] == "hard"
        ),
    )

    # ========================================================
    # 13. FINAL SUMMARY
    # ========================================================

    print("\n===== PREPARED RELATIONSHIP EXAMPLES =====")

    print(
        json.dumps(
            normalized,
            indent=4,
            allow_nan=False,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll advanced relationship validation tests passed!"
    )


if __name__ == "__main__":

    main()

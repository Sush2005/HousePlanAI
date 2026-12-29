
from copy import deepcopy

from utils.architectural_spec_v2 import (
    prepare_houseplan_inputs_v2,
    SUPPORTED_LEARNED_ROOM_TYPES,
    ARCHITECTURAL_ROOM_TYPES,
    MAX_MODEL_ROOMS,
    VECTOR_DIM,
)


passed_tests = 0
failed_tests = 0


def make_room(room_id, room_type, **properties):

    return {
        "id": room_id,
        "type": room_type,
        **properties,
    }


def make_spec(
    width,
    length,
    rooms,
    relationships=None,
    house_type=None,
    unit="ft",
    facing=None,
):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": unit,
            "facing": facing,
        },

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": house_type,

        "rooms": rooms,

        "relationships": relationships or [],
    }


def check_common_invariants(raw_spec, result):

    complete = result["complete_spec"]

    model = result["model_spec"]

    architectural = result["architectural_spaces"]

    mapping = result["slot_mapping"]

    assert complete["validation"]["success"]

    # Every requested room must be preserved.

    original_ids = {
        room["id"]
        for room in raw_spec["rooms"]
    }

    complete_ids = {
        room["id"]
        for room in complete["rooms"]
    }

    assert original_ids == complete_ids

    # Learned and architectural rooms must
    # form separate groups.

    model_ids = {
        room["id"]
        for room in model["rooms"]
    }

    architectural_ids = {
        room["id"]
        for room in architectural
    }

    assert not (
        model_ids & architectural_ids
    )

    assert (
        model_ids | architectural_ids
    ) == complete_ids

    # Check supported room types.

    assert all(
        room["type"] in SUPPORTED_LEARNED_ROOM_TYPES
        for room in model["rooms"]
    )

    assert all(
        room["type"] in ARCHITECTURAL_ROOM_TYPES
        for room in architectural
    )

    # Check model capacity and mask.

    assert len(model["rooms"]) <= MAX_MODEL_ROOMS

    assert len(mapping["room_mask"]) == MAX_MODEL_ROOMS

    assert sum(mapping["room_mask"]) == len(
        model["rooms"]
    )

    assert mapping["vector_dim"] == VECTOR_DIM

    # Check room identity mapping.

    for slot, room_id in mapping["slot_to_room"].items():

        assert mapping["room_to_slot"][room_id] == slot

        assert model["rooms"][slot]["id"] == room_id

    # Model relationships cannot reference
    # architectural-only rooms.

    for relation in model["relationships"]:

        assert relation["source"] in model_ids

        if "target" in relation:

            assert relation["target"] in model_ids


def run_valid_test(name, spec, custom_check=None):

    global passed_tests, failed_tests

    print(f"\n--- {name} ---")

    try:

        original = deepcopy(spec)

        result = prepare_houseplan_inputs_v2(spec)

        check_common_invariants(spec, result)

        assert original == spec

        if custom_check is not None:

            custom_check(result)

        print("PASS")

        print("Summary:", result["summary"])

        warnings = result["complete_spec"][
            "validation"
        ]["warnings"]

        if warnings:

            print("Warnings:", warnings)

        passed_tests += 1

    except Exception as e:

        print("FAIL:", repr(e))

        failed_tests += 1


def run_invalid_test(name, spec, expected_error):

    global passed_tests, failed_tests

    print(f"\n--- {name} ---")

    try:

        prepare_houseplan_inputs_v2(spec)

    except ValueError as e:

        if expected_error.lower() in str(e).lower():

            print("PASS: Correctly rejected")

            print("Reason:", e)

            passed_tests += 1

        else:

            print("FAIL: Unexpected error:", e)

            failed_tests += 1

    except Exception as e:

        print("FAIL: Unexpected exception:", repr(e))

        failed_tests += 1

    else:

        print("FAIL: Invalid specification accepted")

        failed_tests += 1


print("\n===== DIVERSE SPECIFICATION TESTS =====")


# ============================================================
# TEST 1: COMPACT 1BHK
# ============================================================

spec_1bhk = make_spec(
    20,
    30,
    house_type="1BHK",
    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bathroom_1", "Bathroom"),
    ],
)

run_valid_test(
    "TEST 1: Compact 1BHK",
    spec_1bhk,
)


# ============================================================
# TEST 2: STANDARD 2BHK WITH EXACT DIMENSIONS
# ============================================================

spec_2bhk = make_spec(
    30,
    40,
    house_type="2BHK",
    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room(
            "master_1",
            "MasterRoom",
            dimensions={
                "width": 12,
                "length": 14,
                "mode": "exact",
            },
        ),

        make_room("bedroom_1", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bathroom_1", "Bathroom"),
    ],
)


def check_exact_dimensions(result):

    master = next(
        room
        for room in result["complete_spec"]["rooms"]
        if room["id"] == "master_1"
    )

    assert master["dimensions"]["width"] == 12

    assert master["dimensions"]["length"] == 14

    assert master["dimensions"]["priority"] == "hard"


run_valid_test(
    "TEST 2: Standard 2BHK",
    spec_2bhk,
    check_exact_dimensions,
)


# ============================================================
# TEST 3: 3BHK WITH MULTIPLE ATTACHED BATHROOMS
# ============================================================

spec_3bhk = make_spec(
    40,
    60,
    house_type="3BHK",
    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("bedroom_1", "CommonRoom"),
        make_room("bedroom_2", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "bathroom_2",
            "Bathroom",
            attached_to="bedroom_1",
        ),

        make_room(
            "bathroom_3",
            "Bathroom",
            attached_to="bedroom_2",
        ),

        make_room("dining_1", "DiningRoom"),
    ],
)


def check_attachments(result):

    bathrooms = [
        room
        for room in result["complete_spec"]["rooms"]
        if room["type"] == "Bathroom"
    ]

    assert len(bathrooms) == 3

    assert {
        room["attached_to"]
        for room in bathrooms
    } == {
        "master_1",
        "bedroom_1",
        "bedroom_2",
    }


run_valid_test(
    "TEST 3: Multiple attached bathrooms",
    spec_3bhk,
    check_attachments,
)


# ============================================================
# TEST 4: LARGE 4BHK
# ============================================================

spec_4bhk = make_spec(
    60,
    80,
    house_type="4BHK",
    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("bedroom_1", "CommonRoom"),
        make_room("bedroom_2", "CommonRoom"),
        make_room("bedroom_3", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("storage_1", "Storage"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "bathroom_2",
            "Bathroom",
            attached_to="bedroom_1",
        ),

        make_room(
            "bathroom_3",
            "Bathroom",
            attached_to="bedroom_2",
        ),

        make_room(
            "bathroom_4",
            "Bathroom",
            attached_to="bedroom_3",
        ),

        make_room("parking_1", "Parking"),
        make_room("garden_1", "Garden"),
    ],
)


def check_maximum_capacity(result):

    assert result["summary"]["learned_room_count"] == 12

    assert result["summary"][
        "architectural_space_count"
    ] == 2

    assert result["slot_mapping"]["room_mask"] == [1] * 12


run_valid_test(
    "TEST 4: Large 4BHK at model capacity",
    spec_4bhk,
    check_maximum_capacity,
)


# ============================================================
# TEST 5: CUSTOM REAR ROOM SEQUENCE
# ============================================================

spec_sequence = make_spec(
    50,
    60,
    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("bathroom_1", "Bathroom"),
        make_room("pooja_1", "PoojaRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
    ],
    relationships=[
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
        },
    ],
)


def check_sequence(result):

    relation = result["complete_spec"][
        "relationships"
    ][0]

    assert relation["rooms"] == [
        "bathroom_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    assert relation["direction"] == "left_to_right"

    assert relation["location"] == "rear"

    assert relation["priority"] == "hard"

    assert len(result["deferred_relationships"]) == 1


run_valid_test(
    "TEST 5: Custom rear sequence",
    spec_sequence,
    check_sequence,
)


# ============================================================
# TEST 6: GEOGRAPHIC LOCATIONS
# ============================================================

spec_geographic = deepcopy(spec_2bhk)

spec_geographic["plot"]["facing"] = "east"

spec_geographic["relationships"] = [
    {
        "type": "located_in",
        "source": "kitchen_1",
        "location": "northeast",
    },
    {
        "type": "located_in",
        "source": "master_1",
        "location": "southwest",
    },
]


def check_geographic(result):

    relations = result["complete_spec"][
        "relationships"
    ]

    assert relations[0]["location"] == "front_right"

    assert relations[1]["location"] == "rear_left"


run_valid_test(
    "TEST 6: Geographic directions",
    spec_geographic,
    check_geographic,
)


# ============================================================
# TEST 7: MULTIPLE GARDENS
# ============================================================

spec_gardens = deepcopy(spec_2bhk)

spec_gardens["plot"]["width"] = 40

spec_gardens["plot"]["length"] = 60

spec_gardens["rooms"].extend([
    make_room(
        "garden_front",
        "Garden",
        attached_to="living_1",
        area={
            "value": 100,
            "unit": "sqft",
            "mode": "minimum",
        },
    ),

    make_room(
        "garden_rear",
        "Garden",
        attached_to="master_1",
    ),

    make_room("parking_1", "Parking"),
    make_room("pooja_1", "PoojaRoom"),
])

spec_gardens["relationships"] = [
    {
        "type": "located_in",
        "source": "garden_front",
        "location": "front",
    },
    {
        "type": "located_in",
        "source": "garden_rear",
        "location": "rear",
    },
]


def check_gardens(result):

    gardens = [
        room
        for room in result["architectural_spaces"]
        if room["type"] == "Garden"
    ]

    assert len(gardens) == 2

    assert {
        room["attached_to"]
        for room in gardens
    } == {
        "living_1",
        "master_1",
    }

    assert result["summary"][
        "architectural_space_count"
    ] == 4


run_valid_test(
    "TEST 7: Multiple gardens",
    spec_gardens,
    check_gardens,
)


# ============================================================
# TEST 8: METRIC MEASUREMENTS
# ============================================================

spec_metric = make_spec(
    10,
    15,
    unit="m",
    house_type="1BHK",
    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room(
            "master_1",
            "MasterRoom",
            dimensions={
                "width": 3,
                "length": 4,
                "mode": "exact",
            },
        ),

        make_room("kitchen_1", "Kitchen"),
        make_room("bathroom_1", "Bathroom"),
    ],
)


def check_metric(result):

    complete = result["complete_spec"]

    assert complete["plot"]["unit"] == "ft"

    assert abs(
        complete["plot"]["width"] - 32.8084
    ) < 0.001

    master = next(
        room
        for room in complete["rooms"]
        if room["id"] == "master_1"
    )

    assert abs(
        master["dimensions"]["width"] - 9.84252
    ) < 0.001

    assert abs(
        master["dimensions"]["length"] - 13.12336
    ) < 0.001


run_valid_test(
    "TEST 8: Metric measurements",
    spec_metric,
    check_metric,
)


# ============================================================
# TEST 9: BETWEEN RELATIONSHIP
# ============================================================

spec_between = deepcopy(spec_2bhk)

spec_between["rooms"].append(
    make_room("dining_1", "DiningRoom")
)

spec_between["relationships"] = [
    {
        "type": "between",
        "source": "dining_1",
        "targets": [
            "kitchen_1",
            "living_1",
        ],
        "axis": "horizontal",
    },
]


def check_between(result):

    relation = result["complete_spec"][
        "relationships"
    ][0]

    assert relation["type"] == "between"

    assert relation["axis"] == "horizontal"

    assert relation["targets"] == [
        "kitchen_1",
        "living_1",
    ]


run_valid_test(
    "TEST 9: Between relationship",
    spec_between,
    check_between,
)


# ============================================================
# TEST 10: HARD AND SOFT CONSTRAINTS
# ============================================================

spec_preferences = deepcopy(spec_2bhk)

spec_preferences["rooms"][0]["dimensions"] = {
    "width": 16,
    "length": 18,
    "mode": "preferred",
    "weight": 8,
}

spec_preferences["relationships"] = [
    {
        "type": "located_in",
        "source": "kitchen_1",
        "location": "right",
        "priority": "hard",
    },
    {
        "type": "near",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "soft",
        "weight": 6,
    },
]


def check_preferences(result):

    complete = result["complete_spec"]

    validation = complete["validation"]

    assert validation["hard_relationship_count"] == 1

    assert validation["soft_relationship_count"] == 1

    living = next(
        room
        for room in complete["rooms"]
        if room["id"] == "living_1"
    )

    assert living["dimensions"]["priority"] == "soft"

    assert living["dimensions"]["weight"] == 8


run_valid_test(
    "TEST 10: Hard and soft constraints",
    spec_preferences,
    check_preferences,
)


# ============================================================
# TEST 11: CONTRADICTORY DIRECTIONS
# ============================================================

invalid_direction = deepcopy(spec_2bhk)

invalid_direction["relationships"] = [
    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
    },
    {
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
    },
]

run_invalid_test(
    "TEST 11: Contradictory directions",
    invalid_direction,
    "Conflicting horizontal relationships",
)


# ============================================================
# TEST 12: INSUFFICIENT PLOT AREA
# ============================================================

invalid_area = deepcopy(spec_1bhk)

invalid_area["rooms"][0]["area"] = {
    "value": 400,
    "unit": "sqft",
    "mode": "minimum",
}

invalid_area["rooms"][1]["area"] = {
    "value": 300,
    "unit": "sqft",
    "mode": "minimum",
}

run_invalid_test(
    "TEST 12: Insufficient plot area",
    invalid_area,
    "exceeds plot area",
)


# ============================================================
# TEST 13: EXCESSIVE MODEL ROOM COUNT
# ============================================================

invalid_capacity = deepcopy(spec_4bhk)

invalid_capacity["rooms"].append(
    make_room("storage_2", "Storage")
)

run_invalid_test(
    "TEST 13: Excessive room count",
    invalid_capacity,
    "maximum of 12 learned rooms",
)


# ============================================================
# TEST 14: MULTI-STOREY HOUSE
# ============================================================

invalid_floors = deepcopy(spec_2bhk)

invalid_floors["building"]["total_floors"] = 2

run_invalid_test(
    "TEST 14: Multi-storey house",
    invalid_floors,
    "only single-storey houses are supported",
)


# ============================================================
# TEST 15: RESTRICTED BALCONY
# ============================================================

invalid_balcony = deepcopy(spec_2bhk)

invalid_balcony["rooms"].append(
    make_room("balcony_1", "Balcony")
)

run_invalid_test(
    "TEST 15: Ground-floor balcony",
    invalid_balcony,
    "not supported in ground-floor generation",
)


# ============================================================
# FINAL TEST REPORT
# ============================================================

total_tests = passed_tests + failed_tests

success_rate = (
    passed_tests / total_tests * 100
    if total_tests > 0
    else 0
)

print("\n" + "=" * 55)

print("DIVERSE SPECIFICATION TEST REPORT")

print("=" * 55)

print("Total tests :", total_tests)

print("Passed      :", passed_tests)

print("Failed      :", failed_tests)

print(f"Success rate: {success_rate:.2f}%")

print("=" * 55)

if failed_tests == 0:

    print(
        "\nAll diverse specification tests passed!"
    )

    print(
        "Stage 2 specification testing completed."
    )

else:

    raise AssertionError(
        f"{failed_tests} diverse specification tests failed."
    )

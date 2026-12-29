
import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    prepare_solver_inputs_from_raw_spec,
)


# ==========================================
# 1. Test utilities
# ==========================================

def make_room(room_id, room_type, **kwargs):

    return {
        "id": room_id,
        "type": room_type,
        **kwargs,
    }


def make_spec(
    width,
    length,
    rooms,
    house_type=None,
    relationships=None,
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

        "house_type": house_type,

        "rooms": rooms,

        "relationships": relationships or [],
    }


def get_room(prepared, room_id):

    return next(
        room
        for room in prepared["rooms"]
        if room["id"] == room_id
    )


def get_relationship(prepared, relationship_type):

    relationships = (
        prepared["relationships"]["hard"]
        + prepared["relationships"]["soft"]
    )

    return next(
        relationship
        for relationship in relationships
        if relationship["type"] == relationship_type
    )


# ==========================================
# 2. Common validation for accepted specs
# ==========================================

def validate_prepared_input(prepared, raw_spec):

    plot = prepared["plot"]

    rooms = prepared["rooms"]

    assert prepared["schema_version"] == "2.0"

    assert prepared["unit"] == "inch"

    assert plot["width"] > 0

    assert plot["length"] > 0

    assert plot["area"] == (
        plot["width"] * plot["length"]
    )

    assert len(rooms) == len(raw_spec["rooms"])

    assert len(rooms) == prepared["summary"]["total_rooms"]

    room_ids = {
        room["id"]
        for room in rooms
    }

    assert len(room_ids) == len(rooms)

    assert room_ids == {
        room["id"]
        for room in raw_spec["rooms"]
    }

    learned = set(prepared["learned_room_ids"])

    architectural = set(
        prepared["architectural_room_ids"]
    )

    assert learned.isdisjoint(architectural)

    assert learned | architectural == room_ids

    assert len(learned) <= 12

    for room in rooms:

        bounds = room["bounds"]

        assert (
            1
            <= bounds["min_width"]
            <= bounds["max_width"]
            <= plot["width"]
        )

        assert (
            1
            <= bounds["min_length"]
            <= bounds["max_length"]
            <= plot["length"]
        )

        assert (
            1
            <= bounds["min_area"]
            <= bounds["max_area"]
            <= plot["area"]
        )

        assert (
            bounds["min_width"]
            <= bounds["preferred_width"]
            <= bounds["max_width"]
        )

        assert (
            bounds["min_length"]
            <= bounds["preferred_length"]
            <= bounds["max_length"]
        )

        assert (
            bounds["min_area"]
            <= bounds["preferred_area"]
            <= bounds["max_area"]
        )

    for attachment in prepared["attachments"]:

        assert attachment["source"] in room_ids

        assert attachment["target"] in room_ids

        assert attachment["source"] != attachment["target"]

        assert attachment["requires_shared_boundary"]

    for priority in ("hard", "soft"):

        for relationship in prepared["relationships"][priority]:

            assert relationship["priority"] == priority

            for key in ("source", "target"):

                if key in relationship:

                    assert relationship[key] in room_ids

            for key in ("targets", "rooms"):

                for room_id in relationship.get(key, []):

                    assert room_id in room_ids

    assert (
        prepared["area_summary"]["total_min_area"]
        <= plot["area"]
    )

    # Ensure JSON compatibility.

    assert json.loads(
        json.dumps(prepared)
    ) == prepared


# ==========================================
# 3. Common room collections
# ==========================================

def basic_1bhk_rooms():

    return [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bathroom_1", "Bathroom"),
    ]


def basic_2bhk_rooms():

    return basic_1bhk_rooms() + [
        make_room("common_1", "CommonRoom"),
    ]


# ==========================================
# 4. Diverse architectural specifications
# ==========================================

# Test 1: Compact 1BHK

compact_1bhk = make_spec(
    20,
    30,
    basic_1bhk_rooms(),
    house_type="1BHK",
)


# Test 2: Standard 2BHK

standard_2bhk = make_spec(
    30,
    40,
    basic_2bhk_rooms() + [
        make_room("dining_1", "DiningRoom"),
    ],
    house_type="2BHK",
)


# Test 3: Multiple attached bathrooms

multiple_attachments = make_spec(
    40,
    60,
    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("common_2", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "bathroom_2",
            "Bathroom",
            attached_to="common_1",
        ),

        make_room(
            "bathroom_3",
            "Bathroom",
            attached_to="common_2",
        ),

        make_room("dining_1", "DiningRoom"),
        make_room("parking_1", "Parking"),
    ],
    house_type="3BHK",
)


# Test 4: Maximum learned room capacity

large_4bhk = make_spec(
    60,
    80,
    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("common_2", "CommonRoom"),
        make_room("common_3", "CommonRoom"),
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
            attached_to="common_1",
        ),

        make_room(
            "bathroom_3",
            "Bathroom",
            attached_to="common_2",
        ),

        make_room("bathroom_4", "Bathroom"),

        make_room("parking_1", "Parking"),
        make_room("garden_1", "Garden"),
        make_room("pooja_1", "PoojaRoom"),
    ],
    house_type="4BHK",
)


# Test 5: Multiple gardens

multiple_gardens = make_spec(
    35,
    50,
    basic_2bhk_rooms() + [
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

        make_room("storage_1", "Storage"),
    ],
    relationships=[
        {
            "type": "located_in",
            "source": "garden_1",
            "location": "front",
        },
        {
            "type": "located_in",
            "source": "garden_2",
            "location": "rear",
        },
    ],
)


# Test 6: Metric plot

metric_house = make_spec(
    12,
    18,
    basic_2bhk_rooms(),
    house_type="2BHK",
    unit="m",
)


# Test 7: Geographic directions

geographic_house = make_spec(
    40,
    60,
    basic_2bhk_rooms(),
    house_type="2BHK",
    facing="east",
    relationships=[
        {
            "type": "located_in",
            "source": "kitchen_1",
            "location": "northeast",
        },
    ],
)


# Test 8: Ordered rear service rooms

ordered_house = make_spec(
    40,
    60,
    basic_2bhk_rooms() + [
        make_room("pooja_1", "PoojaRoom"),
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


# Test 9: Between relationship

between_house = make_spec(
    40,
    60,
    basic_2bhk_rooms() + [
        make_room("dining_1", "DiningRoom"),
    ],
    relationships=[
        {
            "type": "between",

            "source": "dining_1",

            "targets": [
                "living_1",
                "kitchen_1",
            ],

            "axis": "horizontal",
        },
    ],
)


# Test 10: Hard and soft constraints

mixed_constraints = make_spec(
    40,
    60,
    basic_2bhk_rooms(),
    relationships=[
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "hard",
        },
        {
            "type": "near",
            "source": "kitchen_1",
            "target": "living_1",
            "distance": 5,
            "unit": "ft",
            "priority": "soft",
            "weight": 8,
        },
        {
            "type": "far_from",
            "source": "bathroom_1",
            "target": "kitchen_1",
            "distance": 6,
            "unit": "ft",
            "priority": "soft",
            "weight": 6,
        },
    ],
)


# Test 11: User overrides physical preferences

explicit_override = deepcopy(compact_1bhk)

explicit_override["rooms"][1]["dimensions"] = {
    "width": 8,
    "length": 10,
    "unit": "ft",
    "mode": "exact",
}


# Test 12: Contradictory directions

contradictory_house = deepcopy(standard_2bhk)

contradictory_house["relationships"] = [
    {
        "type": "left_of",
        "source": "kitchen_1",
        "target": "living_1",
    },
    {
        "type": "left_of",
        "source": "living_1",
        "target": "kitchen_1",
    },
]


# Test 13: Insufficient plot area

insufficient_plot = make_spec(
    10,
    10,
    [
        make_room(
            "living_1",
            "LivingRoom",
            area={
                "value": 70,
                "unit": "sqft",
                "mode": "minimum",
            },
        ),
        make_room(
            "master_1",
            "MasterRoom",
            area={
                "value": 60,
                "unit": "sqft",
                "mode": "minimum",
            },
        ),
        make_room("kitchen_1", "Kitchen"),
        make_room("bathroom_1", "Bathroom"),
    ],
    house_type="1BHK",
)


# Test 14: Unsupported balcony

balcony_house = deepcopy(compact_1bhk)

balcony_house["rooms"].append(
    make_room("balcony_1", "Balcony")
)


# Test 15: Unsupported multistorey building

multistorey_house = deepcopy(standard_2bhk)

multistorey_house["building"]["total_floors"] = 2


# ==========================================
# 5. Scenario-specific validation
# ==========================================

def validate_1bhk(prepared):

    assert prepared["summary"]["learned_rooms"] == 4


def validate_2bhk(prepared):

    assert prepared["summary"]["learned_rooms"] == 6


def validate_multiple_attachments(prepared):

    assert prepared["summary"]["attachments"] == 3

    assert {
        attachment["target"]
        for attachment in prepared["attachments"]
    } == {
        "master_1",
        "common_1",
        "common_2",
    }


def validate_large_house(prepared):

    assert prepared["summary"]["learned_rooms"] == 12

    assert prepared["summary"]["total_rooms"] == 15

    assert prepared["summary"]["architectural_spaces"] == 3

    assert prepared["complete_spec"]["validation"]["warnings"]


def validate_multiple_gardens(prepared):

    gardens = [
        room
        for room in prepared["rooms"]
        if room["type"] == "Garden"
    ]

    assert len(gardens) == 2

    assert all(
        room["is_outdoor_space"]
        for room in gardens
    )

    assert prepared["summary"]["attachments"] == 2


def validate_metric(prepared):

    # Plot boundaries are rounded down
    # to representable whole inches.

    assert prepared["plot"]["width"] == 472

    assert prepared["plot"]["length"] == 708


def validate_geographic(prepared):

    relationship = get_relationship(
        prepared,
        "located_in",
    )

    assert relationship["location"] == "front_right"


def validate_ordered(prepared):

    relationship = get_relationship(
        prepared,
        "ordered_sequence",
    )

    assert relationship["rooms"] == [
        "bathroom_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    assert relationship["direction"] == "left_to_right"

    assert relationship["location"] == "rear"


def validate_between(prepared):

    relationship = get_relationship(
        prepared,
        "between",
    )

    assert relationship["source"] == "dining_1"

    assert relationship["targets"] == [
        "living_1",
        "kitchen_1",
    ]

    assert relationship["axis"] == "horizontal"


def validate_mixed_constraints(prepared):

    assert len(
        prepared["relationships"]["hard"]
    ) == 1

    assert len(
        prepared["relationships"]["soft"]
    ) == 2

    near = get_relationship(prepared, "near")

    far = get_relationship(prepared, "far_from")

    assert near["distance"] == 60

    assert near["weight"] == 8

    assert far["distance"] == 72

    assert far["weight"] == 6


def validate_override(prepared):

    master = get_room(
        prepared,
        "master_1",
    )["bounds"]

    assert master["min_width"] == 96

    assert master["max_width"] == 96

    assert master["min_length"] == 120

    assert master["max_length"] == 120


# ==========================================
# 6. Test case registration
# ==========================================

VALID_CASES = [
    ("Compact 1BHK", compact_1bhk, validate_1bhk),

    ("Standard 2BHK", standard_2bhk, validate_2bhk),

    (
        "Multiple attached bathrooms",
        multiple_attachments,
        validate_multiple_attachments,
    ),

    ("Large 4BHK", large_4bhk, validate_large_house),

    (
        "Multiple gardens",
        multiple_gardens,
        validate_multiple_gardens,
    ),

    ("Metric plot", metric_house, validate_metric),

    (
        "Geographic placement",
        geographic_house,
        validate_geographic,
    ),

    (
        "Ordered sequence",
        ordered_house,
        validate_ordered,
    ),

    (
        "Between relationship",
        between_house,
        validate_between,
    ),

    (
        "Mixed hard and soft constraints",
        mixed_constraints,
        validate_mixed_constraints,
    ),

    (
        "Explicit user override",
        explicit_override,
        validate_override,
    ),
]


INVALID_CASES = [
    (
        "Contradictory directions",
        contradictory_house,
    ),
    (
        "Insufficient plot area",
        insufficient_plot,
    ),
    (
        "Unsupported balcony",
        balcony_house,
    ),
    (
        "Unsupported multistorey building",
        multistorey_house,
    ),
]


# ==========================================
# 7. Test runner
# ==========================================

def run_test_suite():

    passed = 0

    failed = 0

    total = len(VALID_CASES) + len(INVALID_CASES)

    print("\n===== DIVERSE SOLVER INPUT TESTS =====")

    for index, case in enumerate(VALID_CASES, 1):

        name, raw_spec, validator = case

        original = deepcopy(raw_spec)

        try:

            prepared = prepare_solver_inputs_from_raw_spec(
                raw_spec
            )

            validate_prepared_input(
                prepared,
                raw_spec,
            )

            validator(prepared)

            assert raw_spec == original

            passed += 1

            print(f"\nTest {index}: {name} - PASS")

            print(
                "  Rooms:",
                prepared["summary"]["total_rooms"],
            )

            print(
                "  Attachments:",
                prepared["summary"]["attachments"],
            )

            print(
                "  Preferred utilization:",
                f"{prepared['area_summary']['preferred_utilization_percent']:.2f}%",
            )

        except Exception as error:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print(
                "  Error:",
                type(error).__name__,
                str(error),
            )

    for index, case in enumerate(
        INVALID_CASES,
        len(VALID_CASES) + 1,
    ):

        name, raw_spec = case

        try:

            prepare_solver_inputs_from_raw_spec(
                raw_spec
            )

        except ValueError as error:

            passed += 1

            print(f"\nTest {index}: {name} - PASS")

            print("  Correctly rejected:", error)

        except Exception as error:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print(
                "  Unexpected error:",
                type(error).__name__,
                str(error),
            )

        else:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print("  Invalid specification accepted.")

    print("\n===== FINAL TEST SUMMARY =====")

    print("Total tests:", total)

    print("Passed:", passed)

    print("Failed:", failed)

    print(
        f"Success rate: {passed / total * 100:.2f}%"
    )

    if failed:

        raise SystemExit(1)

    print("\nAll diverse solver input tests passed!")


if __name__ == "__main__":

    run_test_suite()

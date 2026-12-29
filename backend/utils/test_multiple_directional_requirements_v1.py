
"""
Multiple Simultaneous Directional Requirements
==============================================

Stage 4 - Milestone 5 - Step 5.9.1
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    safely_solve_directional_geometry,
    extract_solved_directional_geometry,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_room(room_id, room_type, size="medium"):

    return {
        "id": room_id,
        "type": room_type,
        "size": size,
    }


def make_relationship(
    relationship_type,
    source,
    target=None,
    location=None,
):

    relationship = {
        "type": relationship_type,
        "source": source,
        "priority": "hard",
    }

    if target is not None:

        relationship["target"] = target

    if location is not None:

        relationship["location"] = location

    return relationship


def make_spec(
    width,
    length,
    rooms,
    relationships,
):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": "ft",
        },

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": rooms,

        "relationships": relationships,
    }


# ============================================================
# 2. COMMON ROOM CONFIGURATION
# ============================================================

BASE_ROOMS = [
    make_room("living_1", "LivingRoom"),
    make_room("master_1", "MasterRoom"),
    make_room("common_1", "CommonRoom"),
    make_room("kitchen_1", "Kitchen"),
    make_room("dining_1", "DiningRoom"),
    make_room("bathroom_1", "Bathroom"),
]


# ============================================================
# 3. COMPREHENSIVE 2BHK
# ============================================================

comprehensive_2bhk = make_spec(
    50,
    60,

    deepcopy(BASE_ROOMS),

    [
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "master_1",
            location="right",
        ),

        make_relationship(
            "located_in",
            "common_1",
            location="left",
        ),

        make_relationship(
            "behind",
            "kitchen_1",
            "living_1",
        ),

        make_relationship(
            "right_of",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "behind",
            "bathroom_1",
            "master_1",
        ),
    ],
)


# ============================================================
# 4. REAR SERVICE ARRANGEMENT
# ============================================================

rear_service_arrangement = make_spec(
    60,
    70,

    deepcopy(BASE_ROOMS) + [
        make_room("pooja_1", "PoojaRoom"),
    ],

    [
        make_relationship(
            "left_of",
            "bathroom_1",
            "pooja_1",
        ),

        make_relationship(
            "left_of",
            "pooja_1",
            "kitchen_1",
        ),

        make_relationship(
            "left_of",
            "kitchen_1",
            "dining_1",
        ),

        make_relationship(
            "located_in",
            "bathroom_1",
            location="rear",
        ),

        make_relationship(
            "located_in",
            "pooja_1",
            location="rear",
        ),

        make_relationship(
            "located_in",
            "kitchen_1",
            location="rear",
        ),

        make_relationship(
            "located_in",
            "dining_1",
            location="rear",
        ),
    ],
)


# ============================================================
# 5. BEDROOM ARRANGEMENT
# ============================================================

bedroom_arrangement = make_spec(
    60,
    70,

    deepcopy(BASE_ROOMS) + [
        make_room("common_2", "CommonRoom"),
    ],

    [
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "left_of",
            "common_1",
            "living_1",
        ),

        make_relationship(
            "left_of",
            "common_2",
            "living_1",
        ),

        make_relationship(
            "behind",
            "common_2",
            "common_1",
        ),

        make_relationship(
            "right_of",
            "master_1",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "master_1",
            location="right",
        ),

        make_relationship(
            "located_in",
            "common_1",
            location="front_left",
        ),

        make_relationship(
            "located_in",
            "common_2",
            location="rear_left",
        ),
    ],
)


# ============================================================
# 6. OUTDOOR ARRANGEMENT
# ============================================================

outdoor_arrangement = make_spec(
    60,
    80,

    deepcopy(BASE_ROOMS) + [
        make_room("parking_1", "Parking"),
        make_room("garden_1", "Garden"),
    ],

    [
        make_relationship(
            "located_in",
            "parking_1",
            location="front",
        ),

        make_relationship(
            "located_in",
            "garden_1",
            location="rear",
        ),

        make_relationship(
            "in_front_of",
            "parking_1",
            "living_1",
        ),

        make_relationship(
            "behind",
            "garden_1",
            "living_1",
        ),

        make_relationship(
            "central",
            "living_1",
        ),
    ],
)


# ============================================================
# 7. COMPLEX COMBINED ARRANGEMENT
# ============================================================

complex_arrangement = make_spec(
    70,
    90,

    deepcopy(BASE_ROOMS) + [
        make_room("common_2", "CommonRoom"),
        make_room("pooja_1", "PoojaRoom"),
        make_room("parking_1", "Parking"),
        make_room("garden_1", "Garden"),
    ],

    [
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "left_of",
            "common_1",
            "living_1",
        ),

        make_relationship(
            "left_of",
            "common_2",
            "living_1",
        ),

        make_relationship(
            "behind",
            "common_2",
            "common_1",
        ),

        make_relationship(
            "right_of",
            "master_1",
            "living_1",
        ),

        make_relationship(
            "behind",
            "kitchen_1",
            "living_1",
        ),

        make_relationship(
            "right_of",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "left_of",
            "pooja_1",
            "kitchen_1",
        ),

        make_relationship(
            "located_in",
            "parking_1",
            location="front",
        ),

        make_relationship(
            "located_in",
            "garden_1",
            location="rear",
        ),

        make_relationship(
            "in_front_of",
            "parking_1",
            "living_1",
        ),

        make_relationship(
            "behind",
            "garden_1",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "master_1",
            location="right",
        ),
    ],
)


# ============================================================
# 8. TEST CONFIGURATIONS
# ============================================================

TEST_CASES = [
    (
        "Comprehensive 2BHK",
        comprehensive_2bhk,
    ),

    (
        "Rear service arrangement",
        rear_service_arrangement,
    ),

    (
        "Bedroom arrangement",
        bedroom_arrangement,
    ),

    (
        "Outdoor arrangement",
        outdoor_arrangement,
    ),

    (
        "Complex combined arrangement",
        complex_arrangement,
    ),
]


# ============================================================
# 9. INDEPENDENT RELATIONSHIP CHECKING
# ============================================================

def check_relationship(
    relationship,
    rectangles,
    building,
    plot,
    outdoor_room_ids,
):

    source_id = relationship["source"]

    source = rectangles[source_id]

    relationship_type = relationship["type"]

    sx = source["x"]
    sy = source["y"]

    sw = source["width"]
    sl = source["length"]

    center_x2 = 2 * sx + sw
    center_y2 = 2 * sy + sl

    if relationship_type in {
        "left_of",
        "right_of",
        "behind",
        "in_front_of",
    }:

        target = rectangles[
            relationship["target"]
        ]

        tx = target["x"]
        ty = target["y"]

        tw = target["width"]
        tl = target["length"]

        if relationship_type == "left_of":

            return sx + sw <= tx

        if relationship_type == "right_of":

            return sx >= tx + tw

        if relationship_type == "behind":

            return sy + sl <= ty

        return sy >= ty + tl

    if relationship_type == "central":

        if source_id in outdoor_room_ids:

            reference = {
                "x": 0,
                "y": 0,
                "width": plot["width"],
                "length": plot["length"],
            }

        else:

            reference = building

        relative_x2 = (
            center_x2 - 2 * reference["x"]
        )

        relative_y2 = (
            center_y2 - 2 * reference["y"]
        )

        return (
            2 * reference["width"]
            <= 3 * relative_x2
            <= 4 * reference["width"]

            and

            2 * reference["length"]
            <= 3 * relative_y2
            <= 4 * reference["length"]
        )

    if relationship_type == "located_in":

        location = relationship["location"]

        horizontal = {
            "left": (
                3 * center_x2
                <= 2 * plot["width"]
            ),

            "right": (
                3 * center_x2
                >= 4 * plot["width"]
            ),
        }

        vertical = {
            "rear": (
                3 * center_y2
                <= 2 * plot["length"]
            ),

            "front": (
                3 * center_y2
                >= 4 * plot["length"]
            ),
        }

        if location in horizontal:

            return horizontal[location]

        if location in vertical:

            return vertical[location]

        if location == "center":

            return (
                2 * plot["width"]
                <= 3 * center_x2
                <= 4 * plot["width"]

                and

                2 * plot["length"]
                <= 3 * center_y2
                <= 4 * plot["length"]
            )

        if location in {
            "front_left",
            "front_right",
            "rear_left",
            "rear_right",
        }:

            vertical_region, horizontal_region = (
                location.split("_")
            )

            return (
                horizontal[horizontal_region]
                and vertical[vertical_region]
            )

    raise ValueError(
        f"Unsupported test relationship: "
        f"{relationship}"
    )


# ============================================================
# 10. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== MULTIPLE DIRECTIONAL "
        "REQUIREMENTS TESTS ====="
    )

    passed = 0

    total_rooms = 0

    total_relationships = 0

    total_violations = 0

    summaries = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )

    for name, raw_spec in TEST_CASES:

        print(f"\n--- {name} ---")

        specification = deepcopy(raw_spec)

        original = deepcopy(specification)

        execution = (
            safely_solve_directional_geometry(
                specification,
                config=TEST_CONFIG,
            )
        )

        result = execution["result"]

        check(
            "Safe execution successful",
            result["success"],
        )

        check(
            "Application status SUCCESS",
            result["application_status"]
            == "SUCCESS",
        )

        check(
            "Valid CP-SAT status",
            result["solver_status"]
            in ("OPTIMAL", "FEASIBLE"),
        )

        check(
            "Geometry verified",
            result["geometry_verified"],
        )

        check(
            "All hard relationships verified",
            result[
                "all_hard_relationships_verified"
            ],
        )

        check(
            "All mandatory requirements verified",
            result[
                "all_mandatory_requirements_verified"
            ],
        )

        context = execution["context"]

        solver = execution["solver"]

        geometry = (
            extract_solved_directional_geometry(
                context,
                solver,
            )
        )

        rectangles = geometry["rectangles"]

        building = geometry["building"]

        plot = context["plot"]

        outdoor_room_ids = set(
            context["spatial_zones"][
                "outdoor_room_ids"
            ]
        )

        check(
            "All requested rooms generated",
            set(rectangles) == {
                room["id"]
                for room in specification["rooms"]
            },
        )

        violations = []

        for relationship in specification[
            "relationships"
        ]:

            satisfied = check_relationship(
                relationship,
                rectangles,
                building,
                plot,
                outdoor_room_ids,
            )

            if not satisfied:

                violations.append(
                    relationship
                )

        check(
            "Independent relationship checks",
            not violations,
        )

        check(
            "Zero reported hard violations",
            result["execution_result"][
                "verification"
            ]["hard_violation_count"] == 0,
        )

        check(
            "Raw specification preserved",
            specification == original,
        )

        room_count = len(
            specification["rooms"]
        )

        relationship_count = len(
            specification["relationships"]
        )

        total_rooms += room_count

        total_relationships += (
            relationship_count
        )

        total_violations += len(
            violations
        )

        summaries.append({
            "configuration": name,

            "solver_status": result[
                "solver_status"
            ],

            "rooms": room_count,

            "hard_relationships":
                relationship_count,

            "independent_violations":
                len(violations),

            "success": result["success"],
        })

    # ========================================================
    # FINAL COVERAGE
    # ========================================================

    check(
        "All five configurations executed",
        len(summaries) == 5,
    )

    check(
        "Total room accounting",
        total_rooms == 38,
    )

    check(
        "Total relationship accounting",
        total_relationships == 39,
    )

    check(
        "Zero combined relationship violations",
        total_violations == 0,
    )

    check(
        "All configurations successful",
        all(
            summary["success"]
            for summary in summaries
        ),
    )

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summaries)
        ) == summaries,
    )

    print(
        "\n===== CONFIGURATION SUMMARY ====="
    )

    print(
        json.dumps(
            summaries,
            indent=4,
        )
    )

    print(
        "\n===== COMBINED TEST SUMMARY ====="
    )

    print("Configurations:", len(summaries))

    print("Room instances:", total_rooms)

    print(
        "Hard directional relationships:",
        total_relationships,
    )

    print(
        "Independent violations:",
        total_violations,
    )

    print("Tests passed:", passed)

    print(
        "\nAll multiple directional "
        "requirement tests passed!"
    )


if __name__ == "__main__":

    main()

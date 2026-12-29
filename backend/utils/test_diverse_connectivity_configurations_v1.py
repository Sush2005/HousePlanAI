
"""
Diverse Residential Connectivity Configuration Tests
===================================================

Stage 4 - Milestone 6 - Step 6.10.1
"""

import json
import math

from copy import deepcopy
from pathlib import Path
from itertools import combinations

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
)

from utils.test_connectivity_end_to_end_v1 import (
    get_exported_rooms,
    get_rectangle,
    calculate_overlap,
    rectangle_contains,
    calculate_independent_shared_boundaries,
    verify_exported_contact,
    verify_exported_perimeter_contact,
    assert_json_compatible,
)


TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


# ============================================================
# 1. ARCHITECTURAL SPECIFICATION HELPERS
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


def make_relationship(
    relationship_type,
    source,
    target,
    priority="hard",
    weight=5,
):

    relationship = {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if priority == "soft":

        relationship["weight"] = weight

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
# 2. COMPACT 1BHK
# ============================================================

compact_1bhk = make_spec(
    25,
    40,

    rooms=[
        make_room(
            "living_1",
            "LivingRoom",
            "small",
        ),

        make_room(
            "master_1",
            "MasterRoom",
            "small",
        ),

        make_room(
            "kitchen_1",
            "Kitchen",
            "small",
        ),

        make_room(
            "bathroom_1",
            "Bathroom",
            "small",
            attached_to="master_1",
        ),
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "kitchen_1",
        ),
    ],
)


# ============================================================
# 3. STANDARD 2BHK
# ============================================================

standard_2bhk = make_spec(
    35,
    50,

    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room("master_1", "MasterRoom"),

        make_room("common_1", "CommonRoom"),

        make_room("kitchen_1", "Kitchen"),

        make_room("dining_1", "DiningRoom"),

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
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "dining_1",
        ),

        make_relationship(
            "adjacent_to",
            "kitchen_1",
            "dining_1",
        ),

        make_relationship(
            "access",
            "dining_1",
            "kitchen_1",
        ),
    ],
)


# ============================================================
# 4. 3BHK WITH PARKING
# ============================================================

house_3bhk = make_spec(
    45,
    60,

    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room("master_1", "MasterRoom"),

        make_room("common_1", "CommonRoom"),

        make_room("common_2", "CommonRoom"),

        make_room("kitchen_1", "Kitchen"),

        make_room("dining_1", "DiningRoom"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room("bathroom_2", "Bathroom"),

        make_room("parking_1", "Parking"),
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_2",
        ),

        make_relationship(
            "connected",
            "living_1",
            "dining_1",
        ),

        make_relationship(
            "access",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "bathroom_2",
        ),

        make_relationship(
            "connected",
            "parking_1",
            "living_1",
        ),
    ],
)


# ============================================================
# 5. LARGE 4BHK
# ============================================================

large_4bhk = make_spec(
    60,
    80,

    rooms=[
        make_room(
            "living_1",
            "LivingRoom",
            "large",
        ),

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

        make_room("bathroom_3", "Bathroom"),

        make_room("parking_1", "Parking"),
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_2",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_3",
        ),

        make_relationship(
            "connected",
            "living_1",
            "dining_1",
        ),

        make_relationship(
            "access",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "access",
            "kitchen_1",
            "storage_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "bathroom_3",
        ),

        make_relationship(
            "connected",
            "living_1",
            "parking_1",
        ),
    ],
)


# ============================================================
# 6. GARDEN-ORIENTED HOUSE
# ============================================================

garden_house = make_spec(
    40,
    60,

    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room("master_1", "MasterRoom"),

        make_room("common_1", "CommonRoom"),

        make_room("kitchen_1", "Kitchen"),

        make_room("dining_1", "DiningRoom"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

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
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "dining_1",
        ),

        make_relationship(
            "access",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "garden_1",
        ),

        make_relationship(
            "adjacent_to",
            "garden_1",
            "garden_2",
            priority="soft",
            weight=7,
        ),
    ],
)


# ============================================================
# 7. HOUSE WITH POOJA ROOM
# ============================================================

pooja_house = make_spec(
    35,
    50,

    rooms=[
        make_room("living_1", "LivingRoom"),

        make_room("master_1", "MasterRoom"),

        make_room("common_1", "CommonRoom"),

        make_room("kitchen_1", "Kitchen"),

        make_room("dining_1", "DiningRoom"),

        make_room("bathroom_1", "Bathroom"),

        make_room("pooja_1", "PoojaRoom"),

        make_room("storage_1", "Storage"),
    ],

    relationships=[
        make_relationship(
            "connected",
            "living_1",
            "master_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "common_1",
        ),

        make_relationship(
            "connected",
            "living_1",
            "dining_1",
        ),

        make_relationship(
            "access",
            "dining_1",
            "kitchen_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "bathroom_1",
        ),

        make_relationship(
            "access",
            "living_1",
            "pooja_1",
        ),

        make_relationship(
            "access",
            "kitchen_1",
            "storage_1",
        ),
    ],
)


TEST_CASES = [
    ("Compact 1BHK", compact_1bhk),

    ("Standard 2BHK", standard_2bhk),

    ("3BHK with parking", house_3bhk),

    ("Large 4BHK", large_4bhk),

    ("Garden-oriented house", garden_house),

    ("House with Pooja room", pooja_house),
]


# ============================================================
# 8. INDEPENDENT REQUIREMENT VERIFICATION
# ============================================================

def verify_requested_contact(
    source,
    target,
    rooms,
    building,
    minimum=36,
):

    source_room = rooms[source]

    target_room = rooms[target]

    source_rectangle = get_rectangle(source_room)

    target_rectangle = get_rectangle(target_room)

    boundaries = (
        calculate_independent_shared_boundaries(
            source_rectangle,
            target_rectangle,
        )
    )

    if max(
        boundaries.values(),
        default=0,
    ) < minimum:

        return False

    if calculate_overlap(
        source_rectangle,
        target_rectangle,
    ) != 0:

        return False

    source_outdoor = source_room[
        "is_outdoor_space"
    ]

    target_outdoor = target_room[
        "is_outdoor_space"
    ]

    if source_outdoor != target_outdoor:

        if source_outdoor:

            indoor = target_rectangle

            outdoor = source_rectangle

        else:

            indoor = source_rectangle

            outdoor = target_rectangle

        return verify_exported_perimeter_contact(
            indoor,
            outdoor,
            building,
            minimum=minimum,
        )

    return True


# ============================================================
# 9. COMPLETE DIVERSE CONFIGURATION TESTS
# ============================================================

def main():

    print(
        "\n===== DIVERSE CONNECTIVITY "
        "CONFIGURATION TESTS ====="
    )

    passed = 0

    case_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    for case_name, raw_spec in TEST_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        # Print diagnostic information if a case fails.

        if not response["success"]:

            print(
                json.dumps(
                    response,
                    indent=4,
                    default=str,
                )
            )

        check(
            f"{case_name}: pipeline successful",
            response["success"],
        )

        check(
            "Application status SUCCESS",
            response["status"] == "SUCCESS",
        )

        check(
            "Actual feasible solver solution",
            response["solver"]["status"]
            in {"OPTIMAL", "FEASIBLE"},
        )

        check(
            "Verified geometry available",
            response["geometry_available"],
        )

        rooms = get_exported_rooms(response)

        geometry = response["geometry"]

        building = geometry["building"][
            "geometry_inches"
        ]

        plot = {
            "x": 0,
            "y": 0,
            "width": geometry["plot"]["width"],
            "length": geometry["plot"]["length"],
        }

        expected_rooms = {
            room["id"]: room
            for room in raw_spec["rooms"]
        }

        check(
            "Requested room count preserved",
            len(rooms) == len(expected_rooms),
        )

        check(
            "All requested room IDs preserved",
            set(rooms) == set(expected_rooms),
        )

        check(
            "Building contained within plot",
            rectangle_contains(plot, building),
        )

        # ====================================================
        # ROOM IDENTITY AND SPATIAL CONTAINMENT
        # ====================================================

        for room_id, room in rooms.items():

            expected = expected_rooms[room_id]

            rectangle = get_rectangle(room)

            check(
                f"{room_id}: room type preserved",
                room["room_type"] == expected["type"],
            )

            check(
                f"{room_id}: positive dimensions",
                rectangle["width"] > 0
                and rectangle["length"] > 0,
            )

            check(
                f"{room_id}: within plot",
                rectangle_contains(
                    plot,
                    rectangle,
                ),
            )

            expected_outdoor = (
                expected["type"]
                in {"Garden", "Parking"}
            )

            check(
                f"{room_id}: correct spatial classification",
                room["is_outdoor_space"]
                == expected_outdoor,
            )

            if expected_outdoor:

                check(
                    f"{room_id}: outside building",
                    calculate_overlap(
                        building,
                        rectangle,
                    ) == 0,
                )

            else:

                check(
                    f"{room_id}: inside building",
                    rectangle_contains(
                        building,
                        rectangle,
                    ),
                )

            check(
                f"{room_id}: attachment parent preserved",
                room["attached_to"]
                == expected.get("attached_to"),
            )

        # ====================================================
        # GLOBAL NON-OVERLAP
        # ====================================================

        checked_pairs = 0

        for room_a, room_b in combinations(
            rooms.values(),
            2,
        ):

            check(
                (
                    f"{room_a['room_id']} and "
                    f"{room_b['room_id']}: no overlap"
                ),
                calculate_overlap(
                    get_rectangle(room_a),
                    get_rectangle(room_b),
                ) == 0,
            )

            checked_pairs += 1

        check(
            "All room pairs independently checked",
            checked_pairs
            == len(rooms) * (len(rooms) - 1) // 2,
        )

        # ====================================================
        # ORIGINAL MANDATORY RELATIONSHIPS
        # ====================================================

        mandatory_relationships = [
            relationship
            for relationship in raw_spec["relationships"]
            if relationship["priority"] == "hard"
        ]

        for relationship in mandatory_relationships:

            source = relationship["source"]

            target = relationship["target"]

            check(
                (
                    f"{relationship['type']}: "
                    f"{source} -> {target}"
                ),
                verify_requested_contact(
                    source,
                    target,
                    rooms,
                    building,
                ),
            )

        # ====================================================
        # ORIGINAL ATTACHMENT REQUIREMENTS
        # ====================================================

        attachments = [
            room
            for room in raw_spec["rooms"]
            if room.get("attached_to") is not None
        ]

        for attachment in attachments:

            source = attachment["id"]

            target = attachment["attached_to"]

            check(
                f"Attachment: {source} -> {target}",
                verify_requested_contact(
                    source,
                    target,
                    rooms,
                    building,
                ),
            )

        # ====================================================
        # EXPORTED CONTACTS
        # ====================================================

        contacts = response["connectivity"]["contacts"]

        for contact in contacts:

            check(
                (
                    f"Contact {contact['contact_id']}: "
                    "exported geometry valid"
                ),
                verify_exported_contact(
                    contact,
                    rooms,
                ),
            )

        expected_mandatory_count = (
            len(mandatory_relationships)
            + len(attachments)
        )

        check(
            "Mandatory requirement count preserved",
            response["connectivity"][
                "mandatory_requirements"
            ] == expected_mandatory_count,
        )

        check(
            "Full mandatory connectivity satisfaction",
            response["verification"][
                "mandatory_connectivity_satisfaction"
            ] == 100.0,
        )

        expected_pairs = {
            tuple(sorted((
                relationship["source"],
                relationship["target"],
            )))
            for relationship in mandatory_relationships
        }

        expected_pairs.update({
            tuple(sorted((
                room["id"],
                room["attached_to"],
            )))
            for room in attachments
        })

        actual_pairs = {
            tuple(sorted((
                contact["source"],
                contact["target"],
            )))
            for contact in contacts
        }

        check(
            "All expected geometric contacts exported",
            actual_pairs == expected_pairs,
        )

        check(
            "Equivalent contacts correctly reused",
            len(contacts) == len(expected_pairs),
        )

        # ====================================================
        # SOFT PREFERENCES
        # ====================================================

        soft_relationships = [
            relationship
            for relationship in raw_spec["relationships"]
            if relationship["priority"] == "soft"
        ]

        check(
            "Soft preference count preserved",
            response["connectivity"][
                "soft_preferences"
            ] == len(soft_relationships),
        )

        weighted_score = response["verification"][
            "weighted_soft_connectivity_satisfaction"
        ]

        check(
            "Valid weighted soft satisfaction",
            0 <= weighted_score <= 100,
        )

        # ====================================================
        # AREA CONSISTENCY
        # ====================================================

        areas = geometry["area_summary"]

        check(
            "Plot area accounting consistent",
            math.isclose(
                areas["plot_area_sqft"],
                areas["building_footprint_area_sqft"]
                + areas["outdoor_space_area_sqft"]
                + areas["unallocated_plot_area_sqft"],
            ),
        )

        check(
            "Building area accounting consistent",
            math.isclose(
                areas["building_footprint_area_sqft"],
                areas["indoor_room_area_sqft"]
                + areas["unallocated_building_area_sqft"],
            ),
        )

        # ====================================================
        # IMPLEMENTATION STATUS
        # ====================================================

        check(
            "Implemented mandatory requirements verified",
            response["implementation_status"][
                "implemented_mandatory_requirements_verified"
            ],
        )

        check(
            "Actual doors not falsely verified",
            not response["implementation_status"][
                "doors_verified"
            ],
        )

        check(
            "Circulation not falsely verified",
            not response["implementation_status"][
                "circulation_verified"
            ],
        )

        check(
            "Architectural plan not falsely completed",
            not response["implementation_status"][
                "architectural_plan_complete"
            ],
        )

        check(
            "Response JSON serializable",
            assert_json_compatible(response),
        )

        check(
            "Original specification unchanged",
            raw_spec == original_spec,
        )

        # ====================================================
        # CASE REPORT
        # ====================================================

        case_report = {
            "case": case_name,

            "status": response["status"],

            "solver_status": response["solver"]["status"],

            "plot_area_sqft": areas["plot_area_sqft"],

            "total_rooms": len(rooms),

            "checked_room_pairs": checked_pairs,

            "mandatory_relationships":
                len(mandatory_relationships),

            "attachments": len(attachments),

            "mandatory_requirements":
                expected_mandatory_count,

            "unique_contacts": len(contacts),

            "outdoor_spaces": sum(
                room["is_outdoor_space"]
                for room in rooms.values()
            ),

            "mandatory_satisfaction": response[
                "verification"
            ]["mandatory_connectivity_satisfaction"],

            "weighted_soft_satisfaction":
                weighted_score,

            "execution_statistics": response[
                "diagnostics"
            ].get("execution_statistics"),
        }

        case_reports.append(case_report)

    # ========================================================
    # 10. FINAL SUMMARY
    # ========================================================

    print("\n--- Final configuration coverage ---")

    check(
        "All six configurations passed",
        len(case_reports) == 6,
    )

    check(
        "All configurations have full mandatory satisfaction",
        all(
            report["mandatory_satisfaction"] == 100
            for report in case_reports
        ),
    )

    check(
        "Largest configuration contains twelve spaces",
        max(
            report["total_rooms"]
            for report in case_reports
        ) == 12,
    )

    check(
        "Original solver configuration unchanged",
        TEST_CONFIG == original_config,
    )

    summary = {
        "version": "1.0",

        "stage": "diverse_connectivity_configurations",

        "success": True,

        "total_configurations": len(TEST_CASES),

        "passed_configurations": len(case_reports),

        "failed_configurations": 0,

        "total_room_instances": sum(
            report["total_rooms"]
            for report in case_reports
        ),

        "total_checked_room_pairs": sum(
            report["checked_room_pairs"]
            for report in case_reports
        ),

        "total_mandatory_requirements": sum(
            report["mandatory_requirements"]
            for report in case_reports
        ),

        "total_unique_contacts": sum(
            report["unique_contacts"]
            for report in case_reports
        ),

        "total_attachments": sum(
            report["attachments"]
            for report in case_reports
        ),

        "average_mandatory_satisfaction": (
            sum(
                report["mandatory_satisfaction"]
                for report in case_reports
            ) / len(case_reports)
        ),

        "doors_verified": False,

        "circulation_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,

        "case_reports": case_reports,
    }

    report_directory = (
        Path(__file__).resolve().parents[1]
        / "generated"
    )

    report_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (
        report_directory
        / "diverse_connectivity_report_v1.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False,
        )

    print(
        "\n===== DIVERSE CONNECTIVITY SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll diverse connectivity "
        "configuration tests passed!"
    )


if __name__ == "__main__":

    main()

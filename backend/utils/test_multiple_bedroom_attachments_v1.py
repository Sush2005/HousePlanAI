
"""
Multiple Bedroom and Bathroom Attachment Tests
==============================================

Stage 4 - Milestone 6 - Step 6.10.2
"""

import json

from copy import deepcopy
from pathlib import Path
from itertools import combinations

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
)

from utils.test_diverse_connectivity_configurations_v1 import (
    TEST_CONFIG,
    make_room,
    make_relationship,
    make_spec,
    verify_requested_contact,
)

from utils.test_connectivity_end_to_end_v1 import (
    get_exported_rooms,
    get_rectangle,
    calculate_overlap,
    rectangle_contains,
    verify_exported_contact,
    assert_json_compatible,
)


# ============================================================
# 1. DYNAMIC BEDROOM SUITE GENERATOR
# ============================================================

def create_bedroom_suite_spec(
    bedroom_count,
    include_common_bathroom=False,
):

    rooms = [
        make_room("living_1", "LivingRoom", "large"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
    ]

    relationships = [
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
    ]

    for index in range(1, bedroom_count + 1):

        if index == 1:

            bedroom_id = "master_1"
            bedroom_type = "MasterRoom"

        else:

            bedroom_id = f"common_{index - 1}"
            bedroom_type = "CommonRoom"

        bathroom_id = f"bathroom_{index}"

        rooms.append(
            make_room(
                bedroom_id,
                bedroom_type,
            )
        )

        rooms.append(
            make_room(
                bathroom_id,
                "Bathroom",
                attached_to=bedroom_id,
            )
        )

        relationships.append(
            make_relationship(
                "connected",
                "living_1",
                bedroom_id,
            )
        )

    if include_common_bathroom:

        rooms.append(
            make_room(
                "bathroom_common",
                "Bathroom",
            )
        )

        relationships.append(
            make_relationship(
                "access",
                "living_1",
                "bathroom_common",
            )
        )

    return make_spec(
        60,
        80,
        rooms,
        relationships,
    )


# ============================================================
# 2. MULTIPLE BEDROOM CONFIGURATIONS
# ============================================================

two_bedrooms = create_bedroom_suite_spec(2)

three_bedrooms = create_bedroom_suite_spec(3)

four_bedrooms = create_bedroom_suite_spec(4)

four_bedrooms_common_bathroom = (
    create_bedroom_suite_spec(
        4,
        include_common_bathroom=True,
    )
)


# ============================================================
# 3. MULTIPLE MASTER BEDROOMS
# ============================================================

multiple_master_bedrooms = make_spec(
    45,
    60,

    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("master_1", "MasterRoom"),
        make_room("master_2", "MasterRoom"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "bathroom_2",
            "Bathroom",
            attached_to="master_2",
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
            "master_2",
        ),

        make_relationship(
            "access",
            "living_1",
            "kitchen_1",
        ),
    ],
)


# ============================================================
# 4. MULTIPLE ATTACHMENTS TO ONE BEDROOM
# ============================================================

multiple_bathrooms_one_bedroom = make_spec(
    45,
    60,

    rooms=[
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom", "large"),
        make_room("kitchen_1", "Kitchen"),

        make_room(
            "bathroom_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "bathroom_2",
            "Bathroom",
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
# 5. ROOM ORDER INDEPENDENCE
# ============================================================

reversed_room_order = deepcopy(three_bedrooms)

reversed_room_order["rooms"].reverse()

reversed_room_order["relationships"].reverse()


VALID_CASES = [
    ("Two bedroom suites", two_bedrooms),

    ("Three bedroom suites", three_bedrooms),

    ("Four bedroom suites", four_bedrooms),

    (
        "Four suites with common bathroom",
        four_bedrooms_common_bathroom,
    ),

    (
        "Multiple master bedrooms",
        multiple_master_bedrooms,
    ),

    (
        "Multiple bathrooms for one bedroom",
        multiple_bathrooms_one_bedroom,
    ),

    (
        "Reversed room ordering",
        reversed_room_order,
    ),
]


# ============================================================
# 6. INVALID ATTACHMENT CONFIGURATIONS
# ============================================================

def create_invalid_attachment_spec(parent_id):

    specification = deepcopy(two_bedrooms)

    for room in specification["rooms"]:

        if room["id"] == "bathroom_1":

            room["attached_to"] = parent_id

            break

    return specification


INVALID_CASES = [
    (
        "Bathroom attached to kitchen",
        create_invalid_attachment_spec("kitchen_1"),
    ),

    (
        "Nonexistent attachment parent",
        create_invalid_attachment_spec("unknown_room"),
    ),

    (
        "Bathroom attached to itself",
        create_invalid_attachment_spec("bathroom_1"),
    ),
]


# ============================================================
# 7. ATTACHMENT IDENTITY HELPERS
# ============================================================

def get_expected_attachments(raw_spec):

    return {
        room["id"]: room["attached_to"]

        for room in raw_spec["rooms"]

        if room.get("attached_to") is not None
    }


def get_exported_attachments(rooms):

    return {
        room_id: room["attached_to"]

        for room_id, room in rooms.items()

        if room.get("attached_to") is not None
    }


def get_contact_pairs(response):

    return {
        tuple(sorted((
            contact["source"],
            contact["target"],
        )))

        for contact in response["connectivity"]["contacts"]
    }


# ============================================================
# 8. COMPLETE TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== MULTIPLE BEDROOM ATTACHMENT TESTS ====="
    )

    passed = 0

    case_reports = []

    invalid_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 9. VALID ATTACHMENT CONFIGURATIONS
    # ========================================================

    for case_name, raw_spec in VALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        expected_attachments = (
            get_expected_attachments(raw_spec)
        )

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        if not response["success"]:

            print(json.dumps(response, indent=4))

        check(
            "Pipeline successful",
            response["success"],
        )

        check(
            "Application status SUCCESS",
            response["status"] == "SUCCESS",
        )

        check(
            "Feasible mathematical solution",
            response["solver"]["status"]
            in {"OPTIMAL", "FEASIBLE"},
        )

        check(
            "Verified geometry available",
            response["geometry_available"],
        )

        rooms = get_exported_rooms(response)

        building = response["geometry"]["building"][
            "geometry_inches"
        ]

        plot = {
            "x": 0,
            "y": 0,
            "width": response["geometry"]["plot"]["width"],
            "length": response["geometry"]["plot"]["length"],
        }

        expected_rooms = {
            room["id"]: room["type"]
            for room in raw_spec["rooms"]
        }

        check(
            "All requested room identities preserved",
            set(rooms) == set(expected_rooms),
        )

        check(
            "All requested room types preserved",
            all(
                rooms[room_id]["room_type"] == room_type

                for room_id, room_type
                in expected_rooms.items()
            ),
        )

        check(
            "Building contained within plot",
            rectangle_contains(plot, building),
        )

        check(
            "All rooms contained within building",
            all(
                rectangle_contains(
                    building,
                    get_rectangle(room),
                )

                for room in rooms.values()
            ),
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

        # ====================================================
        # EXACT ATTACHMENT IDENTITY
        # ====================================================

        exported_attachments = (
            get_exported_attachments(rooms)
        )

        check(
            "Exact attachment count preserved",
            len(exported_attachments)
            == len(expected_attachments),
        )

        check(
            "Complete attachment mapping preserved",
            exported_attachments
            == expected_attachments,
        )

        contact_pairs = get_contact_pairs(response)

        for bathroom_id, bedroom_id in (
            expected_attachments.items()
        ):

            check(
                f"{bathroom_id}: correct bathroom type",
                rooms[bathroom_id]["room_type"]
                == "Bathroom",
            )

            check(
                f"{bedroom_id}: valid bedroom type",
                rooms[bedroom_id]["room_type"]
                in {"MasterRoom", "CommonRoom"},
            )

            check(
                f"{bathroom_id}: correct parent",
                rooms[bathroom_id]["attached_to"]
                == bedroom_id,
            )

            check(
                (
                    f"{bathroom_id} -> {bedroom_id}: "
                    "shared boundary verified"
                ),

                verify_requested_contact(
                    bathroom_id,
                    bedroom_id,
                    rooms,
                    building,
                ),
            )

            check(
                (
                    f"{bathroom_id} -> {bedroom_id}: "
                    "mandatory contact exported"
                ),

                tuple(sorted((
                    bathroom_id,
                    bedroom_id,
                ))) in contact_pairs,
            )

        # ====================================================
        # ORIGINAL RELATIONSHIP VERIFICATION
        # ====================================================

        for relationship in raw_spec["relationships"]:

            if relationship["priority"] != "hard":

                continue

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
        # COMMON BATHROOM INDEPENDENCE
        # ====================================================

        if "bathroom_common" in rooms:

            check(
                "Common bathroom has no attachment parent",
                rooms["bathroom_common"]["attached_to"]
                is None,
            )

            check(
                "Common bathroom excluded from suite mapping",
                "bathroom_common"
                not in exported_attachments,
            )

            check(
                "Common bathroom accessible from living room",
                verify_requested_contact(
                    "living_1",
                    "bathroom_common",
                    rooms,
                    building,
                ),
            )

        # ====================================================
        # EXPORTED CONTACT VERIFICATION
        # ====================================================

        contacts = response["connectivity"]["contacts"]

        for contact in contacts:

            check(
                (
                    f"Contact {contact['contact_id']}: "
                    "valid shared geometry"
                ),

                verify_exported_contact(
                    contact,
                    rooms,
                ),
            )

        expected_mandatory_count = (
            len([
                relationship

                for relationship in raw_spec["relationships"]

                if relationship["priority"] == "hard"
            ])

            + len(expected_attachments)
        )

        check(
            "Mandatory requirement count correct",
            response["connectivity"]["mandatory_requirements"]
            == expected_mandatory_count,
        )

        check(
            "Mandatory satisfaction is 100 percent",
            response["verification"][
                "mandatory_connectivity_satisfaction"
            ] == 100.0,
        )

        # ====================================================
        # IMPLEMENTATION STATUS
        # ====================================================

        check(
            "Doors not falsely verified",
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
            "Architectural plan not falsely complete",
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

        case_reports.append({
            "case": case_name,

            "status": response["status"],

            "solver_status": response["solver"]["status"],

            "total_rooms": len(rooms),

            "checked_room_pairs": checked_pairs,

            "attachments": len(expected_attachments),

            "attachment_mapping": exported_attachments,

            "unique_contacts": len(contacts),

            "mandatory_satisfaction": response[
                "verification"
            ]["mandatory_connectivity_satisfaction"],

            "execution_statistics": response[
                "diagnostics"
            ].get("execution_statistics"),
        })

    # ========================================================
    # 10. INVALID ATTACHMENT CONFIGURATIONS
    # ========================================================

    for case_name, raw_spec in INVALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        check(
            "Invalid attachment rejected",
            not response["success"],
        )

        check(
            "Architectural model rejected",
            response["status"] == "MODEL_BUILD_REJECTED",
        )

        check(
            "Invalid geometry not exported",
            not response["geometry_available"],
        )

        check(
            "No rejected room geometry",
            response.get("geometry") is None,
        )

        check(
            "Response JSON serializable",
            assert_json_compatible(response),
        )

        check(
            "Original invalid specification unchanged",
            raw_spec == original_spec,
        )

        invalid_reports.append({
            "case": case_name,

            "status": response["status"],

            "correctly_rejected": True,
        })

    # ========================================================
    # 11. ROOM ORDER INDEPENDENCE
    # ========================================================

    print("\n--- Room order independence ---")

    original_report = next(
        report

        for report in case_reports

        if report["case"] == "Three bedroom suites"
    )

    reversed_report = next(
        report

        for report in case_reports

        if report["case"] == "Reversed room ordering"
    )

    check(
        "Reversed room order preserves attachment mapping",
        original_report["attachment_mapping"]
        == reversed_report["attachment_mapping"],
    )

    check(
        "Reversed room order preserves contact count",
        original_report["unique_contacts"]
        == reversed_report["unique_contacts"],
    )

    check(
        "Reversed room order preserves mandatory satisfaction",
        original_report["mandatory_satisfaction"]
        == reversed_report["mandatory_satisfaction"],
    )

    # ========================================================
    # 12. FINAL COVERAGE
    # ========================================================

    print("\n--- Final attachment coverage ---")

    check(
        "All seven valid configurations passed",
        len(case_reports) == 7,
    )

    check(
        "All three invalid configurations rejected",
        len(invalid_reports) == 3,
    )

    check(
        "All valid configurations fully satisfied",
        all(
            report["mandatory_satisfaction"] == 100.0

            for report in case_reports
        ),
    )

    check(
        "Original solver configuration unchanged",
        TEST_CONFIG == original_config,
    )

    summary = {
        "version": "1.0",

        "stage": "multiple_bedroom_attachments",

        "success": True,

        "valid_configurations": len(case_reports),

        "invalid_configurations_rejected":
            len(invalid_reports),

        "total_room_instances": sum(
            report["total_rooms"]
            for report in case_reports
        ),

        "total_verified_attachments": sum(
            report["attachments"]
            for report in case_reports
        ),

        "total_checked_room_pairs": sum(
            report["checked_room_pairs"]
            for report in case_reports
        ),

        "total_unique_contacts": sum(
            report["unique_contacts"]
            for report in case_reports
        ),

        "average_mandatory_satisfaction": 100.0,

        "room_order_independence_verified": True,

        "doors_verified": False,

        "circulation_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,

        "case_reports": case_reports,

        "invalid_reports": invalid_reports,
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
        / "multiple_bedroom_attachments_report_v1.json"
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

    print("\n===== MULTIPLE ATTACHMENT SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll multiple bedroom attachment tests passed!"
    )


if __name__ == "__main__":

    main()

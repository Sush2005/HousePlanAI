
"""
End-to-End Connectivity Integration Tests
=========================================

Stage 4 - Milestone 6 - Step 6.9.6

Tests the complete architectural specification
to structured connectivity geometry pipeline.
"""

import json
import math

from copy import deepcopy
from pathlib import Path

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
)

from utils.test_connectivity_model_builder_v1 import (
    create_raw_spec,
    LIVING,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)


# ============================================================
# 1. INDEPENDENT EXPORTED GEOMETRY HELPERS
# ============================================================

def get_exported_rooms(response):
    """
    Build a room lookup using only exported JSON.
    """

    return {
        room["room_id"]: room
        for room in response["geometry"]["rooms"]
    }


def get_rectangle(room):
    """
    Extract integer-inch geometry.
    """

    return room["geometry_inches"]


def calculate_overlap(rectangle_a, rectangle_b):
    """
    Independently calculate rectangle intersection.
    """

    overlap_width = max(
        0,
        min(
            rectangle_a["x"] + rectangle_a["width"],
            rectangle_b["x"] + rectangle_b["width"],
        )
        - max(
            rectangle_a["x"],
            rectangle_b["x"],
        ),
    )

    overlap_length = max(
        0,
        min(
            rectangle_a["y"] + rectangle_a["length"],
            rectangle_b["y"] + rectangle_b["length"],
        )
        - max(
            rectangle_a["y"],
            rectangle_b["y"],
        ),
    )

    return overlap_width * overlap_length


def rectangle_contains(container, rectangle):
    """
    Independently check rectangle containment.
    """

    return (
        rectangle["x"] >= container["x"]
        and rectangle["y"] >= container["y"]
        and (
            rectangle["x"] + rectangle["width"]
            <= container["x"] + container["width"]
        )
        and (
            rectangle["y"] + rectangle["length"]
            <= container["y"] + container["length"]
        )
    )


def calculate_independent_shared_boundaries(
    rectangle_a,
    rectangle_b,
):
    """
    Independently calculate shared boundary lengths.

    Does not call the production connectivity verifier.
    """

    ax = rectangle_a["x"]
    ay = rectangle_a["y"]

    bx = rectangle_b["x"]
    by = rectangle_b["y"]

    ax_end = ax + rectangle_a["width"]
    ay_end = ay + rectangle_a["length"]

    bx_end = bx + rectangle_b["width"]
    by_end = by + rectangle_b["length"]

    vertical_overlap = max(
        0,
        min(ay_end, by_end) - max(ay, by),
    )

    horizontal_overlap = max(
        0,
        min(ax_end, bx_end) - max(ax, bx),
    )

    boundaries = {}

    if ax == bx_end and vertical_overlap > 0:
        boundaries["left"] = vertical_overlap

    if ax_end == bx and vertical_overlap > 0:
        boundaries["right"] = vertical_overlap

    if ay == by_end and horizontal_overlap > 0:
        boundaries["rear"] = horizontal_overlap

    if ay_end == by and horizontal_overlap > 0:
        boundaries["front"] = horizontal_overlap

    return boundaries


def verify_exported_contact(contact, rooms):
    """
    Independently verify a serialized contact.
    """

    source = get_rectangle(
        rooms[contact["source"]]
    )

    target = get_rectangle(
        rooms[contact["target"]]
    )

    boundaries = (
        calculate_independent_shared_boundaries(
            source,
            target,
        )
    )

    minimum = contact[
        "minimum_shared_boundary_inches"
    ]

    selected_sides = contact["selected_sides"]

    return (
        bool(selected_sides)
        and all(
            boundaries.get(side, 0) >= minimum
            for side in selected_sides
        )
        and calculate_overlap(source, target) == 0
    )


def verify_exported_perimeter_contact(
    indoor,
    outdoor,
    building,
    minimum=36,
):
    """
    Verify that indoor-outdoor contact occurs
    on the building perimeter.
    """

    if not rectangle_contains(building, indoor):
        return False

    if calculate_overlap(building, outdoor) != 0:
        return False

    boundaries = (
        calculate_independent_shared_boundaries(
            indoor,
            outdoor,
        )
    )

    perimeter_matches = {
        "left": indoor["x"] == building["x"],

        "right": (
            indoor["x"] + indoor["width"]
            == building["x"] + building["width"]
        ),

        "rear": indoor["y"] == building["y"],

        "front": (
            indoor["y"] + indoor["length"]
            == building["y"] + building["length"]
        ),
    }

    return any(
        length >= minimum
        and perimeter_matches[side]
        for side, length in boundaries.items()
    )


def assert_json_compatible(response):
    """
    Reject non-JSON values, including NaN.
    """

    serialized = json.dumps(
        response,
        allow_nan=False,
    )

    return json.loads(serialized) == response


# ============================================================
# 2. END-TO-END TESTS
# ============================================================

def main():

    print(
        "\n===== END-TO-END CONNECTIVITY INTEGRATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    original_config = deepcopy(TEST_CONFIG)

    # ========================================================
    # 3. COMPLETE PIPELINE EXECUTION
    # ========================================================

    print("\n--- Complete pipeline execution ---")

    response = safely_solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
        include_detailed_verification=True,
    )

    check(
        "Complete pipeline successful",
        response["success"],
    )

    check(
        "Application success status",
        response["status"] == "SUCCESS",
    )

    check(
        "Actual solver executed",
        response["solver"]["executed"],
    )

    check(
        "Feasible solution available",
        response["solver"]["solution_available"],
    )

    check(
        "Verified geometry exported",
        response["geometry_available"],
    )

    check(
        "Detailed verification available",
        "detailed_verification" in response,
    )

    geometry = response["geometry"]

    rooms = get_exported_rooms(response)

    building = geometry["building"][
        "geometry_inches"
    ]

    contacts = response["connectivity"]["contacts"]

    check(
        "Six rooms exported",
        len(rooms) == 6,
    )

    check(
        "Five unique contacts exported",
        len(contacts) == 5,
    )

    # ========================================================
    # 4. INDEPENDENT PLOT AND BUILDING AUDIT
    # ========================================================

    print("\n--- Independent plot and building audit ---")

    plot = {
        "x": 0,
        "y": 0,
        "width": geometry["plot"]["width"],
        "length": geometry["plot"]["length"],
    }

    check(
        "Building lies within plot",
        rectangle_contains(plot, building),
    )

    for room_id, room in rooms.items():

        rectangle = get_rectangle(room)

        check(
            f"{room_id}: positive dimensions",
            rectangle["width"] > 0
            and rectangle["length"] > 0,
        )

        check(
            f"{room_id}: contained within plot",
            rectangle_contains(plot, rectangle),
        )

        if room["is_outdoor_space"]:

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

    # ========================================================
    # 5. INDEPENDENT GLOBAL NON-OVERLAP
    # ========================================================

    print("\n--- Independent global non-overlap ---")

    room_list = list(rooms.values())

    checked_pairs = 0

    for index, room_a in enumerate(room_list):

        for room_b in room_list[index + 1:]:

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
        "All fifteen room pairs checked",
        checked_pairs == 15,
    )

    # ========================================================
    # 6. INDEPENDENT CONTACT VERIFICATION
    # ========================================================

    print("\n--- Independent contact verification ---")

    for contact in contacts:

        check(
            (
                f"Contact {contact['contact_id']}: "
                "shared boundary verified"
            ),
            verify_exported_contact(
                contact,
                rooms,
            ),
        )

        check(
            (
                f"Contact {contact['contact_id']}: "
                "minimum shared length preserved"
            ),
            contact[
                "minimum_shared_boundary_inches"
            ] == 36,
        )

    check(
        "All contact identifiers unique",
        len({
            contact["contact_id"]
            for contact in contacts
        }) == len(contacts),
    )

    check(
        "Six semantic requirements preserved",
        response["connectivity"][
            "mandatory_requirements"
        ] == 6,
    )

    check(
        "Equivalent contact reused",
        response["connectivity"][
            "mandatory_requirements"
        ] > len(contacts),
    )

    # ========================================================
    # 7. INDEPENDENT ATTACHMENT VERIFICATION
    # ========================================================

    print("\n--- Independent attachment verification ---")

    attached_rooms = [
        room
        for room in rooms.values()
        if room["attached_to"] is not None
    ]

    check(
        "Two attachments exported",
        len(attached_rooms) == 2,
    )

    for room in attached_rooms:

        parent = rooms[room["attached_to"]]

        boundaries = (
            calculate_independent_shared_boundaries(
                get_rectangle(room),
                get_rectangle(parent),
            )
        )

        check(
            f"{room['room_id']}: attached to correct parent",
            max(
                boundaries.values(),
                default=0,
            ) >= 36,
        )

        if room["is_outdoor_space"]:

            check(
                f"{room['room_id']}: perimeter attachment",
                verify_exported_perimeter_contact(
                    get_rectangle(parent),
                    get_rectangle(room),
                    building,
                ),
            )

    # ========================================================
    # 8. INDEPENDENT PERIMETER VERIFICATION
    # ========================================================

    print("\n--- Independent perimeter verification ---")

    perimeter_contacts = [
        contact
        for contact in contacts
        if contact["crosses_building_boundary"]
    ]

    check(
        "Two unique perimeter contacts exported",
        len(perimeter_contacts) == 2,
    )

    for contact in perimeter_contacts:

        source = rooms[contact["source"]]

        target = rooms[contact["target"]]

        if source["is_outdoor_space"]:

            indoor = target
            outdoor = source

        else:

            indoor = source
            outdoor = target

        check(
            (
                f"Contact {contact['contact_id']}: "
                "indoor-outdoor classification correct"
            ),
            not indoor["is_outdoor_space"]
            and outdoor["is_outdoor_space"],
        )

        check(
            (
                f"Contact {contact['contact_id']}: "
                "actual building perimeter verified"
            ),
            verify_exported_perimeter_contact(
                get_rectangle(indoor),
                get_rectangle(outdoor),
                building,
                minimum=contact[
                    "minimum_shared_boundary_inches"
                ],
            ),
        )

    # ========================================================
    # 9. PHYSICAL MEASUREMENT CONSISTENCY
    # ========================================================

    print("\n--- Physical measurement consistency ---")

    for room_id, room in rooms.items():

        inches = room["geometry_inches"]

        feet = room["geometry_feet"]

        check(
            f"{room_id}: width conversion correct",
            math.isclose(
                feet["width"],
                inches["width"] / 12,
            ),
        )

        check(
            f"{room_id}: length conversion correct",
            math.isclose(
                feet["length"],
                inches["length"] / 12,
            ),
        )

        check(
            f"{room_id}: area conversion correct",
            math.isclose(
                feet["area_sqft"],
                inches["width"]
                * inches["length"] / 144,
            ),
        )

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

    # ========================================================
    # 10. DIRECTIONAL AND CONNECTIVITY INTEGRATION
    # ========================================================

    print(
        "\n--- Directional and connectivity integration ---"
    )

    kitchen_id = next(
        room["room_id"]
        for room in rooms.values()
        if room["room_type"] == "Kitchen"
    )

    directional_spec = deepcopy(raw_spec)

    directional_spec["relationships"].append({
        "type": "left_of",
        "source": kitchen_id,
        "target": LIVING,
        "priority": "hard",
    })

    directional = safely_solve_connectivity_geometry(
        directional_spec,
        config=TEST_CONFIG,
    )

    check(
        "Combined directional-connectivity model successful",
        directional["success"],
    )

    directional_rooms = get_exported_rooms(
        directional
    )

    kitchen = get_rectangle(
        directional_rooms[kitchen_id]
    )

    living = get_rectangle(
        directional_rooms[LIVING]
    )

    check(
        "Kitchen independently verified left of living",
        kitchen["x"] + kitchen["width"]
        <= living["x"],
    )

    check(
        "Mandatory connectivity remains satisfied",
        directional["verification"][
            "mandatory_connectivity_satisfaction"
        ] == 100.0,
    )

    check(
        "All directional model contacts valid",
        all(
            verify_exported_contact(
                contact,
                directional_rooms,
            )
            for contact in directional[
                "connectivity"
            ]["contacts"]
        ),
    )

    # ========================================================
    # 11. SOFT PREFERENCE INDEPENDENCE
    # ========================================================

    print("\n--- Soft preference independence ---")

    check(
        "One soft preference preserved",
        response["connectivity"][
            "soft_preferences"
        ] == 1,
    )

    check(
        "Soft preferences evaluated",
        response["verification"][
            "soft_connectivity_evaluated"
        ],
    )

    soft_score = response["verification"][
        "weighted_soft_connectivity_satisfaction"
    ]

    check(
        "Weighted soft score within valid range",
        0 <= soft_score <= 100,
    )

    check(
        "Mandatory requirements fully satisfied",
        response["verification"][
            "mandatory_connectivity_satisfaction"
        ] == 100,
    )

    check(
        "Soft optimization still pending",
        response["pending"][
            "soft_optimization_pending"
        ],
    )

    # ========================================================
    # 12. ACTUAL CONNECTIVITY INFEASIBILITY
    # ========================================================

    print("\n--- Actual connectivity infeasibility ---")

    impossible_spec = deepcopy(raw_spec)

    # Living and kitchen already require adjacency.
    # Place their centers in opposite plot thirds
    # while fixing both widths to 10 feet.

    for room in impossible_spec["rooms"]:

        if room["id"] in {LIVING, kitchen_id}:

            room["dimensions"] = {
                "width": 10,
                "length": 12,
                "unit": "ft",
                "mode": "exact",
            }

    impossible_spec["relationships"].extend([
        {
            "type": "located_in",
            "source": LIVING,
            "location": "left",
            "priority": "hard",
        },
        {
            "type": "located_in",
            "source": kitchen_id,
            "location": "right",
            "priority": "hard",
        },
    ])

    impossible = safely_solve_connectivity_geometry(
        impossible_spec,
        config=TEST_CONFIG,
    )

    check(
        "Contradictory connectivity rejected",
        not impossible["success"],
    )

    check(
        "Actual solver proves infeasibility",
        impossible["status"] == "INFEASIBLE",
    )

    check(
        "Mathematical infeasibility confirmed",
        impossible["solver"]["infeasibility_proven"],
    )

    check(
        "Infeasible geometry not exported",
        impossible["geometry"] is None,
    )

    check(
        "Infeasible contacts not exported",
        impossible["connectivity"]["contacts"] == [],
    )

    # ========================================================
    # 13. INVALID ARCHITECTURAL SPECIFICATION
    # ========================================================

    print("\n--- Invalid architectural specification ---")

    invalid_spec = deepcopy(raw_spec)

    invalid_spec["plot"]["width"] = -20

    invalid = safely_solve_connectivity_geometry(
        invalid_spec,
        config=TEST_CONFIG,
    )

    check(
        "Invalid plot rejected",
        invalid["status"] == "MODEL_BUILD_REJECTED",
    )

    check(
        "Invalid specification not solved",
        invalid["solver"]["executed"] is False,
    )

    check(
        "Invalid specification exports no geometry",
        invalid["geometry"] is None,
    )

    check(
        "Infeasibility not falsely claimed",
        invalid["solver"]["infeasibility_proven"]
        is not True,
    )

    # ========================================================
    # 14. DEFERRED ADVANCED RELATIONSHIPS
    # ========================================================

    print("\n--- Deferred advanced relationships ---")

    deferred_spec = deepcopy(raw_spec)

    deferred_spec["relationships"].append({
        "type": "near",
        "source": kitchen_id,
        "target": LIVING,
        "distance": 5,
        "unit": "ft",
        "priority": "hard",
    })

    deferred = safely_solve_connectivity_geometry(
        deferred_spec,
        config=TEST_CONFIG,
    )

    check(
        "Implemented geometry still successful",
        deferred["success"],
    )

    check(
        "Advanced hard relationship reported as deferred",
        deferred["pending"][
            "deferred_hard_advanced_relationships"
        ] == 1,
    )

    check(
        "Complete mandatory verification not claimed",
        not deferred["implementation_status"][
            "all_mandatory_requirements_verified"
        ],
    )

    # ========================================================
    # 15. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- Empty connectivity configuration ---")

    empty = safely_solve_connectivity_geometry(
        create_raw_spec(
            include_requirements=False
        ),
        config=TEST_CONFIG,
    )

    check(
        "Empty connectivity configuration successful",
        empty["success"],
    )

    check(
        "Empty configuration exports geometry",
        empty["geometry_available"],
    )

    check(
        "Zero mandatory connectivity requirements",
        empty["connectivity"][
            "mandatory_requirements"
        ] == 0,
    )

    check(
        "Zero contacts exported",
        empty["connectivity"]["contacts"] == [],
    )

    check(
        "Empty mandatory satisfaction is 100 percent",
        empty["verification"][
            "mandatory_connectivity_satisfaction"
        ] == 100,
    )

    # ========================================================
    # 16. REPEATED INDEPENDENT REQUESTS
    # ========================================================

    print("\n--- Repeated independent requests ---")

    repeated = safely_solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Successful request after failed requests",
        repeated["success"],
    )

    check(
        "Original room count preserved",
        len(repeated["geometry"]["rooms"]) == 6,
    )

    check(
        "Original contact count preserved",
        repeated["connectivity"][
            "exported_contacts"
        ] == 5,
    )

    check(
        "No deferred relationship leakage",
        repeated["pending"][
            "deferred_hard_advanced_relationships"
        ] == 0,
    )

    check(
        "No error state leakage",
        "error" not in repeated,
    )

    # ========================================================
    # 17. JSON RESPONSE AND IMPLEMENTATION STATUS
    # ========================================================

    print("\n--- JSON response and implementation status ---")

    responses = {
        "baseline": response,
        "directional": directional,
        "infeasible": impossible,
        "invalid": invalid,
        "deferred": deferred,
        "empty": empty,
        "repeated": repeated,
    }

    for name, item in responses.items():

        check(
            f"{name}: JSON serializable",
            assert_json_compatible(item),
        )

        check(
            f"{name}: doors not falsely verified",
            not item["implementation_status"][
                "doors_verified"
            ],
        )

        check(
            f"{name}: circulation not falsely verified",
            not item["implementation_status"][
                "circulation_verified"
            ],
        )

        check(
            f"{name}: architectural plan not falsely complete",
            not item["implementation_status"][
                "architectural_plan_complete"
            ],
        )

    # ========================================================
    # 18. INPUT PRESERVATION
    # ========================================================

    print("\n--- Input preservation ---")

    check(
        "Original architectural specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original solver configuration unchanged",
        TEST_CONFIG == original_config,
    )

    # ========================================================
    # 19. SAVE INTEGRATION REPORT
    # ========================================================

    summary = {
        "version": "1.0",

        "stage": "connectivity_end_to_end_integration",

        "success": True,

        "baseline_status": response["status"],

        "total_rooms": len(rooms),

        "independently_checked_room_pairs":
            checked_pairs,

        "verified_unique_contacts": len(contacts),

        "verified_attachments":
            len(attached_rooms),

        "verified_perimeter_contacts":
            len(perimeter_contacts),

        "mandatory_connectivity_satisfaction":
            response["verification"][
                "mandatory_connectivity_satisfaction"
            ],

        "weighted_soft_connectivity_satisfaction":
            soft_score,

        "directional_connectivity_status":
            directional["status"],

        "infeasible_status":
            impossible["status"],

        "invalid_specification_status":
            invalid["status"],

        "deferred_hard_relationships":
            deferred["pending"][
                "deferred_hard_advanced_relationships"
            ],

        "empty_connectivity_status":
            empty["status"],

        "repeated_request_status":
            repeated["status"],

        "all_responses_json_serializable": True,

        "doors_verified": False,

        "circulation_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,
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
        / "connectivity_end_to_end_report_v1.json"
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
        "\n===== END-TO-END INTEGRATION SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll end-to-end connectivity "
        "integration tests passed!"
    )


if __name__ == "__main__":

    main()

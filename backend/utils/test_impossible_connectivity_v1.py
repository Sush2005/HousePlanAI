
"""
Impossible and Contradictory Connectivity Tests
================================================

Stage 4 - Milestone 6 - Step 6.10.5
"""

import json

from copy import deepcopy
from pathlib import Path

from utils.spatial_constraint_solver_v1 import (
    safely_solve_connectivity_geometry,
)

from utils.test_diverse_connectivity_configurations_v1 import (
    TEST_CONFIG,
)

from utils.test_directional_connectivity_combinations_v1 import (
    create_spec,
    relationship,
    verify_directional_relationship,
)

from utils.test_connectivity_end_to_end_v1 import (
    get_exported_rooms,
    assert_json_compatible,
)

from utils.test_diverse_connectivity_configurations_v1 import (
    verify_requested_contact,
)


# ============================================================
# 1. SPECIFICATION-LEVEL CONTRADICTIONS
# ============================================================

# Kitchen cannot be both left and right of dining.

opposite_horizontal = create_spec([

    relationship(
        "left_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "right_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "connected", "kitchen_1", "dining_1"
    ),
])


# Master cannot be both behind and in front of living.

opposite_vertical = create_spec([

    relationship(
        "behind", "master_1", "living_1"
    ),

    relationship(
        "in_front_of", "master_1", "living_1"
    ),

    relationship(
        "connected", "master_1", "living_1"
    ),
])


# Circular directional dependency:
# Kitchen < Dining < Living < Kitchen

directional_cycle = create_spec([

    relationship(
        "left_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "left_of", "dining_1", "living_1"
    ),

    relationship(
        "left_of", "living_1", "kitchen_1"
    ),

    relationship(
        "connected", "kitchen_1", "dining_1"
    ),
])


# Bathroom attachment references an unknown room.

invalid_attachment = create_spec([])

for room in invalid_attachment["rooms"]:

    if room["id"] == "bathroom_1":

        room["attached_to"] = "unknown_master"


# ============================================================
# 2. SOLVER-LEVEL CONTRADICTIONS
# ============================================================

# Kitchen must be diagonally positioned relative to dining.
# A usable shared boundary becomes impossible.

diagonal_connection = create_spec([

    relationship(
        "left_of", "kitchen_1", "dining_1"
    ),

    relationship(
        "behind", "kitchen_1", "dining_1"
    ),

    relationship(
        "access", "dining_1", "kitchen_1"
    ),
])


# Bathroom must be diagonally positioned relative to master.
# But the attachment requires a shared boundary.

diagonal_bathroom = create_spec([

    relationship(
        "right_of", "bathroom_1", "master_1"
    ),

    relationship(
        "behind", "bathroom_1", "master_1"
    ),
])


# Kitchen and dining are separated horizontally by living.
# Since living has positive width, they cannot touch.

separated_connection = create_spec([

    relationship(
        "left_of", "kitchen_1", "living_1"
    ),

    relationship(
        "left_of", "living_1", "dining_1"
    ),

    relationship(
        "connected", "kitchen_1", "dining_1"
    ),
])


# Garden must be diagonally positioned relative to master.
# Attachment requires a usable perimeter boundary.

diagonal_garden = create_spec([

    relationship(
        "left_of", "garden_1", "master_1"
    ),

    relationship(
        "behind", "garden_1", "master_1"
    ),
])


# ============================================================
# 3. INVALID CASE REGISTRY
# ============================================================

INVALID_CASES = [

    (
        "Opposite horizontal directions",
        opposite_horizontal,
        "MODEL_BUILD_REJECTED",
    ),

    (
        "Opposite vertical directions",
        opposite_vertical,
        "MODEL_BUILD_REJECTED",
    ),

    (
        "Circular directional dependency",
        directional_cycle,
        "MODEL_BUILD_REJECTED",
    ),

    (
        "Unknown attachment parent",
        invalid_attachment,
        "MODEL_BUILD_REJECTED",
    ),

    (
        "Diagonal kitchen-dining connection",
        diagonal_connection,
        "INFEASIBLE",
    ),

    (
        "Diagonal bathroom attachment",
        diagonal_bathroom,
        "INFEASIBLE",
    ),

    (
        "Separated connected rooms",
        separated_connection,
        "INFEASIBLE",
    ),

    (
        "Diagonal garden attachment",
        diagonal_garden,
        "INFEASIBLE",
    ),
]


# ============================================================
# 4. FEASIBLE CONTROL CONFIGURATIONS
# ============================================================

def remove_relationship(
    raw_spec,
    relationship_type,
    source,
    target,
):

    result = deepcopy(raw_spec)

    original_count = len(result["relationships"])

    result["relationships"] = [

        record

        for record in result["relationships"]

        if not (

            record["type"] == relationship_type

            and record["source"] == source

            and record.get("target") == target
        )
    ]

    assert (
        len(result["relationships"])
        == original_count - 1
    ), "Exactly one conflicting relationship must be removed"

    return result


valid_kitchen = remove_relationship(
    diagonal_connection,
    "behind",
    "kitchen_1",
    "dining_1",
)


valid_bathroom = remove_relationship(
    diagonal_bathroom,
    "behind",
    "bathroom_1",
    "master_1",
)


valid_separated = remove_relationship(
    separated_connection,
    "left_of",
    "living_1",
    "dining_1",
)


valid_garden = remove_relationship(
    diagonal_garden,
    "left_of",
    "garden_1",
    "master_1",
)


VALID_CONTROL_CASES = [

    (
        "Kitchen connection after conflict removal",
        valid_kitchen,
    ),

    (
        "Bathroom attachment after conflict removal",
        valid_bathroom,
    ),

    (
        "Separated connection after conflict removal",
        valid_separated,
    ),

    (
        "Garden attachment after conflict removal",
        valid_garden,
    ),
]


# ============================================================
# 5. TEST EXECUTION
# ============================================================

def main():

    print("\n===== IMPOSSIBLE CONNECTIVITY TESTS =====")

    passed = 0

    invalid_reports = []

    valid_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 6. INVALID CONFIGURATION TESTING
    # ========================================================

    for case_name, raw_spec, expected_status in INVALID_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        if response["status"] != expected_status:

            print(json.dumps(response, indent=4))

        check(
            "Impossible configuration not accepted",

            response["success"] is False,
        )

        check(
            f"Expected rejection: {expected_status}",

            response["status"] == expected_status,
        )

        check(
            "No invalid geometry exposed",

            response["geometry_available"] is False,
        )

        solver_status = (
            response.get("solver") or {}
        ).get("status")

        check(
            "No successful solver status",

            solver_status not in {
                "OPTIMAL",
                "FEASIBLE",
            },
        )

        check(
            "Unknown not mistaken for infeasible",

            solver_status != "UNKNOWN",
        )

        check(
            "Not an internal execution failure",

            response["status"] not in {
                "INTERNAL_ERROR",
                "EXECUTION_ERROR",
                "MODEL_INVALID",
                "VERIFICATION_FAILED",
            },
        )

        if expected_status == "INFEASIBLE":

            check(
                "Mathematical infeasibility proven",

                solver_status == "INFEASIBLE",
            )

        else:

            check(
                "No mathematical solution claimed",

                solver_status not in {
                    "OPTIMAL",
                    "FEASIBLE",
                    "INFEASIBLE",
                },
            )

        check(
            "Failure response JSON serializable",

            assert_json_compatible(response),
        )

        check(
            "Original specification unchanged",

            raw_spec == original_spec,
        )

        invalid_reports.append({

            "case": case_name,

            "expected_status": expected_status,

            "actual_status": response["status"],

            "solver_status": solver_status,

            "correctly_rejected": True,

            "geometry_available":
                response["geometry_available"],

            "message": response.get("message"),

            "execution_statistics": (
                response.get("diagnostics") or {}
            ).get("execution_statistics"),
        })

    # ========================================================
    # 7. FEASIBLE CONTROL TESTING
    # ========================================================

    print("\n===== FEASIBLE CONTROL TESTS =====")

    for case_name, raw_spec in VALID_CONTROL_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        response = safely_solve_connectivity_geometry(
            raw_spec,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        if not response["success"]:

            print(json.dumps(response, indent=4))

        check(
            "Corrected configuration accepted",

            response["success"] is True,
        )

        check(
            "Application status SUCCESS",

            response["status"] == "SUCCESS",
        )

        check(
            "Mathematical solution available",

            response["solver"]["status"]
            in {"OPTIMAL", "FEASIBLE"},
        )

        check(
            "Valid geometry available",

            response["geometry_available"] is True,
        )

        rooms = get_exported_rooms(response)

        building = response["geometry"][
            "building"
        ]["geometry_inches"]

        plot = {

            "x": 0,

            "y": 0,

            "width": response["geometry"][
                "plot"
            ]["width"],

            "length": response["geometry"][
                "plot"
            ]["length"],
        }

        check(
            "All requested room identities preserved",

            set(rooms) == {
                room["id"]
                for room in raw_spec["rooms"]
            },
        )

        # Independently verify remaining requirements.

        for record in raw_spec["relationships"]:

            relationship_type = record["type"]

            source = record["source"]

            target = record.get("target")

            if relationship_type in {
                "left_of",
                "right_of",
                "behind",
                "in_front_of",
                "central",
                "located_in",
            }:

                check(
                    f"Remaining direction: {record}",

                    verify_directional_relationship(
                        record,
                        rooms,
                        building,
                        plot,
                    ),
                )

            elif relationship_type in {
                "connected",
                "access",
                "adjacent_to",
            }:

                check(
                    f"Remaining connectivity: {record}",

                    verify_requested_contact(
                        source,
                        target,
                        rooms,
                        building,
                    ),
                )

            else:

                raise ValueError(
                    f"Unexpected relationship: {record}"
                )

        # Ensure original attachments remain satisfied.

        for room in raw_spec["rooms"]:

            parent = room.get("attached_to")

            if parent is None:

                continue

            check(
                f"{room['id']}: attachment preserved",

                rooms[room["id"]]["attached_to"]
                == parent,
            )

            check(
                f"{room['id']}: attachment geometry valid",

                verify_requested_contact(
                    room["id"],
                    parent,
                    rooms,
                    building,
                ),
            )

        check(
            "Mandatory connectivity satisfaction 100%",

            response["verification"][
                "mandatory_connectivity_satisfaction"
            ] == 100.0,
        )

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
            "Response JSON serializable",

            assert_json_compatible(response),
        )

        check(
            "Original specification unchanged",

            raw_spec == original_spec,
        )

        valid_reports.append({

            "case": case_name,

            "status": response["status"],

            "solver_status": response["solver"]["status"],

            "total_rooms": len(rooms),

            "remaining_relationships":
                len(raw_spec["relationships"]),

            "mandatory_connectivity_satisfaction":
                response["verification"][
                    "mandatory_connectivity_satisfaction"
                ],

            "geometry_available":
                response["geometry_available"],

            "execution_statistics": response[
                "diagnostics"
            ].get("execution_statistics"),
        })

    # ========================================================
    # 8. FINAL COVERAGE VERIFICATION
    # ========================================================

    print("\n--- Final coverage ---")

    specification_rejections = sum(

        report["actual_status"] == "MODEL_BUILD_REJECTED"

        for report in invalid_reports
    )

    solver_rejections = sum(

        report["actual_status"] == "INFEASIBLE"

        for report in invalid_reports
    )

    check(
        "All eight impossible cases rejected",

        len(invalid_reports) == 8,
    )

    check(
        "Four specification-level rejections",

        specification_rejections == 4,
    )

    check(
        "Four proven solver-level contradictions",

        solver_rejections == 4,
    )

    check(
        "All four feasible controls accepted",

        len(valid_reports) == 4,
    )

    check(
        "No invalid geometry exposed",

        all(
            not report["geometry_available"]
            for report in invalid_reports
        ),
    )

    check(
        "All corrected configurations have valid geometry",

        all(
            report["geometry_available"]
            for report in valid_reports
        ),
    )

    check(
        "Original solver configuration unchanged",

        TEST_CONFIG == original_config,
    )

    # ========================================================
    # 9. REPORT GENERATION
    # ========================================================

    summary = {

        "version": "1.0",

        "stage": "impossible_connectivity_testing",

        "success": True,

        "invalid_configurations": len(invalid_reports),

        "correctly_rejected": len(invalid_reports),

        "specification_level_rejections":
            specification_rejections,

        "solver_level_rejections":
            solver_rejections,

        "feasible_control_configurations":
            len(valid_reports),

        "feasible_controls_accepted":
            len(valid_reports),

        "invalid_geometry_exposed": 0,

        "false_acceptances": 0,

        "false_rejections": 0,

        "unknown_results": 0,

        "invalid_case_rejection_percentage": 100.0,

        "feasible_control_acceptance_percentage": 100.0,

        "tests_passed": passed,

        "invalid_case_reports": invalid_reports,

        "valid_control_reports": valid_reports,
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
        / "impossible_connectivity_report_v1.json"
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

    print("\n===== IMPOSSIBLE CONNECTIVITY SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll impossible connectivity tests passed!")


if __name__ == "__main__":

    main()

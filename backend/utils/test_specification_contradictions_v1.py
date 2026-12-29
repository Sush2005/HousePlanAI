
"""
Specification-Level Contradiction Tests
=======================================

Stage 4 - Milestone 5 - Step 5.9.5
"""

from copy import deepcopy
from unittest.mock import patch
import json

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
)

from utils.spatial_constraint_solver_v1 import (
    safely_solve_directional_geometry,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_relationship,
    make_spec,
)


# ============================================================
# 1. BASE CONFIGURATION
# ============================================================

MODULE = "utils.spatial_constraint_solver_v1"

BASE_ROOMS = [
    make_room("living_1", "LivingRoom"),
    make_room("master_1", "MasterRoom"),
    make_room("common_1", "CommonRoom"),
    make_room("kitchen_1", "Kitchen"),
    make_room("dining_1", "DiningRoom"),
    make_room("bathroom_1", "Bathroom"),
]


# ============================================================
# 2. TEST HELPERS
# ============================================================

def create_spec(relationships, facing=None):

    specification = make_spec(
        90,
        90,
        deepcopy(BASE_ROOMS),
        deepcopy(relationships),
    )

    if facing is not None:

        specification["plot"]["facing"] = facing

    return specification


def binary(relationship_type, source, target):

    return make_relationship(
        relationship_type,
        source,
        target=target,
    )


def regional(source, location):

    return make_relationship(
        "located_in",
        source,
        location=location,
    )


def get_validation_error(specification):

    try:

        validate_architectural_spec_v2(
            specification
        )

    except ValueError as error:

        return str(error)

    raise AssertionError(
        "Expected specification validation "
        "to reject the input."
    )


# ============================================================
# 3. INVALID SPECIFICATIONS
# ============================================================

INVALID_CASES = [

    (
        "Direct horizontal contradiction",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "left_of",
                "dining_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Three-room horizontal cycle",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "left_of",
                "dining_1",
                "living_1",
            ),
            binary(
                "left_of",
                "living_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Mixed left-right cycle",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "right_of",
                "living_1",
                "dining_1",
            ),
            binary(
                "right_of",
                "kitchen_1",
                "living_1",
            ),
        ]),
    ),

    (
        "Direct vertical contradiction",

        create_spec([
            binary(
                "behind",
                "kitchen_1",
                "living_1",
            ),
            binary(
                "behind",
                "living_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Three-room vertical cycle",

        create_spec([
            binary(
                "behind",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "behind",
                "dining_1",
                "living_1",
            ),
            binary(
                "behind",
                "living_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Mixed front-behind cycle",

        create_spec([
            binary(
                "behind",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "in_front_of",
                "living_1",
                "dining_1",
            ),
            binary(
                "in_front_of",
                "kitchen_1",
                "living_1",
            ),
        ]),
    ),

    (
        "Opposite horizontal regions",

        create_spec([
            regional("master_1", "left"),
            regional("master_1", "right"),
        ]),
    ),

    (
        "Opposite vertical regions",

        create_spec([
            regional("kitchen_1", "front"),
            regional("kitchen_1", "rear"),
        ]),
    ),

    (
        "Opposite corner regions",

        create_spec([
            regional("master_1", "rear_left"),
            regional("master_1", "front_right"),
        ]),
    ),

    (
        "Geographic contradiction",

        create_spec(
            [
                regional("master_1", "southwest"),
                regional("master_1", "northeast"),
            ],
            facing="east",
        ),
    ),

    (
        "Mixed geographic-relative contradiction",

        create_spec(
            [
                regional("master_1", "southwest"),
                regional("master_1", "front_right"),
            ],
            facing="east",
        ),
    ),

    (
        "Ordered sequence contradiction",

        create_spec([
            {
                "type": "ordered_sequence",

                "rooms": [
                    "kitchen_1",
                    "dining_1",
                    "living_1",
                ],

                "direction": "left_to_right",

                "priority": "hard",
            },

            binary(
                "left_of",
                "living_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Self-referencing relationship",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Unknown room reference",

        create_spec([
            binary(
                "behind",
                "kitchen_1",
                "unknown_room",
            ),
        ]),
    ),
]


# ============================================================
# 4. VALID CONTROL SPECIFICATIONS
# ============================================================

VALID_CASES = [

    (
        "Valid horizontal chain",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "left_of",
                "dining_1",
                "living_1",
            ),
        ]),
    ),

    (
        "Equivalent inverse relationships",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "right_of",
                "dining_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Conflicting hard and soft requirements",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),

            {
                "type": "right_of",
                "source": "kitchen_1",
                "target": "dining_1",
                "priority": "soft",
                "weight": 8,
            },
        ]),
    ),

    (
        "Independent horizontal and vertical axes",

        create_spec([
            binary(
                "left_of",
                "kitchen_1",
                "dining_1",
            ),
            binary(
                "behind",
                "dining_1",
                "kitchen_1",
            ),
        ]),
    ),

    (
        "Shared regional boundary",

        create_spec([
            regional("living_1", "left"),
            regional("living_1", "center"),
        ]),
    ),
]


# ============================================================
# 5. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== SPECIFICATION CONTRADICTION "
        "TESTS ====="
    )

    passed = 0

    rejected_summaries = []

    accepted_summaries = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # ========================================================
    # 6. INVALID SPECIFICATION TESTS
    # ========================================================

    for name, raw_spec in INVALID_CASES:

        print(f"\n--- {name} ---")

        specification = deepcopy(raw_spec)

        original = deepcopy(specification)

        validation_error = get_validation_error(
            specification
        )

        check(
            "Direct specification validation rejects input",
            bool(validation_error),
        )

        # Ensure that solver execution is never
        # called for a rejected specification.

        with patch(
            MODULE + ".execute_directional_solver"
        ) as mocked_execution:

            execution = (
                safely_solve_directional_geometry(
                    specification,
                    config=TEST_CONFIG,
                )
            )

        result = execution["result"]

        check(
            "Structured construction rejection",
            result["application_status"]
            == "MODEL_BUILD_REJECTED",
        )

        check(
            "Rejection occurs during construction",
            result["phase"]
            == "model_construction",
        )

        check(
            "Rejected specification not successful",
            not result["success"],
        )

        check(
            "CP-SAT execution never called",
            not mocked_execution.called,
        )

        check(
            "No constructed context returned",
            execution["context"] is None,
        )

        check(
            "No solver object returned",
            execution["solver"] is None,
        )

        check(
            "No misleading CP-SAT status",
            result["solver_status"] is None,
        )

        check(
            "Useful validation error preserved",
            result["error"] is not None
            and result["error"]["type"] == "ValueError"
            and bool(result["error"]["detail"]),
        )

        check(
            "Original specification preserved",
            specification == original,
        )

        rejected_summaries.append({
            "configuration": name,

            "application_status":
                result["application_status"],

            "solver_executed":
                mocked_execution.called,

            "validation_error":
                validation_error,
        })


    # ========================================================
    # 7. VALID CONTROL TESTS
    # ========================================================

    for name, raw_spec in VALID_CASES:

        print(f"\n--- {name} ---")

        specification = deepcopy(raw_spec)

        original = deepcopy(specification)

        validated = (
            validate_architectural_spec_v2(
                specification
            )
        )

        check(
            "Valid specification accepted",
            validated["validation"]["success"],
        )

        execution = (
            safely_solve_directional_geometry(
                specification,
                config=TEST_CONFIG,
            )
        )

        result = execution["result"]

        check(
            "Valid control successfully solved",
            result["success"],
        )

        check(
            "Application status SUCCESS",
            result["application_status"]
            == "SUCCESS",
        )

        check(
            "Valid mathematical solution",
            result["solver_status"]
            in ("OPTIMAL", "FEASIBLE"),
        )

        check(
            "Geometry independently verified",
            result["geometry_verified"],
        )

        check(
            "All mandatory directional relationships verified",
            result[
                "all_hard_relationships_verified"
            ],
        )

        check(
            "Zero hard relationship violations",
            result["execution_result"][
                "verification"
            ]["hard_violation_count"] == 0,
        )

        check(
            "Original specification preserved",
            specification == original,
        )

        if name == (
            "Conflicting hard and soft requirements"
        ):

            check(
                "Soft optimization remains pending",
                result["soft_optimization_pending"],
            )

            check(
                "Conflicting soft requirement deferred",
                result["deferred_requirements"][
                    "soft_directional"
                ] == 1,
            )

        accepted_summaries.append({
            "configuration": name,

            "application_status":
                result["application_status"],

            "solver_status":
                result["solver_status"],

            "geometry_verified":
                result["geometry_verified"],
        })


    # ========================================================
    # 8. FINAL COVERAGE
    # ========================================================

    check(
        "All fourteen invalid configurations rejected",
        len(rejected_summaries) == 14,
    )

    check(
        "All five valid controls accepted",
        len(accepted_summaries) == 5,
    )

    check(
        "No invalid configuration executed",
        all(
            not summary["solver_executed"]

            for summary in rejected_summaries
        ),
    )

    check(
        "All valid controls verified",
        all(
            summary["geometry_verified"]

            for summary in accepted_summaries
        ),
    )

    check(
        "No false rejection among valid controls",
        all(
            summary["application_status"]
            == "SUCCESS"

            for summary in accepted_summaries
        ),
    )

    summary = {
        "rejected_configurations":
            rejected_summaries,

        "accepted_configurations":
            accepted_summaries,
    }

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summary)
        ) == summary,
    )


    # ========================================================
    # 9. FINAL SUMMARY
    # ========================================================

    print(
        "\n===== REJECTED SPECIFICATIONS ====="
    )

    print(
        json.dumps(
            rejected_summaries,
            indent=4,
        )
    )

    print(
        "\n===== ACCEPTED SPECIFICATIONS ====="
    )

    print(
        json.dumps(
            accepted_summaries,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print(
        "Configurations:",
        len(rejected_summaries)
        + len(accepted_summaries),
    )

    print(
        "Invalid configurations rejected:",
        len(rejected_summaries),
    )

    print(
        "Valid configurations accepted:",
        len(accepted_summaries),
    )

    print(
        "Invalid solver executions:",
        sum(
            summary["solver_executed"]

            for summary in rejected_summaries
        ),
    )

    print("Tests passed:", passed)

    print(
        "\nAll specification contradiction "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

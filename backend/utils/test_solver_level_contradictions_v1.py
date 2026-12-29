
"""
Solver-Level Contradiction Tests
================================

Stage 4 - Milestone 5 - Step 5.9.6

Tests specifications that are logically valid
but mathematically infeasible.
"""

from copy import deepcopy
import json

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
)

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    safely_solve_directional_geometry,
    extract_solved_directional_geometry,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_relationship,
    make_spec,
    check_relationship,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def make_exact_room(
    room_id,
    room_type,
    width,
    length,
):

    return {
        "id": room_id,
        "type": room_type,
        "size": "medium",

        "dimensions": {
            "width": width,
            "length": length,
            "unit": "ft",
            "mode": "exact",
            "priority": "hard",
        },
    }


def binary(
    relationship_type,
    source,
    target,
):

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


def create_spec(
    width,
    length,
    living_dimensions=(12, 14),
    kitchen_dimensions=(10, 10),
    bathroom_dimensions=(6, 6),
    relationships=None,
    include_garden=False,
):

    rooms = [

        make_exact_room(
            "living_1",
            "LivingRoom",
            *living_dimensions,
        ),

        make_exact_room(
            "kitchen_1",
            "Kitchen",
            *kitchen_dimensions,
        ),

        make_exact_room(
            "bathroom_1",
            "Bathroom",
            *bathroom_dimensions,
        ),
    ]

    if include_garden:

        rooms.append(
            make_exact_room(
                "garden_1",
                "Garden",
                8,
                10,
            )
        )

    return make_spec(
        width,
        length,
        rooms,
        deepcopy(relationships or []),
    )


# ============================================================
# 2. MATHEMATICALLY INFEASIBLE SPECIFICATIONS
# ============================================================

INVALID_CASES = [

    # --------------------------------------------------------
    # CASE 1: HORIZONTAL SPACE INSUFFICIENT
    # Required width = 18 + 15 = 33 ft
    # Available width = 30 ft
    # --------------------------------------------------------

    (
        "Insufficient horizontal space",

        create_spec(
            30,
            60,

            living_dimensions=(18, 14),
            kitchen_dimensions=(15, 10),

            relationships=[
                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 2: VERTICAL SPACE INSUFFICIENT
    # Required length = 18 + 15 = 33 ft
    # Available length = 30 ft
    # --------------------------------------------------------

    (
        "Insufficient vertical space",

        create_spec(
            60,
            30,

            living_dimensions=(12, 18),
            kitchen_dimensions=(10, 15),

            relationships=[
                binary(
                    "behind",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 3: THREE-ROOM HORIZONTAL CHAIN
    # Required width = 14 + 12 + 6 = 32 ft
    # Available width = 30 ft
    # --------------------------------------------------------

    (
        "Horizontal chain exceeds plot width",

        create_spec(
            30,
            60,

            living_dimensions=(14, 14),
            kitchen_dimensions=(12, 10),

            relationships=[
                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),

                binary(
                    "left_of",
                    "living_1",
                    "bathroom_1",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 4: THREE-ROOM VERTICAL CHAIN
    # Required length = 16 + 12 + 6 = 34 ft
    # Available length = 30 ft
    # --------------------------------------------------------

    (
        "Vertical chain exceeds plot length",

        create_spec(
            60,
            30,

            living_dimensions=(12, 16),
            kitchen_dimensions=(10, 12),

            relationships=[
                binary(
                    "behind",
                    "kitchen_1",
                    "living_1",
                ),

                binary(
                    "behind",
                    "living_1",
                    "bathroom_1",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 5: WIDE ROOM IN LEFT REGION
    # Minimum possible center = 24 / 2 = 12 ft
    # Left region maximum center = 30 / 3 = 10 ft
    # --------------------------------------------------------

    (
        "Wide room cannot occupy left region",

        create_spec(
            30,
            60,

            living_dimensions=(24, 14),

            relationships=[
                regional(
                    "living_1",
                    "left",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 6: LONG ROOM IN REAR REGION
    # Minimum possible center = 24 / 2 = 12 ft
    # Rear region maximum center = 30 / 3 = 10 ft
    # --------------------------------------------------------

    (
        "Long room cannot occupy rear region",

        create_spec(
            60,
            30,

            living_dimensions=(12, 24),

            relationships=[
                regional(
                    "living_1",
                    "rear",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 7: REGIONAL AND DIRECTIONAL CONFLICT
    #
    # Kitchen is in right region.
    # Living room is in left region.
    # Kitchen must also be left of living room.
    # --------------------------------------------------------

    (
        "Regional and horizontal ordering conflict",

        create_spec(
            60,
            60,

            relationships=[
                regional(
                    "kitchen_1",
                    "right",
                ),

                regional(
                    "living_1",
                    "left",
                ),

                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),

    # --------------------------------------------------------
    # CASE 8: OUTDOOR DIRECTIONAL CONFLICT
    #
    # Garden is in left region.
    # Living room is in right region.
    # Garden must also be right of living room.
    # --------------------------------------------------------

    (
        "Outdoor regional ordering conflict",

        create_spec(
            60,
            60,

            include_garden=True,

            relationships=[
                regional(
                    "garden_1",
                    "left",
                ),

                regional(
                    "living_1",
                    "right",
                ),

                binary(
                    "right_of",
                    "garden_1",
                    "living_1",
                ),
            ],
        ),
    ),
]


# ============================================================
# 3. FEASIBLE CONTROL SPECIFICATIONS
# ============================================================

VALID_CASES = [

    # Required width = 18 + 12 = 30 ft

    (
        "Exact horizontal fit",

        create_spec(
            30,
            60,

            living_dimensions=(18, 14),
            kitchen_dimensions=(12, 10),

            relationships=[
                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),

    # Required length = 18 + 12 = 30 ft

    (
        "Exact vertical fit",

        create_spec(
            60,
            30,

            living_dimensions=(12, 18),
            kitchen_dimensions=(10, 12),

            relationships=[
                binary(
                    "behind",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),

    # Required width = 12 + 12 + 6 = 30 ft

    (
        "Exact three-room horizontal fit",

        create_spec(
            30,
            60,

            living_dimensions=(12, 14),
            kitchen_dimensions=(12, 10),

            relationships=[
                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),

                binary(
                    "left_of",
                    "living_1",
                    "bathroom_1",
                ),
            ],
        ),
    ),

    (
        "Compatible regional ordering",

        create_spec(
            60,
            60,

            relationships=[
                regional(
                    "kitchen_1",
                    "left",
                ),

                regional(
                    "living_1",
                    "right",
                ),

                binary(
                    "left_of",
                    "kitchen_1",
                    "living_1",
                ),
            ],
        ),
    ),
]


# ============================================================
# 4. INDEPENDENT RELATIONSHIP VERIFICATION
# ============================================================

def independently_verify(
    specification,
    context,
    geometry,
):

    outdoor_ids = {
        room["id"]

        for room in specification["rooms"]

        if room["type"] in {
            "Garden",
            "Parking",
        }
    }

    return all(
        check_relationship(
            relationship,
            geometry["rectangles"],
            geometry["building"],
            context["plot"],
            outdoor_ids,
        )

        for relationship in specification[
            "relationships"
        ]
    )


# ============================================================
# 5. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== SOLVER-LEVEL CONTRADICTION "
        "TESTS ====="
    )

    passed = 0

    infeasible_summaries = []

    feasible_summaries = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # ========================================================
    # 6. INFEASIBLE CONFIGURATIONS
    # ========================================================

    for name, raw_spec in INVALID_CASES:

        print(f"\n--- {name} ---")

        specification = deepcopy(raw_spec)

        original = deepcopy(specification)

        validated = (
            validate_architectural_spec_v2(
                specification
            )
        )

        check(
            "Specification validation successful",
            validated["validation"]["success"],
        )

        context = build_directional_geometry_model(
            specification,
            config=TEST_CONFIG,
        )

        check(
            "Mathematical model constructed successfully",
            context["directional_model"][
                "initialized"
            ]
            and not context["model"].validate(),
        )

        execution = (
            safely_solve_directional_geometry(
                specification,
                config=TEST_CONFIG,
            )
        )

        result = execution["result"]

        check(
            "Solver-level infeasibility detected",
            result["application_status"]
            == "INFEASIBLE"
            and result["solver_status"]
            == "INFEASIBLE",
        )

        check(
            "CP-SAT execution actually performed",
            execution["context"] is not None
            and execution["solver"] is not None,
        )

        execution_result = result[
            "execution_result"
        ]

        check(
            "Mathematical infeasibility proven",
            execution_result[
                "infeasibility_proven"
            ],
        )

        check(
            "No infeasible solution accepted",
            not result["success"]
            and not execution_result[
                "solution_available"
            ],
        )

        check(
            "Infeasible geometry not certified",
            not result["geometry_verified"]
            and not execution_result[
                "verification_performed"
            ],
        )

        check(
            "Original specification preserved",
            specification == original,
        )

        infeasible_summaries.append({
            "configuration": name,

            "specification_valid": True,

            "model_constructed": True,

            "application_status":
                result["application_status"],

            "solver_status":
                result["solver_status"],

            "infeasibility_proven":
                execution_result[
                    "infeasibility_proven"
                ],
        })


    # ========================================================
    # 7. FEASIBLE CONTROL CONFIGURATIONS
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
            "Control specification accepted",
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
            "Control configuration successfully solved",
            result["success"]
            and result["application_status"]
            == "SUCCESS",
        )

        check(
            "Valid CP-SAT solution",
            result["solver_status"]
            in ("OPTIMAL", "FEASIBLE"),
        )

        context = execution["context"]

        geometry = (
            extract_solved_directional_geometry(
                context,
                execution["solver"],
            )
        )

        check(
            "All original relationships independently satisfied",
            independently_verify(
                specification,
                context,
                geometry,
            ),
        )

        check(
            "All mandatory geometry verified",
            result["geometry_verified"]
            and result[
                "all_mandatory_requirements_verified"
            ],
        )

        check(
            "Original specification preserved",
            specification == original,
        )

        feasible_summaries.append({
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
        "All eight infeasible configurations detected",
        len(infeasible_summaries) == 8
        and all(
            summary["infeasibility_proven"]

            for summary in infeasible_summaries
        ),
    )

    check(
        "All four feasible controls accepted",
        len(feasible_summaries) == 4,
    )

    check(
        "All feasible controls verified",
        all(
            summary["geometry_verified"]

            for summary in feasible_summaries
        ),
    )

    summary = {
        "infeasible_configurations":
            infeasible_summaries,

        "feasible_configurations":
            feasible_summaries,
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
        "\n===== INFEASIBLE CONFIGURATIONS ====="
    )

    print(
        json.dumps(
            infeasible_summaries,
            indent=4,
        )
    )

    print(
        "\n===== FEASIBLE CONFIGURATIONS ====="
    )

    print(
        json.dumps(
            feasible_summaries,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print(
        "Configurations:",
        len(infeasible_summaries)
        + len(feasible_summaries),
    )

    print(
        "Mathematically infeasible configurations:",
        len(infeasible_summaries),
    )

    print(
        "Feasible control configurations:",
        len(feasible_summaries),
    )

    print(
        "False rejections:",
        sum(
            summary["application_status"]
            != "SUCCESS"

            for summary in feasible_summaries
        ),
    )

    print("Tests passed:", passed)

    print(
        "\nAll solver-level contradiction "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

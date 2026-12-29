
"""
Complex Geographic Requirements Tests
=====================================

Stage 4 - Milestone 5 - Step 5.9.4

Tests simultaneous geographic and relative
directional requirements across orientations.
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

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_relationship,
    make_spec,
    check_relationship,
)


# ============================================================
# 1. INDEPENDENT GEOGRAPHIC MAPPING
# ============================================================

EXPECTED_GEOGRAPHIC_MAPPING = {

    "north": {
        "north": "front",
        "south": "rear",
        "east": "left",
        "west": "right",
        "northeast": "front_left",
        "northwest": "front_right",
        "southeast": "rear_left",
        "southwest": "rear_right",
    },

    "south": {
        "north": "rear",
        "south": "front",
        "east": "right",
        "west": "left",
        "northeast": "rear_right",
        "northwest": "rear_left",
        "southeast": "front_right",
        "southwest": "front_left",
    },

    "east": {
        "north": "right",
        "south": "left",
        "east": "front",
        "west": "rear",
        "northeast": "front_right",
        "northwest": "rear_right",
        "southeast": "front_left",
        "southwest": "rear_left",
    },

    "west": {
        "north": "left",
        "south": "right",
        "east": "rear",
        "west": "front",
        "northeast": "rear_left",
        "northwest": "front_left",
        "southeast": "rear_right",
        "southwest": "front_right",
    },
}


# ============================================================
# 2. BASE ROOMS
# ============================================================

BASE_ROOMS = [
    make_room("living_1", "LivingRoom"),
    make_room("master_1", "MasterRoom"),
    make_room("common_1", "CommonRoom"),
    make_room("kitchen_1", "Kitchen"),
    make_room("dining_1", "DiningRoom"),
    make_room("bathroom_1", "Bathroom"),
    make_room("parking_1", "Parking"),
    make_room("garden_1", "Garden"),
]


# ============================================================
# 3. BASE RELATIONSHIPS
# ============================================================

BASE_RELATIONSHIPS = [

    make_relationship(
        "central",
        "living_1",
    ),

    make_relationship(
        "located_in",
        "master_1",
        location="southwest",
    ),

    make_relationship(
        "located_in",
        "common_1",
        location="northwest",
    ),

    make_relationship(
        "located_in",
        "kitchen_1",
        location="southeast",
    ),

    make_relationship(
        "located_in",
        "garden_1",
        location="northeast",
    ),

    make_relationship(
        "located_in",
        "parking_1",
        location="front",
    ),

    make_relationship(
        "right_of",
        "dining_1",
        "kitchen_1",
    ),

    make_relationship(
        "behind",
        "bathroom_1",
        "living_1",
    ),
]


# ============================================================
# 4. TEST HELPERS
# ============================================================

def create_spec(
    facing=None,
    relationships=None,
):

    if relationships is None:

        relationships = BASE_RELATIONSHIPS

    specification = make_spec(
        90,
        90,
        deepcopy(BASE_ROOMS),
        deepcopy(relationships),
    )

    if facing is not None:

        specification["plot"]["facing"] = facing

    return specification


def solve(specification):

    return safely_solve_directional_geometry(
        specification,
        config=TEST_CONFIG,
    )


def independently_normalize_relationship(
    relationship,
    facing,
):

    normalized = deepcopy(relationship)

    if normalized["type"] != "located_in":

        return normalized

    location = normalized["location"]

    mapping = EXPECTED_GEOGRAPHIC_MAPPING[
        facing
    ]

    if location in mapping:

        normalized["location"] = mapping[
            location
        ]

    return normalized


def independently_verify_relationships(
    specification,
    context,
    geometry,
):

    facing = specification["plot"]["facing"]

    outdoor_ids = {
        room["id"]

        for room in specification["rooms"]

        if room["type"] in {
            "Garden",
            "Parking",
        }
    }

    evaluations = []

    for relationship in specification[
        "relationships"
    ]:

        normalized = (
            independently_normalize_relationship(
                relationship,
                facing,
            )
        )

        satisfied = check_relationship(
            normalized,
            geometry["rectangles"],
            geometry["building"],
            context["plot"],
            outdoor_ids,
        )

        evaluations.append({
            "original": relationship,
            "expected_normalized": normalized,
            "satisfied": satisfied,
        })

    return evaluations


# ============================================================
# 5. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== COMPLEX GEOGRAPHIC "
        "REQUIREMENTS TESTS ====="
    )

    passed = 0

    summaries = []

    total_rooms = 0

    total_relationships = 0

    total_violations = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # ========================================================
    # FOUR PLOT ORIENTATIONS
    # ========================================================

    for facing in (
        "north",
        "south",
        "east",
        "west",
    ):

        print(
            f"\n--- {facing.upper()}-FACING PLOT ---"
        )

        specification = create_spec(
            facing=facing
        )

        original = deepcopy(specification)

        execution = solve(specification)

        result = execution["result"]

        check(
            "Safe geographic execution successful",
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

        context = execution["context"]

        check(
            "Plot facing preserved",
            context["plot"]["facing"] == facing,
        )

        geometry = (
            extract_solved_directional_geometry(
                context,
                execution["solver"],
            )
        )

        check(
            "All eight rooms generated",
            set(geometry["rectangles"]) == {
                room["id"]
                for room in specification["rooms"]
            },
        )

        evaluations = (
            independently_verify_relationships(
                specification,
                context,
                geometry,
            )
        )

        violations = [
            evaluation

            for evaluation in evaluations

            if not evaluation["satisfied"]
        ]

        check(
            "Independent geographic checks passed",
            not violations,
        )

        check(
            "All eight relationships evaluated",
            len(evaluations) == 8,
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

        check(
            "Complete geometry verified",
            result["geometry_verified"],
        )

        check(
            "Zero reported hard violations",
            result["execution_result"][
                "verification"
            ]["hard_violation_count"] == 0,
        )

        check(
            "Raw geographic specification preserved",
            specification == original,
        )

        total_rooms += len(
            specification["rooms"]
        )

        total_relationships += len(
            evaluations
        )

        total_violations += len(
            violations
        )

        summaries.append({
            "facing": facing,

            "status": result["solver_status"],

            "rooms": len(
                specification["rooms"]
            ),

            "relationships": len(
                evaluations
            ),

            "violations": len(violations),

            "success": result["success"],
        })


    # ========================================================
    # EQUIVALENT GEOGRAPHIC AND RELATIVE REGIONS
    # ========================================================

    print(
        "\n--- Equivalent geographic "
        "and relative requirements ---"
    )

    relationships = [
        make_relationship(
            "located_in",
            "master_1",
            location="southwest",
        ),

        make_relationship(
            "located_in",
            "master_1",
            location="rear_left",
        ),
    ]

    specification = create_spec(
        facing="east",
        relationships=relationships,
    )

    execution = solve(specification)

    result = execution["result"]

    check(
        "Equivalent requirements accepted",
        result["success"],
    )

    check(
        "Equivalent geometry verified",
        result["geometry_verified"],
    )

    context = execution["context"]

    geometry = extract_solved_directional_geometry(
        context,
        execution["solver"],
    )

    evaluations = (
        independently_verify_relationships(
            specification,
            context,
            geometry,
        )
    )

    check(
        "Both original requirements satisfied",
        all(
            evaluation["satisfied"]
            for evaluation in evaluations
        ),
    )

    check(
        "Equivalent requirements fully verified",
        result[
            "all_hard_relationships_verified"
        ],
    )


    # ========================================================
    # CONTRADICTORY GEOGRAPHIC REGIONS
    # ========================================================

    print(
        "\n--- Contradictory geographic regions ---"
    )

    relationships = [
        make_relationship(
            "located_in",
            "master_1",
            location="southwest",
        ),

        make_relationship(
            "located_in",
            "master_1",
            location="northeast",
        ),
    ]

    for facing in EXPECTED_GEOGRAPHIC_MAPPING:

        specification = create_spec(
            facing=facing,
            relationships=relationships,
        )

        execution = solve(specification)

        result = execution["result"]

        check(
            f"{facing}: contradiction rejected",
            result["application_status"]
            == "MODEL_BUILD_REJECTED",
        )

        check(
            f"{facing}: contradictory model not solved",
            execution["solver"] is None,
        )


    # ========================================================
    # MISSING PLOT ORIENTATION
    # ========================================================

    print(
        "\n--- Missing plot orientation ---"
    )

    specification = create_spec(
        facing=None,
        relationships=[
            make_relationship(
                "located_in",
                "kitchen_1",
                location="southeast",
            ),
        ],
    )

    execution = solve(specification)

    result = execution["result"]

    check(
        "Missing geographic orientation rejected",
        result["application_status"]
        == "MODEL_BUILD_REJECTED",
    )

    check(
        "Missing orientation prevents execution",
        execution["solver"] is None,
    )

    check(
        "Missing orientation not marked successful",
        not result["success"],
    )


    # ========================================================
    # RELATIVE PLACEMENT WITHOUT ORIENTATION
    # ========================================================

    print(
        "\n--- Relative placement without facing ---"
    )

    specification = create_spec(
        facing=None,
        relationships=[
            make_relationship(
                "located_in",
                "kitchen_1",
                location="rear_left",
            ),
        ],
    )

    execution = solve(specification)

    result = execution["result"]

    check(
        "Relative placement needs no facing",
        result["success"],
    )

    check(
        "Relative placement geometry verified",
        result["geometry_verified"],
    )

    check(
        "Relative requirement fully verified",
        result[
            "all_hard_relationships_verified"
        ],
    )


    # ========================================================
    # FINAL COVERAGE
    # ========================================================

    check(
        "All four orientations executed",
        len(summaries) == 4,
    )

    check(
        "All orientations successful",
        all(
            summary["success"]
            for summary in summaries
        ),
    )

    check(
        "Total room accounting",
        total_rooms == 32,
    )

    check(
        "Total relationship accounting",
        total_relationships == 32,
    )

    check(
        "Zero geographic relationship violations",
        total_violations == 0,
    )

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summaries)
        ) == summaries,
    )


    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== GEOGRAPHIC CONFIGURATION SUMMARY ====="
    )

    print(
        json.dumps(
            summaries,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print(
        "Plot orientations:",
        len(summaries),
    )

    print(
        "Room instances:",
        total_rooms,
    )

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
        "\nAll complex geographic "
        "requirement tests passed!"
    )


if __name__ == "__main__":

    main()

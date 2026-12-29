
"""
Inclusive Regional Boundary Tests
=================================

Stage 4 - Milestone 5 - Step 5.9.3

Tests inclusive regional boundaries, shared
corners and integer-grid feasibility.
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    execute_directional_solver,
    extract_solved_directional_geometry,
    safely_solve_directional_geometry,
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
# 1. BASE CONFIGURATION
# ============================================================

BASE_ROOMS = [
    make_room("living_1", "LivingRoom"),
    make_room("master_1", "MasterRoom"),
    make_room("kitchen_1", "Kitchen"),
    make_room("bathroom_1", "Bathroom"),
]


# ============================================================
# 2. TEST HELPERS
# ============================================================

def create_spec(
    locations,
    width=90,
    length=90,
):

    relationships = [
        make_relationship(
            "located_in",
            "living_1",
            location=location,
        )
        for location in locations
    ]

    return make_spec(
        width,
        length,
        deepcopy(BASE_ROOMS),
        relationships,
    )


def create_context(
    locations,
    width=90,
    length=90,
):

    return build_directional_geometry_model(
        create_spec(
            locations,
            width,
            length,
        ),
        config=TEST_CONFIG,
    )


def get_center2(rectangle):

    return {
        "x": (
            2 * rectangle["x"]
            + rectangle["width"]
        ),

        "y": (
            2 * rectangle["y"]
            + rectangle["length"]
        ),
    }


def solve_context(context):

    execution = execute_directional_solver(
        context
    )

    result = execution["result"]

    assert result["success"], result

    geometry = (
        extract_solved_directional_geometry(
            context,
            execution["solver"],
        )
    )

    return result, geometry


def independently_verify_regions(
    context,
    geometry,
    locations,
):

    return all(
        check_relationship(
            make_relationship(
                "located_in",
                "living_1",
                location=location,
            ),
            geometry["rectangles"],
            geometry["building"],
            context["plot"],
            set(),
        )
        for location in locations
    )


# ============================================================
# 3. FEASIBLE SHARED BOUNDARIES
# ============================================================

BOUNDARY_CASES = [
    {
        "name": "Left and center",
        "locations": ["left", "center"],
        "expected_x2": 720,
        "expected_y2": None,
    },

    {
        "name": "Right and center",
        "locations": ["right", "center"],
        "expected_x2": 1440,
        "expected_y2": None,
    },

    {
        "name": "Rear and center",
        "locations": ["rear", "center"],
        "expected_x2": None,
        "expected_y2": 720,
    },

    {
        "name": "Front and center",
        "locations": ["front", "center"],
        "expected_x2": None,
        "expected_y2": 1440,
    },

    {
        "name": "Rear-left and center corner",
        "locations": ["rear_left", "center"],
        "expected_x2": 720,
        "expected_y2": 720,
    },

    {
        "name": "Front-right and center corner",
        "locations": ["front_right", "center"],
        "expected_x2": 1440,
        "expected_y2": 1440,
    },
]


# ============================================================
# 4. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== INCLUSIVE REGIONAL "
        "BOUNDARY TESTS ====="
    )

    passed = 0

    summaries = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )


    # ========================================================
    # FEASIBLE BOUNDARY CONFIGURATIONS
    # ========================================================

    for case in BOUNDARY_CASES:

        print(f"\n--- {case['name']} ---")

        context = create_context(
            case["locations"]
        )

        result, geometry = solve_context(
            context
        )

        living = geometry["rectangles"][
            "living_1"
        ]

        center = get_center2(living)

        check(
            "Shared boundary execution successful",
            result["success"],
        )

        check(
            "Valid CP-SAT solution",
            result["solver_status"]
            in ("OPTIMAL", "FEASIBLE"),
        )

        expected_x2 = case["expected_x2"]

        expected_y2 = case["expected_y2"]

        check(
            "Exact horizontal boundary respected",
            expected_x2 is None
            or center["x"] == expected_x2,
        )

        check(
            "Exact vertical boundary respected",
            expected_y2 is None
            or center["y"] == expected_y2,
        )

        check(
            "Both regions independently satisfied",
            independently_verify_regions(
                context,
                geometry,
                case["locations"],
            ),
        )

        check(
            "Both hard relationships verified",
            result[
                "all_hard_relationships_verified"
            ],
        )

        check(
            "Zero hard directional violations",
            result["verification"][
                "hard_violation_count"
            ] == 0,
        )

        check(
            "Complete geometry verified",
            result["geometry_verified"],
        )

        summaries.append({
            "configuration": case["name"],

            "status": result["solver_status"],

            "center_x_ft": center["x"] / 24,

            "center_y_ft": center["y"] / 24,

            "relationships": case["locations"],

            "success": True,
        })


    # ========================================================
    # CENTER FORCED OUTSIDE SHARED BOUNDARY
    # ========================================================

    print(
        "\n--- Forced boundary violation ---"
    )

    context = create_context(
        ["left", "center"]
    )

    variables = context["room_variables"][
        "living_1"
    ]

    # Required center = 30 ft.
    #
    # Force the center half an inch
    # beyond the shared boundary.

    context["model"].add(
        variables["center_x2"] == 721
    )

    execution = execute_directional_solver(
        context
    )

    result = execution["result"]

    check(
        "Forced boundary violation detected",
        result["solver_status"] == "INFEASIBLE",
    )

    check(
        "Forced violation proven infeasible",
        result["infeasibility_proven"],
    )

    check(
        "No invalid boundary solution returned",
        not result["solution_available"],
    )

    check(
        "Invalid geometry not certified",
        not result["geometry_verified"],
    )

    check(
        "Verification correctly skipped",
        not result["verification_performed"],
    )

    summaries.append({
        "configuration": "Forced boundary violation",
        "status": result["solver_status"],
        "infeasibility_proven": True,
    })


    # ========================================================
    # NON-REPRESENTABLE INTEGER GRID BOUNDARY
    # ========================================================

    print(
        "\n--- Non-representable grid boundary ---"
    )

    # Plot width = 1081 inches.
    #
    # Shared boundary = 1081 / 3 inches.
    #
    # Doubled center coordinate must equal
    # 2162 / 3, which is not an integer.

    context = create_context(
        ["left", "center"],
        width=1081 / 12,
        length=90,
    )

    plot_width = context["plot"]["width"]

    check(
        "Non-divisible plot width preserved",
        plot_width == 1081,
    )

    check(
        "Boundary cannot be represented on grid",
        (2 * plot_width) % 3 != 0,
    )

    execution = execute_directional_solver(
        context
    )

    result = execution["result"]

    check(
        "Grid incompatibility detected",
        result["solver_status"] == "INFEASIBLE",
    )

    check(
        "Grid infeasibility proven",
        result["infeasibility_proven"],
    )

    check(
        "No rounded invalid solution accepted",
        not result["solution_available"],
    )

    check(
        "Grid-incompatible geometry not certified",
        not result["geometry_verified"],
    )

    summaries.append({
        "configuration": "Non-representable grid boundary",
        "status": result["solver_status"],
        "plot_width_inches": plot_width,
        "infeasibility_proven": True,
    })


    # ========================================================
    # SPECIFICATION-LEVEL CONTRADICTION
    # ========================================================

    print(
        "\n--- Opposite regional requirements ---"
    )

    specification = create_spec(
        ["left", "right"]
    )

    original = deepcopy(specification)

    execution = safely_solve_directional_geometry(
        specification,
        config=TEST_CONFIG,
    )

    result = execution["result"]

    check(
        "Opposite regions rejected",
        result["application_status"]
        == "MODEL_BUILD_REJECTED",
    )

    check(
        "Rejection occurs during construction",
        result["phase"] == "model_construction",
    )

    check(
        "Contradictory model not executed",
        execution["solver"] is None,
    )

    check(
        "No misleading CP-SAT status",
        result["solver_status"] is None,
    )

    check(
        "Rejected specification preserved",
        specification == original,
    )

    summaries.append({
        "configuration": "Opposite regional requirements",
        "status": result["application_status"],
    })


    # ========================================================
    # 5. FINAL COVERAGE
    # ========================================================

    feasible_count = sum(
        summary["status"]
        in ("OPTIMAL", "FEASIBLE")
        for summary in summaries
    )

    infeasible_count = sum(
        summary["status"] == "INFEASIBLE"
        for summary in summaries
    )

    rejected_count = sum(
        summary["status"] == "MODEL_BUILD_REJECTED"
        for summary in summaries
    )

    check(
        "All nine configurations tested",
        len(summaries) == 9,
    )

    check(
        "Six feasible boundary configurations",
        feasible_count == 6,
    )

    check(
        "Two solver-level infeasible configurations",
        infeasible_count == 2,
    )

    check(
        "One specification-level rejection",
        rejected_count == 1,
    )

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summaries)
        ) == summaries,
    )


    # ========================================================
    # 6. FINAL SUMMARY
    # ========================================================

    print(
        "\n===== REGIONAL BOUNDARY SUMMARY ====="
    )

    print(
        json.dumps(
            summaries,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print(
        "Configurations:",
        len(summaries),
    )

    print(
        "Feasible configurations:",
        feasible_count,
    )

    print(
        "Solver-level infeasible configurations:",
        infeasible_count,
    )

    print(
        "Specification-level rejections:",
        rejected_count,
    )

    print("Tests passed:", passed)

    print(
        "\nAll inclusive regional boundary "
        "tests passed!"
    )


if __name__ == "__main__":

    main()

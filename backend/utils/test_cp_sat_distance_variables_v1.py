
"""
CP-SAT Distance Variable Tests
Stage 4 - Milestone 7 - Step 7.2.2
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
    create_cp_sat_solver,
    validate_distance_variable_prerequisites,
    canonicalize_distance_pair,
    calculate_distance_variable_domains,
    create_room_pair_distance_variables,
    get_room_pair_distance_summary,
)


TEST_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


LIVING = "living_1"
KITCHEN = "kitchen_1"
DINING = "dining_1"
MASTER = "master_1"


def make_spec():

    return {
        "plot": {
            "width": 60,
            "length": 60,
            "unit": "ft",
        },

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": [
            {
                "id": LIVING,
                "type": "LivingRoom",
                "size": "medium",
            },
            {
                "id": KITCHEN,
                "type": "Kitchen",
                "size": "medium",
            },
            {
                "id": DINING,
                "type": "DiningRoom",
                "size": "medium",
            },
            {
                "id": MASTER,
                "type": "MasterRoom",
                "size": "medium",
            },
        ],

        "relationships": [],
    }


def create_context():

    return build_fundamental_geometry_model(
        make_spec(),
        config=TEST_CONFIG,
    )


def raises_value_error(function):

    try:
        function()

    except ValueError:
        return True

    return False


def fix_rectangle(
    context,
    room_id,
    x,
    y,
    width,
    length,
):

    model = context["model"]

    variables = context[
        "room_variables"
    ][room_id]

    for key, value in {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }.items():

        model.add(
            variables[key] == value
        )


def solve_context(context):

    solver = create_cp_sat_solver(
        TEST_CONFIG
    )

    status = solver.solve(
        context["model"]
    )

    return solver, status


def main():

    print(
        "\n===== CP-SAT DISTANCE VARIABLE TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )

    # ========================================================
    # 1. PREREQUISITE VALIDATION
    # ========================================================

    print("\n===== PREREQUISITE VALIDATION =====")

    context = create_context()

    check(
        "Valid fundamental context accepted",

        validate_distance_variable_prerequisites(
            context
        ) is True,
    )

    for invalid in [
        None,
        [],
        "context",
        {},
    ]:

        check(
            f"Invalid context rejected: {invalid}",

            raises_value_error(
                lambda: (
                    validate_distance_variable_prerequisites(
                        invalid
                    )
                )
            ),
        )

    for key in (
        "model",
        "plot",
        "room_ids",
        "room_variables",
        "constraint_registry",
        "fundamental_model",
    ):

        invalid = dict(context)

        invalid.pop(key)

        check(
            f"Missing prerequisite rejected: {key}",

            raises_value_error(
                lambda: (
                    validate_distance_variable_prerequisites(
                        invalid
                    )
                )
            ),
        )

    # ========================================================
    # 2. CANONICAL ROOM PAIRS
    # ========================================================

    print("\n===== CANONICAL ROOM PAIRS =====")

    pair = canonicalize_distance_pair(
        KITCHEN,
        DINING,
    )

    check(
        "Canonical pair is sorted",

        pair == tuple(
            sorted((KITCHEN, DINING))
        ),
    )

    check(
        "Reversed pair has identical identity",

        pair == canonicalize_distance_pair(
            DINING,
            KITCHEN,
        ),
    )

    check(
        "Canonical pair is immutable",

        isinstance(pair, tuple),
    )

    check(
        "Different room pairs remain distinct",

        pair != canonicalize_distance_pair(
            KITCHEN,
            MASTER,
        ),
    )

    invalid_pairs = [
        (KITCHEN, KITCHEN),
        (None, DINING),
        (KITCHEN, None),
        ("", DINING),
        ("   ", DINING),
        (123, DINING),
        (KITCHEN, []),
    ]

    for source, target in invalid_pairs:

        check(
            f"Invalid pair rejected: {source}, {target}",

            raises_value_error(
                lambda: canonicalize_distance_pair(
                    source,
                    target,
                )
            ),
        )

    # ========================================================
    # 3. DISTANCE VARIABLE DOMAINS
    # ========================================================

    print("\n===== DISTANCE VARIABLE DOMAINS =====")

    domains = calculate_distance_variable_domains(
        context,
        KITCHEN,
        DINING,
    )

    a = context["room_variables"][KITCHEN]
    b = context["room_variables"][DINING]

    expected_horizontal = max(
        0,

        context["plot"]["width"]

        - list(a["width"].proto.domain)[0]

        - list(b["width"].proto.domain)[0],
    )

    expected_vertical = max(
        0,

        context["plot"]["length"]

        - list(a["length"].proto.domain)[0]

        - list(b["length"].proto.domain)[0],
    )

    check(
        "Horizontal gap domain correct",

        domains["horizontal_gap"]
        == [0, expected_horizontal],
    )

    check(
        "Vertical gap domain correct",

        domains["vertical_gap"]
        == [0, expected_vertical],
    )

    check(
        "Total distance domain correct",

        domains["distance"]
        == [
            0,
            expected_horizontal
            + expected_vertical,
        ],
    )

    check(
        "Reversed pair has identical domains",

        domains
        == calculate_distance_variable_domains(
            context,
            DINING,
            KITCHEN,
        ),
    )

    check(
        "Unknown source rejected",

        raises_value_error(
            lambda: calculate_distance_variable_domains(
                context,
                "unknown",
                DINING,
            )
        ),
    )

    check(
        "Unknown target rejected",

        raises_value_error(
            lambda: calculate_distance_variable_domains(
                context,
                KITCHEN,
                "unknown",
            )
        ),
    )

    # ========================================================
    # 4. CREATE DISTANCE VARIABLES
    # ========================================================

    print("\n===== DISTANCE VARIABLE CREATION =====")

    model = context["model"]

    initial_variables = len(
        model.proto.variables
    )

    initial_constraints = len(
        model.proto.constraints
    )

    initial_registry = len(
        context["constraint_registry"]
    )

    record = create_room_pair_distance_variables(
        context,
        KITCHEN,
        DINING,
    )

    check(
        "Exactly three variables added",

        len(model.proto.variables)
        == initial_variables + 3,
    )

    check(
        "Exactly three mathematical constraints added",

        len(model.proto.constraints)
        == initial_constraints + 3,
    )

    check(
        "Exactly three registry records added",

        len(context["constraint_registry"])
        == initial_registry + 3,
    )

    check(
        "Horizontal gap is a CP-SAT integer variable",

        isinstance(
            record["horizontal_gap"],
            cp_model.IntVar,
        ),
    )

    check(
        "Vertical gap is a CP-SAT integer variable",

        isinstance(
            record["vertical_gap"],
            cp_model.IntVar,
        ),
    )

    check(
        "Distance is a CP-SAT integer variable",

        isinstance(
            record["distance"],
            cp_model.IntVar,
        ),
    )

    check(
        "Canonical pair preserved",

        record["canonical_pair"] == pair,
    )

    check(
        "Distance metric correct",

        record["distance_metric"]
        == "manhattan_boundary",
    )

    check(
        "Distance unit correct",

        record["unit"] == "inch",
    )

    check(
        "Distance threshold not falsely implemented",

        record["threshold_constraints_added"]
        is False,
    )

    for key in (
        "horizontal_gap",
        "vertical_gap",
        "distance",
    ):

        check(
            f"{key}: CP-SAT domain correct",

            list(record[key].proto.domain)
            == domains[key],
        )

    check(
        "Three distance definition registry entries",

        all(
            item["category"]
            == "distance_definition"

            for item in context[
                "constraint_registry"
            ][-3:]
        ),
    )

    check(
        "CP-SAT model remains valid",

        model.validate() == "",
    )

    # ========================================================
    # 5. DISTANCE VARIABLE REUSE
    # ========================================================

    print("\n===== DISTANCE VARIABLE REUSE =====")

    same = create_room_pair_distance_variables(
        context,
        KITCHEN,
        DINING,
    )

    reverse = create_room_pair_distance_variables(
        context,
        DINING,
        KITCHEN,
    )

    check(
        "Repeated request reuses original record",

        same is record,
    )

    check(
        "Reversed request reuses original record",

        reverse is record,
    )

    check(
        "Repeated requests add no variables",

        len(model.proto.variables)
        == initial_variables + 3,
    )

    check(
        "Repeated requests add no constraints",

        len(model.proto.constraints)
        == initial_constraints + 3,
    )

    check(
        "Repeated requests add no registry entries",

        len(context["constraint_registry"])
        == initial_registry + 3,
    )

    second = create_room_pair_distance_variables(
        context,
        KITCHEN,
        MASTER,
    )

    check(
        "Different pair creates new record",

        second is not record,
    )

    check(
        "Different pair has unique distance identity",

        second["distance_id"]
        != record["distance_id"],
    )

    check(
        "Two unique pairs add six variables",

        len(model.proto.variables)
        == initial_variables + 6,
    )

    check(
        "Two unique pairs add six constraints",

        len(model.proto.constraints)
        == initial_constraints + 6,
    )

    check(
        "Two unique pairs registered",

        len(
            context["room_pair_distance_variables"]
        ) == 2,
    )

    # ========================================================
    # 6. DISTANCE SUMMARY
    # ========================================================

    print("\n===== DISTANCE SUMMARY =====")

    summary = get_room_pair_distance_summary(
        context
    )

    expected_summary = {
        "total_unique_pairs": 2,

        "total_horizontal_gap_variables": 2,

        "total_vertical_gap_variables": 2,

        "total_distance_variables": 2,

        "total_cp_sat_variables": 6,

        "total_definition_constraints": 6,

        "pair_reuse_enabled": True,

        "distance_definitions_implemented": True,

        "proximity_thresholds_implemented": False,

        "soft_optimization_implemented": False,

        "distance_metric": "manhattan_boundary",

        "unit": "inch",
    }

    for key, expected in expected_summary.items():

        check(
            f"Summary {key} correct",

            summary[key] == expected,
        )

    check(
        "Summary is JSON serializable",

        isinstance(
            json.dumps(
                summary,
                allow_nan=False,
            ),
            str,
        ),
    )

    original_domains = deepcopy(
        record["domains"]
    )

    summary["pairs"][0]["domains"][
        "distance"
    ][0] = 999

    check(
        "Summary protects original domains",

        record["domains"]
        == original_domains,
    )

    empty_summary = (
        get_room_pair_distance_summary(
            create_context()
        )
    )

    check(
        "Empty context has zero distance pairs",

        empty_summary["total_unique_pairs"] == 0,
    )

    check(
        "Empty context has zero distance variables",

        empty_summary["total_cp_sat_variables"] == 0,
    )

    check(
        "Empty context has zero distance constraints",

        empty_summary[
            "total_definition_constraints"
        ] == 0,
    )

    # ========================================================
    # 7. FIXED GEOMETRY SOLVER TESTS
    # ========================================================

    print("\n===== FIXED GEOMETRY SOLVER TESTS =====")

    # All geometry values are integer inches.
    #
    # Kitchen: 10 x 10 ft
    # Dining:  10 x 10 ft

    cases = [
        (
            "Horizontal separation",
            (0, 0, 120, 120),
            (156, 0, 120, 120),
            36,
            0,
        ),
        (
            "Vertical separation",
            (0, 0, 120, 120),
            (0, 144, 120, 120),
            0,
            24,
        ),
        (
            "Diagonal separation",
            (0, 0, 120, 120),
            (156, 144, 120, 120),
            36,
            24,
        ),
        (
            "Shared vertical wall",
            (0, 0, 120, 120),
            (120, 0, 120, 120),
            0,
            0,
        ),
        (
            "Shared horizontal wall",
            (0, 0, 120, 120),
            (0, 120, 120, 120),
            0,
            0,
        ),
        (
            "Corner contact",
            (0, 0, 120, 120),
            (120, 120, 120, 120),
            0,
            0,
        ),
        (
            "Reversed horizontal placement",
            (156, 0, 120, 120),
            (0, 0, 120, 120),
            36,
            0,
        ),
        (
            "Reversed vertical placement",
            (0, 144, 120, 120),
            (0, 0, 120, 120),
            0,
            24,
        ),
        (
            "Single-inch diagonal gaps",
            (0, 0, 120, 120),
            (121, 121, 120, 120),
            1,
            1,
        ),
    ]

    for name, rect_a, rect_b, dx, dy in cases:

        case_context = create_context()

        variables = (
            create_room_pair_distance_variables(
                case_context,
                KITCHEN,
                DINING,
            )
        )

        fix_rectangle(
            case_context,
            KITCHEN,
            *rect_a,
        )

        fix_rectangle(
            case_context,
            DINING,
            *rect_b,
        )

        check(
            f"{name}: model valid",

            case_context["model"].validate()
            == "",
        )

        solver, status = solve_context(
            case_context
        )

        check(
            f"{name}: solution available",

            status in (
                cp_model.OPTIMAL,
                cp_model.FEASIBLE,
            ),
        )

        check(
            f"{name}: horizontal gap correct",

            solver.value(
                variables["horizontal_gap"]
            ) == dx,
        )

        check(
            f"{name}: vertical gap correct",

            solver.value(
                variables["vertical_gap"]
            ) == dy,
        )

        check(
            f"{name}: total distance correct",

            solver.value(
                variables["distance"]
            ) == dx + dy,
        )

        check(
            f"{name}: exact distance identity",

            solver.value(
                variables["distance"]
            )

            == solver.value(
                variables["horizontal_gap"]
            )

            + solver.value(
                variables["vertical_gap"]
            ),
        )

    # ========================================================
    # 8. EXACT ENCODING NEGATIVE TESTS
    # ========================================================

    print("\n===== EXACT ENCODING NEGATIVE TESTS =====")

    # The true distance is 60 inches.
    # The solver must not be able to report
    # any different value.

    for incorrect_distance in (
        0,
        59,
        61,
        120,
    ):

        case_context = create_context()

        variables = (
            create_room_pair_distance_variables(
                case_context,
                KITCHEN,
                DINING,
            )
        )

        fix_rectangle(
            case_context,
            KITCHEN,
            0, 0, 120, 120,
        )

        fix_rectangle(
            case_context,
            DINING,
            156, 144, 120, 120,
        )

        case_context["model"].add(
            variables["distance"]
            == incorrect_distance
        )

        solver, status = solve_context(
            case_context
        )

        check(
            f"Incorrect distance "
            f"{incorrect_distance} rejected",

            status == cp_model.INFEASIBLE,
        )

    # Positive control for the negative tests.

    case_context = create_context()

    variables = create_room_pair_distance_variables(
        case_context,
        KITCHEN,
        DINING,
    )

    fix_rectangle(
        case_context,
        KITCHEN,
        0, 0, 120, 120,
    )

    fix_rectangle(
        case_context,
        DINING,
        156, 144, 120, 120,
    )

    case_context["model"].add(
        variables["distance"] == 60
    )

    solver, status = solve_context(
        case_context
    )

    check(
        "Correct fixed distance remains feasible",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    check(
        "Correct fixed distance is exactly 60 inches",

        solver.value(
            variables["distance"]
        ) == 60,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== CP-SAT DISTANCE VARIABLE SUMMARY ====="
    )

    print(
        json.dumps(
            {
                "version": "1.0",

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",

                "variables_per_unique_pair":
                    3,

                "definition_constraints_per_pair":
                    3,

                "pair_reuse_enabled":
                    True,

                "fixed_geometry_configurations":
                    len(cases),

                "incorrect_distance_cases_rejected":
                    4,

                "distance_encoding_implemented":
                    True,

                "proximity_thresholds_implemented":
                    False,

                "soft_optimization_implemented":
                    False,

                "tests_passed":
                    passed,
            },
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll CP-SAT distance variable tests passed!"
    )


if __name__ == "__main__":

    main()

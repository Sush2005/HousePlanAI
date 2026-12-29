
"""
Consolidated Between Constraint Tests

Stage 4 - Milestone 7 - Step 7.5
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (

    validate_hard_between_relationship,

    get_between_placement_alternatives,

    add_hard_between_constraint,

    add_all_hard_between_constraints,

    evaluate_between_requirement,

    verify_between_geometry,

    verify_between_constraint_coverage,

    verify_solved_hard_between_constraints,

    get_between_constraint_summary,

    build_connectivity_geometry_model,

    prepare_advanced_relationship,

    add_all_hard_proximity_constraints,

    verify_solved_hard_far_from_constraints,

    verify_solved_hard_near_constraints,

    verify_combined_connectivity_solution,

    create_cp_sat_solver,
)

from utils.test_cp_sat_distance_variables_v1 import (

    create_context,

    fix_rectangle,

    solve_context,

    raises_value_error,
)


FEASIBLE = (
    cp_model.OPTIMAL,
    cp_model.FEASIBLE,
)

SOURCE = "dining_1"

TARGET_A = "kitchen_1"

TARGET_B = "master_1"


def make_between(
    axis="either",
    source=SOURCE,
    targets=None,
):

    if targets is None:

        targets = [TARGET_A, TARGET_B]

    return {

        "type": "between",

        "source": source,

        "targets": deepcopy(targets),

        "priority": "hard",

        "axis": axis,
    }


def rectangle(x, y, width=144, length=144):

    return {

        "x": x,

        "y": y,

        "width": width,

        "length": length,

        "unit": "inch",
    }


def get_model_counts(context):

    return (

        len(context["model"].proto.variables),

        len(context["model"].proto.constraints),

        len(context["constraint_registry"]),
    )


def make_geometry(first, middle, last):

    return {

        TARGET_A: rectangle(*first),

        SOURCE: rectangle(*middle),

        TARGET_B: rectangle(*last),
    }


def fix_geometry(context, rectangles):

    for room_id, room in rectangles.items():

        fix_rectangle(

            context,

            room_id,

            room["x"],

            room["y"],

            room["width"],

            room["length"],
        )


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. VALIDATION
    # ========================================================

    print("\n===== VALIDATION =====")

    context = create_context()

    for axis in ("horizontal", "vertical", "either"):

        check(

            f"Valid {axis} relationship accepted",

            validate_hard_between_relationship(

                context,

                make_between(axis),
            ),
        )

    invalid_changes = [

        {"type": "near"},

        {"priority": "soft"},

        {"weight": 5},

        {"source": "unknown"},

        {"targets": ["unknown", TARGET_B]},

        {"targets": [TARGET_A]},

        {"targets": [TARGET_A, TARGET_B, SOURCE]},

        {"targets": [TARGET_A, TARGET_A]},

        {"targets": [SOURCE, TARGET_A]},

        {"targets": "kitchen_1"},

        {"axis": "diagonal"},

        {"axis": None},
    ]

    for index, changes in enumerate(invalid_changes, 1):

        relationship = make_between()

        relationship.update(changes)

        check(

            f"Invalid relationship {index} rejected",

            raises_value_error(

                lambda: validate_hard_between_relationship(

                    context,

                    relationship,
                )
            ),
        )

    # ========================================================
    # 2. ALTERNATIVE GENERATION
    # ========================================================

    print("\n===== PLACEMENT ALTERNATIVES =====")

    for axis, expected in [

        ("horizontal", 2),

        ("vertical", 2),

        ("either", 4),
    ]:

        alternatives = (
            get_between_placement_alternatives(
                make_between(axis)
            )
        )

        check(

            f"{axis}: correct alternative count",

            len(alternatives) == expected,
        )

        check(

            f"{axis}: source preserved as middle room",

            all(

                alternative["middle"] == SOURCE

                for alternative in alternatives
            ),
        )

    # ========================================================
    # 3. MATHEMATICAL MODEL CREATION
    # ========================================================

    print("\n===== MODEL CREATION =====")

    for axis, expected in [

        ("horizontal", 2),

        ("vertical", 2),

        ("either", 4),
    ]:

        context = create_context()

        relationship = make_between(axis)

        original = deepcopy(relationship)

        before = get_model_counts(context)

        record = add_hard_between_constraint(

            context,

            relationship,
        )

        after = get_model_counts(context)

        check(

            f"{axis}: correct Boolean variable count",

            after[0] - before[0] == expected,
        )

        check(

            f"{axis}: correct mathematical constraint count",

            after[1] - before[1] == 6 * expected + 1,
        )

        check(

            f"{axis}: one semantic record created",

            after[2] - before[2] == 1,
        )

        check(

            f"{axis}: original relationship unchanged",

            relationship == original,
        )

        check(

            f"{axis}: no adjacency falsely required",

            not record["requires_adjacency"],
        )

        check(

            f"{axis}: model remains valid",

            context["model"].validate() == "",
        )

    # ========================================================
    # 4. FIXED GEOMETRY CONFIGURATIONS
    # ========================================================

    print("\n===== FIXED GEOMETRY =====")

    horizontal = make_geometry(

        (0, 0),

        (168, 0),

        (336, 0),
    )

    horizontal_reverse = make_geometry(

        (336, 0),

        (168, 0),

        (0, 0),
    )

    vertical = make_geometry(

        (0, 0),

        (0, 168),

        (0, 336),
    )

    vertical_reverse = make_geometry(

        (0, 336),

        (0, 168),

        (0, 0),
    )

    diagonal = make_geometry(

        (0, 0),

        (168, 168),

        (336, 0),
    )

    outside = make_geometry(

        (0, 0),

        (336, 0),

        (168, 0),
    )

    touching = make_geometry(

        (0, 0),

        (144, 0),

        (288, 0),
    )

    one_inch_overlap = make_geometry(

        (0, 0),

        (168, 143),

        (336, 0),
    )

    zero_overlap = make_geometry(

        (0, 0),

        (168, 144),

        (336, 0),
    )

    vertical_one_inch_overlap = make_geometry(

        (0, 0),

        (143, 168),

        (0, 336),
    )

    fixed_cases = [

        ("Horizontal forward",
         "horizontal", horizontal, True),

        ("Horizontal reverse",
         "horizontal", horizontal_reverse, True),

        ("Vertical forward",
         "vertical", vertical, True),

        ("Vertical reverse",
         "vertical", vertical_reverse, True),

        ("Either selects horizontal",
         "either", horizontal, True),

        ("Either selects vertical",
         "either", vertical, True),

        ("Wrong horizontal axis",
         "horizontal", vertical, False),

        ("Wrong vertical axis",
         "vertical", horizontal, False),

        ("Diagonal placement",
         "either", diagonal, False),

        ("Source outside targets",
         "horizontal", outside, False),

        ("Touching boundaries",
         "horizontal", touching, True),

        ("One-inch projection overlap",
         "horizontal", one_inch_overlap, True),

        ("Zero projection overlap",
         "horizontal", zero_overlap, False),

        ("Vertical one-inch overlap",
         "vertical", vertical_one_inch_overlap, True),
    ]

    for name, axis, geometry, expected in fixed_cases:

        context = create_context()

        relationship = make_between(axis)

        add_hard_between_constraint(

            context,

            relationship,
        )

        fix_geometry(context, geometry)

        solver, status = solve_context(context)

        independent = evaluate_between_requirement(

            geometry,

            relationship,
        )

        check(

            f"{name}: independent geometry result",

            independent["satisfied"] == expected,
        )

        if expected:

            check(

                f"{name}: feasible",

                status in FEASIBLE,
            )

            report = (
                verify_solved_hard_between_constraints(

                    context,

                    solver,
                )
            )

            check(

                f"{name}: solved verification succeeds",

                report["success"],
            )

            check(

                f"{name}: selected alternative verified",

                report["selected_alternatives_verified"],
            )

        else:

            check(

                f"{name}: infeasibility proven",

                status == cp_model.INFEASIBLE,
            )

    # ========================================================
    # 5. DYNAMIC AXIS SELECTION
    # ========================================================

    print("\n===== DYNAMIC AXIS SELECTION =====")

    for axis in ("horizontal", "vertical", "either"):

        context = create_context()

        add_hard_between_constraint(

            context,

            make_between(axis),
        )

        solver, status = solve_context(context)

        check(

            f"{axis}: dynamic solution available",

            status in FEASIBLE,
        )

        report = verify_solved_hard_between_constraints(

            context,

            solver,
        )

        check(

            f"{axis}: dynamic geometry verified",

            report["success"],
        )

        check(

            f"{axis}: exactly one alternative selected",

            len(

                report["selections"][0][
                    "active_alternatives"
                ]
            ) == 1,
        )

    # ========================================================
    # 6. MULTIPLE BETWEEN REQUIREMENTS
    # ========================================================

    print("\n===== BATCH ENFORCEMENT =====")

    context = create_context()

    requirements = [

        make_between("horizontal"),

        make_between(

            "horizontal",

            source="master_1",

            targets=["dining_1", "living_1"],
        ),
    ]

    information = add_all_hard_between_constraints(

        context,

        requirements,
    )

    check(

        "Both requirements preserved",

        information["total_requirements"] == 2,
    )

    check(

        "Four Boolean variables created",

        information["total_boolean_variables"] == 4,
    )

    check(

        "Twenty-six mathematical constraints created",

        information["total_mathematical_constraints"] == 26,
    )

    solver, status = solve_context(context)

    check(

        "Multiple between requirements feasible",

        status in FEASIBLE,
    )

    report = verify_solved_hard_between_constraints(

        context,

        solver,

        requirements,
    )

    check(

        "Batch verification succeeds",

        report["success"],
    )

    check(

        "Both original requirements satisfied",

        report["satisfied_requirements"] == 2,
    )

    summary = get_between_constraint_summary(context)

    check(

        "Summary reports both requirements",

        summary["total_hard_between_requirements"] == 2,
    )

    check(

        "Summary is JSON serializable",

        isinstance(json.dumps(summary), str),
    )

    # ========================================================
    # 7. INITIALIZATION SAFETY
    # ========================================================

    print("\n===== INITIALIZATION SAFETY =====")

    before = get_model_counts(context)

    check(

        "Repeated batch rejected",

        raises_value_error(

            lambda: add_all_hard_between_constraints(

                context,

                requirements,
            )
        ),
    )

    check(

        "Individual after batch rejected",

        raises_value_error(

            lambda: add_hard_between_constraint(

                context,

                make_between(),
            )
        ),
    )

    check(

        "Rejected operations do not mutate model",

        get_model_counts(context) == before,
    )

    context = create_context()

    before = get_model_counts(context)

    check(

        "Partially invalid batch rejected",

        raises_value_error(

            lambda: add_all_hard_between_constraints(

                context,

                [
                    make_between(),

                    make_between("diagonal"),
                ],
            )
        ),
    )

    check(

        "Invalid batch leaves model unchanged",

        get_model_counts(context) == before,
    )

    context = create_context()

    add_hard_between_constraint(

        context,

        make_between(),
    )

    check(

        "Batch after individual rejected",

        raises_value_error(

            lambda: add_all_hard_between_constraints(

                context,

                requirements,
            )
        ),
    )

    # ========================================================
    # 8. CORRUPTED GEOMETRY AND REGISTRY
    # ========================================================

    print("\n===== INDEPENDENT VERIFICATION =====")

    report = verify_between_geometry(

        {},

        [make_between()],
    )

    check(

        "Missing room geometry rejected",

        not report["success"],
    )

    corrupted = deepcopy(horizontal)

    corrupted[SOURCE]["width"] = -10

    report = verify_between_geometry(

        corrupted,

        [make_between()],
    )

    check(

        "Invalid room dimensions rejected",

        not report["success"],
    )

    context = create_context()

    add_all_hard_between_constraints(

        context,

        requirements,
    )

    report = verify_between_constraint_coverage(

        context,

        requirements,
    )

    check(

        "Original registry coverage valid",

        report["success"],
    )

    record = next(

        record

        for record in context["constraint_registry"]

        if record.get("category") == "between_relationship"
    )

    record["axis"] = "vertical"

    report = verify_between_constraint_coverage(

        context,

        requirements,
    )

    check(

        "Corrupted axis metadata detected",

        not report["success"],
    )

    context = create_context()

    add_all_hard_between_constraints(

        context,

        requirements,
    )

    context["constraint_registry"] = [

        record

        for record in context["constraint_registry"]

        if record.get("category") != "between_relationship"
    ]

    report = verify_between_constraint_coverage(

        context,

        requirements,
    )

    check(

        "Missing semantic records detected",

        not report["success"],
    )

    # ========================================================
    # 9. CONTRADICTORY BETWEEN REQUIREMENTS
    # ========================================================

    print("\n===== CONTRADICTORY REQUIREMENTS =====")

    context = create_context()

    add_all_hard_between_constraints(

        context,

        [

            make_between("horizontal"),

            make_between(

                "horizontal",

                source=TARGET_A,

                targets=[SOURCE, TARGET_B],
            ),
        ],
    )

    solver, status = solve_context(context)

    check(

        "Two different middle rooms in same triple rejected",

        status == cp_model.INFEASIBLE,
    )

    # ========================================================
    # 10. EMPTY BATCH
    # ========================================================

    print("\n===== EMPTY BATCH =====")

    context = create_context()

    before = get_model_counts(context)

    information = add_all_hard_between_constraints(

        context,

        [],
    )

    check(

        "Empty batch initialized",

        information["initialized"],
    )

    check(

        "Empty batch adds no model objects",

        get_model_counts(context) == before,
    )

    solver, status = solve_context(context)

    check(

        "Empty batch solution available",

        status in FEASIBLE,
    )

    report = verify_solved_hard_between_constraints(

        context,

        solver,
    )

    check(

        "Empty batch verification succeeds",

        report["success"],
    )

    # ========================================================
    # 11. RESIDENTIAL INTEGRATION
    # ========================================================

    print("\n===== RESIDENTIAL INTEGRATION =====")

    residential_cases = [

        ("Horizontal pooja placement", "horizontal"),

        ("Vertical pooja placement", "vertical"),

        ("Automatic axis selection", "either"),
    ]

    for name, axis in residential_cases:

        raw_spec = {

            "plot": {

                "width": 60,

                "length": 70,

                "unit": "ft",
            },

            "building": {

                "total_floors": 1,

                "floor_level": 0,
            },

            "house_type": "custom",

            "rooms": [

                {
                    "id": "living_1",
                    "type": "LivingRoom",
                    "size": "medium",
                },

                {
                    "id": "master_1",
                    "type": "MasterRoom",
                    "size": "medium",
                },

                {
                    "id": "kitchen_1",
                    "type": "Kitchen",
                    "size": "medium",
                },

                {
                    "id": "dining_1",
                    "type": "DiningRoom",
                    "size": "medium",
                },

                {
                    "id": "bath_1",
                    "type": "Bathroom",
                    "size": "medium",
                },

                {
                    "id": "pooja_1",
                    "type": "PoojaRoom",
                    "size": "medium",
                },

                {
                    "id": "attached_bath",
                    "type": "Bathroom",
                    "size": "small",
                    "attached_to": "master_1",
                },

                {
                    "id": "garden_1",
                    "type": "Garden",
                    "size": "medium",
                },

                {
                    "id": "parking_1",
                    "type": "Parking",
                    "size": "medium",
                },
            ],

            "relationships": [

                {

                    "type": "between",

                    "source": "pooja_1",

                    "targets": [
                        "bath_1",
                        "kitchen_1",
                    ],

                    "axis": axis,

                    "priority": "hard",
                },

                {

                    "type": "near",

                    "source": "kitchen_1",

                    "target": "dining_1",

                    "distance": 3,

                    "unit": "ft",

                    "priority": "hard",
                },

                {

                    "type": "far_from",

                    "source": "master_1",

                    "target": "kitchen_1",

                    "distance": 5,

                    "unit": "ft",

                    "priority": "hard",
                },

                {

                    "type": "located_in",

                    "source": "parking_1",

                    "location": "front",

                    "priority": "hard",
                },

                {

                    "type": "between",

                    "source": "dining_1",

                    "targets": [
                        "living_1",
                        "kitchen_1",
                    ],

                    "axis": "either",

                    "priority": "soft",

                    "weight": 7,
                },
            ],
        }

        context = build_connectivity_geometry_model(

            raw_spec,

            config={

                "timeout_seconds": 60.0,

                "num_search_workers": 1,

                "random_seed": 42,
            },
        )

        prepared = context[
            "prepared_inputs"
        ]["relationships"]

        available_ids = set(context["room_ids"])

        advanced = [

            prepare_advanced_relationship(

                relationship,

                available_ids,
            )

            for relationship in prepared["hard"]

            if relationship["type"] in {

                "near",

                "far_from",

                "between",
            }
        ]

        near_requirements = [

            relationship

            for relationship in advanced

            if relationship["type"] == "near"
        ]

        far_requirements = [

            relationship

            for relationship in advanced

            if relationship["type"] == "far_from"
        ]

        between_requirements = [

            relationship

            for relationship in advanced

            if relationship["type"] == "between"
        ]

        add_all_hard_proximity_constraints(

            context,

            near_requirements,

            far_requirements,
        )

        add_all_hard_between_constraints(

            context,

            between_requirements,
        )

        solver = create_cp_sat_solver(
            context["config"]
        )

        status = solver.solve(context["model"])

        check(

            f"{name}: residential solution available",

            status in FEASIBLE,
        )

        connectivity = verify_combined_connectivity_solution(

            context,

            solver,
        )

        check(

            f"{name}: fundamental geometry verified",

            connectivity["fundamental_verified"],
        )

        check(

            f"{name}: directional geometry verified",

            connectivity["directional_verified"],
        )

        check(

            f"{name}: mandatory connectivity verified",

            connectivity["mandatory_connectivity_verified"],
        )

        near_report = verify_solved_hard_near_constraints(

            context,

            solver,

            near_requirements,
        )

        check(

            f"{name}: near requirements satisfied",

            near_report["success"],
        )

        far_report = verify_solved_hard_far_from_constraints(

            context,

            solver,

            far_requirements,
        )

        check(

            f"{name}: far-from requirements satisfied",

            far_report["success"],
        )

        between_report = verify_solved_hard_between_constraints(

            context,

            solver,

            between_requirements,
        )

        check(

            f"{name}: between requirements satisfied",

            between_report["success"],
        )

        check(

            f"{name}: selected arrangement verified",

            between_report["selected_alternatives_verified"],
        )

        check(

            f"{name}: soft between not enforced as hard",

            between_report["total_requirements"] == 1,
        )

        print(

            "Selected arrangement:",

            between_report["selections"][0][
                "active_alternatives"
            ],
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== BETWEEN CONSTRAINT SUMMARY =====")

    print(json.dumps({

        "version": "1.0",

        "horizontal_enforcement_verified": True,

        "vertical_enforcement_verified": True,

        "automatic_axis_selection_verified": True,

        "projection_overlap_verified": True,

        "batch_enforcement_verified": True,

        "independent_geometry_verified": True,

        "registry_coverage_verified": True,

        "selected_alternatives_verified": True,

        "contradictory_requirements_verified": True,

        "near_far_compatibility_verified": True,

        "residential_integration_verified": True,

        "fixed_geometry_cases": len(fixed_cases),

        "residential_cases": len(residential_cases),

        "minimum_projection_overlap_inches": 1,

        "soft_optimization_implemented": False,

        "tests_passed": passed,

    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll between constraint tests passed!")


if __name__ == "__main__":

    main()

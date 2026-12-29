
"""
Consolidated Far-From Constraint Tests

Stage 4 - Milestone 7 - Step 7.4
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (

    validate_hard_far_from_relationship,

    add_hard_far_from_constraint,

    group_hard_far_from_relationships,

    add_all_hard_far_from_constraints,

    get_far_from_constraint_summary,

    verify_far_from_geometry,

    verify_far_from_constraint_coverage,

    verify_solved_hard_far_from_constraints,

    analyze_hard_proximity_compatibility,

    add_all_hard_proximity_constraints,

    create_room_pair_distance_variables,

    extract_solved_room_pair_distance,

    build_connectivity_geometry_model,

    prepare_advanced_relationship,

    create_cp_sat_solver,

    verify_combined_connectivity_solution,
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


def make_far(
    source="kitchen_1",
    target="dining_1",
    distance=120,
    distance_source="explicit",
):

    return {

        "type": "far_from",

        "source": source,

        "target": target,

        "priority": "hard",

        "category": "proximity",

        "distance": distance,

        "distance_unit": "inch",

        "distance_metric": "manhattan_boundary",

        "distance_operator": ">=",

        "distance_source": distance_source,
    }


def make_near(distance):

    relationship = make_far(distance=distance)

    relationship["type"] = "near"

    relationship["distance_operator"] = "<="

    return relationship


def get_model_counts(context):

    return (

        len(context["model"].proto.variables),

        len(context["model"].proto.constraints),

        len(context["constraint_registry"]),
    )


def fix_pair(context, gap):

    fix_rectangle(

        context,

        "kitchen_1",

        0, 0, 120, 120,
    )

    fix_rectangle(

        context,

        "dining_1",

        120 + gap, 0, 120, 120,
    )


def make_rectangle(x, y, width, length):

    return {

        "x": x,

        "y": y,

        "width": width,

        "length": length,

        "unit": "inch",
    }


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

    check(

        "Valid far-from relationship",

        validate_hard_far_from_relationship(
            context,
            make_far(),
        ) is True,
    )

    invalid_changes = [

        {"type": "near"},

        {"priority": "soft"},

        {"weight": 5},

        {"source": "unknown"},

        {"target": "unknown"},

        {"target": "kitchen_1"},

        {"distance": -1},

        {"distance": 1.5},

        {"distance": True},

        {"distance": "120"},

        {"distance_unit": "ft"},

        {"distance_metric": "euclidean"},

        {"distance_operator": "<="},

        {"distance_source": "unknown"},

        {"distance_source": "default", "distance": 60},
    ]

    for index, changes in enumerate(invalid_changes, 1):

        relationship = make_far()

        relationship.update(changes)

        check(

            f"Invalid relationship {index} rejected",

            raises_value_error(

                lambda: validate_hard_far_from_relationship(

                    context,

                    relationship,
                )
            ),
        )

    # ========================================================
    # 2. INDIVIDUAL ENFORCEMENT
    # ========================================================

    print("\n===== INDIVIDUAL ENFORCEMENT =====")

    context = create_context()

    before = get_model_counts(context)

    relationship = make_far()

    original = deepcopy(relationship)

    record = add_hard_far_from_constraint(

        context,

        relationship,
    )

    after = get_model_counts(context)

    check("Three distance variables created",

          after[0] - before[0] == 3)

    check("Four mathematical constraints created",

          after[1] - before[1] == 4)

    check("Minimum distance preserved",

          record["minimum_distance"] == 120)

    check("Original relationship unchanged",

          relationship == original)

    check("Model remains valid",

          context["model"].validate() == "")

    # ========================================================
    # 3. FIXED GEOMETRY AND BOUNDARIES
    # ========================================================

    print("\n===== FIXED GEOMETRY =====")

    fixed_cases = [

        # Actual gap, minimum gap, expected feasibility

        (0, 0, True),

        (0, 1, False),

        (1, 1, True),

        (35, 36, False),

        (36, 36, True),

        (37, 36, True),

        (119, 120, False),

        (120, 120, True),

        (121, 120, True),

        (240, 120, True),
    ]

    for actual, minimum, expected in fixed_cases:

        context = create_context()

        add_hard_far_from_constraint(

            context,

            make_far(distance=minimum),
        )

        fix_pair(context, actual)

        solver, status = solve_context(context)

        if expected:

            check(

                f"Gap {actual}, minimum {minimum}: feasible",

                status in FEASIBLE,
            )

            report = verify_solved_hard_far_from_constraints(

                context,

                solver,
            )

            check(

                "Independent far-from verification succeeds",

                report["success"],
            )

            distance = extract_solved_room_pair_distance(

                context,

                solver,

                "kitchen_1",

                "dining_1",
            )

            check(

                "Actual distance correctly measured",

                distance["distance"] == actual,
            )

        else:

            check(

                f"Gap {actual}, minimum {minimum}: infeasible",

                status == cp_model.INFEASIBLE,
            )

    # ========================================================
    # 4. BATCH GROUPING
    # ========================================================

    print("\n===== BATCH GROUPING =====")

    context = create_context()

    requirements = [

        make_far(distance=60),

        make_far(

            source="dining_1",

            target="kitchen_1",

            distance=120,
        ),

        make_far(distance=96),
    ]

    groups = group_hard_far_from_relationships(

        context,

        requirements,
    )

    check("Reversed pairs grouped together",

          len(groups) == 1)

    check("Strictest minimum is 120 inches",

          groups[0]["effective_minimum_distance"] == 120)

    information = add_all_hard_far_from_constraints(

        context,

        requirements,
    )

    check("Three original requirements preserved",

          information["total_requirements"] == 3)

    check("One mathematical threshold",

          information["total_threshold_constraints"] == 1)

    check("Two redundant thresholds avoided",

          information["redundant_thresholds_avoided"] == 2)

    summary = get_far_from_constraint_summary(context)

    check("Summary contains three requirements",

          summary["total_hard_far_from_requirements"] == 3)

    solver, status = solve_context(context)

    check("Batch solution available",

          status in FEASIBLE)

    report = verify_solved_hard_far_from_constraints(

        context,

        solver,

        requirements,
    )

    check("Batch verification succeeds",

          report["success"])

    check("All original requirements satisfied",

          report["satisfied_requirements"] == 3)

    # ========================================================
    # 5. INITIALIZATION SAFETY
    # ========================================================

    print("\n===== INITIALIZATION SAFETY =====")

    before = get_model_counts(context)

    check(

        "Repeated batch rejected",

        raises_value_error(

            lambda: add_all_hard_far_from_constraints(

                context,

                requirements,
            )
        ),
    )

    check(

        "Individual after batch rejected",

        raises_value_error(

            lambda: add_hard_far_from_constraint(

                context,

                make_far(),
            )
        ),
    )

    check("Rejected operations do not mutate model",

          get_model_counts(context) == before)

    context = create_context()

    add_hard_far_from_constraint(context, make_far())

    check(

        "Batch after individual rejected",

        raises_value_error(

            lambda: add_all_hard_far_from_constraints(

                context,

                requirements,
            )
        ),
    )

    context = create_context()

    before = get_model_counts(context)

    check(

        "Partially invalid batch rejected",

        raises_value_error(

            lambda: add_all_hard_far_from_constraints(

                context,

                [make_far(), make_far(distance=-1)],
            )
        ),
    )

    check("Invalid batch leaves model unchanged",

          get_model_counts(context) == before)

    # ========================================================
    # 6. DISTANCE VARIABLE REUSE
    # ========================================================

    print("\n===== DISTANCE VARIABLE REUSE =====")

    context = create_context()

    distance_record = create_room_pair_distance_variables(

        context,

        "kitchen_1",

        "dining_1",
    )

    before = get_model_counts(context)

    record = add_hard_far_from_constraint(

        context,

        make_far(),
    )

    after = get_model_counts(context)

    check("Existing distance variables reused",

          before[0] == after[0])

    check("Only one threshold added",

          after[1] - before[1] == 1)

    check("Existing distance identity preserved",

          record["distance_id"] == distance_record["distance_id"])

    # ========================================================
    # 7. INDEPENDENT GEOMETRY VERIFICATION
    # ========================================================

    print("\n===== INDEPENDENT VERIFICATION =====")

    rectangles = {

        "kitchen_1": make_rectangle(0, 0, 120, 120),

        "dining_1": make_rectangle(180, 0, 120, 120),
    }

    report = verify_far_from_geometry(

        rectangles,

        [make_far(distance=120)],
    )

    check("Insufficient separation detected",

          not report["success"])

    check("Violation distance is 60 inches",

          report["maximum_violation_distance"] == 60)

    report = verify_far_from_geometry(

        rectangles,

        [make_far(distance=60)],
    )

    check("Exact minimum distance accepted",

          report["success"])

    report = verify_far_from_geometry(

        {},

        [make_far()],
    )

    check("Missing geometry rejected",

          not report["success"])

    overlapping = deepcopy(rectangles)

    overlapping["dining_1"]["x"] = 60

    report = verify_far_from_geometry(

        overlapping,

        [make_far(distance=0)],
    )

    check("Interior overlap rejected",

          not report["success"])

    # ========================================================
    # 8. REGISTRY CORRUPTION
    # ========================================================

    print("\n===== REGISTRY COVERAGE =====")

    context = create_context()

    add_all_hard_far_from_constraints(

        context,

        requirements,
    )

    report = verify_far_from_constraint_coverage(

        context,

        requirements,
    )

    check("Original registry coverage valid",

          report["success"])

    semantic_record = next(

        record

        for record in context["constraint_registry"]

        if record.get("category") == "far_from_relationship"
    )

    semantic_record["minimum_distance"] = 999

    report = verify_far_from_constraint_coverage(

        context,

        requirements,
    )

    check("Corrupted semantic threshold detected",

          not report["success"])

    context = create_context()

    add_all_hard_far_from_constraints(

        context,

        requirements,
    )

    threshold_record = next(

        record

        for record in context["constraint_registry"]

        if record.get("category") == "far_from_batch_threshold"
    )

    threshold_record["effective_minimum_distance"] = 1

    report = verify_far_from_constraint_coverage(

        context,

        requirements,
    )

    check("Corrupted grouped threshold detected",

          not report["success"])

    # ========================================================
    # 9. COMBINED NEAR AND FAR-FROM
    # ========================================================

    print("\n===== COMBINED PROXIMITY =====")

    combined_cases = [

        # Minimum, maximum, actual, expected feasibility

        (60, 120, 60, True),

        (60, 120, 90, True),

        (60, 120, 120, True),

        (60, 120, 59, False),

        (60, 120, 121, False),

        (120, 120, 120, True),
    ]

    for minimum, maximum, actual, expected in combined_cases:

        context = create_context()

        add_all_hard_proximity_constraints(

            context,

            [make_near(maximum)],

            [make_far(distance=minimum)],
        )

        check(

            "Near and far-from share one distance pair",

            len(context["room_pair_distance_variables"]) == 1,
        )

        fix_pair(context, actual)

        solver, status = solve_context(context)

        check(

            f"Interval {minimum}-{maximum}, actual {actual}",

            (
                status in FEASIBLE

                if expected

                else status == cp_model.INFEASIBLE
            ),
        )

    context = create_context()

    before = get_model_counts(context)

    compatibility = analyze_hard_proximity_compatibility(

        context,

        [make_near(60)],

        [make_far(distance=120)],
    )

    check("Contradictory interval detected",

          not compatibility["compatible"])

    check("Conflict distance is 60 inches",

          compatibility["conflicts"][0]["conflict_distance"] == 60)

    check(

        "Contradictory batch rejected",

        raises_value_error(

            lambda: add_all_hard_proximity_constraints(

                context,

                [make_near(60)],

                [make_far(distance=120)],
            )
        ),
    )

    check("Contradiction rejected before model mutation",

          get_model_counts(context) == before)

    # ========================================================
    # 10. DEFAULT AND EMPTY REQUIREMENTS
    # ========================================================

    print("\n===== DEFAULT AND EMPTY REQUIREMENTS =====")

    context = create_context()

    add_hard_far_from_constraint(

        context,

        make_far(distance_source="default"),
    )

    solver, status = solve_context(context)

    check("Default far-from solution available",

          status in FEASIBLE)

    report = verify_solved_hard_far_from_constraints(

        context,

        solver,
    )

    check("Default 120-inch minimum verified",

          report["success"])

    context = create_context()

    before = get_model_counts(context)

    information = add_all_hard_far_from_constraints(

        context,

        [],
    )

    check("Empty batch initialized",

          information["initialized"])

    check("Empty batch adds no model objects",

          get_model_counts(context) == before)

    solver, status = solve_context(context)

    check("Empty batch solution available",

          status in FEASIBLE)

    report = verify_solved_hard_far_from_constraints(

        context,

        solver,
    )

    check("Empty requirements verification succeeds",

          report["success"])

    # ========================================================
    # 11. RESIDENTIAL INTEGRATION
    # ========================================================

    print("\n===== RESIDENTIAL INTEGRATION =====")

    rooms = [

        {"id": "living_1", "type": "LivingRoom"},

        {"id": "master_1", "type": "MasterRoom"},

        {"id": "common_1", "type": "CommonRoom"},

        {"id": "kitchen_1", "type": "Kitchen"},

        {"id": "dining_1", "type": "DiningRoom"},

        {

            "id": "bath_1",

            "type": "Bathroom",

            "attached_to": "master_1",
        },

        {"id": "garden_1", "type": "Garden"},

        {"id": "parking_1", "type": "Parking"},
    ]

    for room in rooms:

        room["size"] = "medium"

    residential_cases = [

        ("Feet", 10, "ft", 120),

        ("Metric", 1.5, "m", 60),

        ("Default", None, "ft", 120),
    ]

    for name, distance, unit, expected in residential_cases:

        far_relationship = {

            "type": "far_from",

            "source": "master_1",

            "target": "kitchen_1",

            "priority": "hard",
        }

        if distance is not None:

            far_relationship["distance"] = distance

            far_relationship["unit"] = unit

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

            "rooms": deepcopy(rooms),

            "relationships": [

                far_relationship,

                {

                    "type": "near",

                    "source": "kitchen_1",

                    "target": "dining_1",

                    "distance": 3,

                    "unit": "ft",

                    "priority": "hard",
                },

                {

                    "type": "located_in",

                    "source": "master_1",

                    "location": "right",

                    "priority": "hard",
                },

                {

                    "type": "located_in",

                    "source": "parking_1",

                    "location": "front",

                    "priority": "hard",
                },

                {

                    "type": "far_from",

                    "source": "garden_1",

                    "target": "parking_1",

                    "distance": 5,

                    "unit": "ft",

                    "priority": "hard",
                },

                {

                    "type": "far_from",

                    "source": "bath_1",

                    "target": "master_1",

                    "distance": 5,

                    "unit": "ft",

                    "priority": "soft",

                    "weight": 8,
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

        prepared = context["prepared_inputs"]["relationships"]

        available_ids = set(context["room_ids"])

        near_requirements = [

            prepare_advanced_relationship(
                relationship,
                available_ids,
            )

            for relationship in prepared["hard"]

            if relationship["type"] == "near"
        ]

        far_requirements = [

            prepare_advanced_relationship(
                relationship,
                available_ids,
            )

            for relationship in prepared["hard"]

            if relationship["type"] == "far_from"
        ]

        check(

            f"{name}: minimum distance normalized correctly",

            far_requirements[0]["distance"] == expected,
        )

        add_all_hard_proximity_constraints(

            context,

            near_requirements,

            far_requirements,
        )

        solver = create_cp_sat_solver(context["config"])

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

        report = verify_solved_hard_far_from_constraints(

            context,

            solver,

            far_requirements,
        )

        check(

            f"{name}: all far-from constraints verified",

            report["success"],
        )

        from utils.spatial_constraint_solver_v1 import (
            verify_solved_hard_near_constraints,
        )

        near_report = verify_solved_hard_near_constraints(

            context,

            solver,

            near_requirements,
        )

        check(

            f"{name}: near constraints remain satisfied",

            near_report["success"],
        )

        check(

            f"{name}: soft far-from not enforced as hard",

            report["total_requirements"] == 2,
        )

        # Attached bathroom must touch its master bedroom,
        # so its soft five-foot separation cannot be satisfied.

        bath_master_distance = evaluate_attached_distance(

            context,

            solver,
        )

        check(

            f"{name}: violated soft preference allowed",

            bath_master_distance == 0,
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== FAR-FROM CONSTRAINT SUMMARY =====")

    print(json.dumps({

        "version": "1.0",

        "individual_enforcement_verified": True,

        "batch_grouping_verified": True,

        "independent_verification_completed": True,

        "registry_coverage_verified": True,

        "near_far_compatibility_verified": True,

        "metric_conversion_verified": True,

        "residential_integration_verified": True,

        "soft_constraint_deferment_verified": True,

        "fixed_geometry_cases": len(fixed_cases),

        "combined_proximity_cases": len(combined_cases),

        "residential_cases": len(residential_cases),

        "tests_passed": passed,

    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll far-from constraint tests passed!")


def evaluate_attached_distance(context, solver):

    from utils.spatial_constraint_solver_v1 import (

        extract_distance_verification_rectangle,

        calculate_manhattan_boundary_distance,
    )

    bathroom = extract_distance_verification_rectangle(

        context,

        solver,

        "bath_1",
    )

    master = extract_distance_verification_rectangle(

        context,

        solver,

        "master_1",
    )

    return calculate_manhattan_boundary_distance(

        bathroom,

        master,
    )["distance"]


if __name__ == "__main__":

    main()

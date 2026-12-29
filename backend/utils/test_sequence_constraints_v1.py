
"""
Consolidated Ordered and Regional Sequence Tests

Stage 4 - Milestone 7 - Steps 7.6 and 7.7
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    validate_hard_sequence_relationship,
    get_sequence_ordered_pairs,
    add_hard_sequence_constraint,
    add_all_hard_sequence_constraints,
    analyze_sequence_compatibility,
    evaluate_sequence_requirement,
    evaluate_sequence_room_region,
    verify_sequence_geometry,
    verify_sequence_constraint_coverage,
    verify_solved_hard_sequence_constraints,
    get_sequence_constraint_summary,
    build_connectivity_geometry_model,
    prepare_advanced_relationship,
    add_all_hard_proximity_constraints,
    add_all_hard_between_constraints,
    verify_solved_hard_near_constraints,
    verify_solved_hard_far_from_constraints,
    verify_solved_hard_between_constraints,
    verify_combined_connectivity_solution,
    extract_distance_verification_rectangle,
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

ROOMS = [
    "kitchen_1",
    "dining_1",
    "master_1",
    "living_1",
]

DIRECTIONS = [
    "left_to_right",
    "right_to_left",
    "rear_to_front",
    "front_to_rear",
]


def make_sequence(
    direction="left_to_right",
    rooms=None,
    location=None,
):

    relationship = {
        "type": "ordered_sequence",
        "rooms": deepcopy(
            ROOMS if rooms is None else rooms
        ),
        "direction": direction,
        "priority": "hard",
    }

    if location is not None:
        relationship["location"] = location

    return relationship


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


def make_fixed_geometry(direction):

    positions = [0, 168, 336, 504]

    if direction in (
        "right_to_left",
        "front_to_rear",
    ):
        positions.reverse()

    horizontal = direction in (
        "left_to_right",
        "right_to_left",
    )

    return {
        room_id: rectangle(
            position if horizontal else 0,
            0 if horizontal else position,
        )
        for room_id, position in zip(
            ROOMS,
            positions,
        )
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

    for direction in DIRECTIONS:

        check(
            f"{direction}: valid relationship",
            validate_hard_sequence_relationship(
                context,
                make_sequence(direction),
            ),
        )

    invalid_changes = [
        {"type": "between"},
        {"priority": "soft"},
        {"weight": 5},
        {"rooms": []},
        {"rooms": ["kitchen_1"]},
        {"rooms": "kitchen_1"},
        {"rooms": ["kitchen_1", "unknown"]},
        {"rooms": ["kitchen_1", "kitchen_1"]},
        {"rooms": ["kitchen_1", 123]},
        {"direction": "diagonal"},
        {"direction": None},
        {"location": "unknown"},
    ]

    for index, changes in enumerate(invalid_changes, 1):

        relationship = make_sequence()

        relationship.update(changes)

        check(
            f"Invalid relationship {index} rejected",
            raises_value_error(
                lambda: validate_hard_sequence_relationship(
                    context,
                    relationship,
                )
            ),
        )

    # ========================================================
    # 2. ORDERED PAIR GENERATION
    # ========================================================

    print("\n===== ORDERED PAIRS =====")

    pairs = get_sequence_ordered_pairs(
        make_sequence()
    )

    check(
        "Four rooms produce three ordered pairs",
        len(pairs) == 3,
    )

    check(
        "Original sequence order preserved",
        pairs == [
            ("kitchen_1", "dining_1"),
            ("dining_1", "master_1"),
            ("master_1", "living_1"),
        ],
    )

    # ========================================================
    # 3. MODEL CREATION
    # ========================================================

    print("\n===== MODEL CREATION =====")

    region_cases = [
        (None, 0),
        ("rear", 4),
        ("front", 4),
        ("left", 4),
        ("right", 4),
        ("rear_left", 8),
        ("rear_right", 8),
        ("front_left", 8),
        ("front_right", 8),
        ("center", 16),
    ]

    for location, regional_count in region_cases:

        context = create_context()

        relationship = make_sequence(
            location=location
        )

        original = deepcopy(relationship)

        before = get_model_counts(context)

        record = add_hard_sequence_constraint(
            context,
            relationship,
        )

        after = get_model_counts(context)

        check(
            f"{location}: no new variables required",
            after[0] == before[0],
        )

        check(
            f"{location}: three ordering constraints",
            record["ordering_constraints"] == 3,
        )

        check(
            f"{location}: correct regional count",
            record["regional_constraints"] == regional_count,
        )

        check(
            f"{location}: correct mathematical count",
            after[1] - before[1] == 3 + regional_count,
        )

        check(
            f"{location}: original relationship unchanged",
            relationship == original,
        )

        check(
            f"{location}: model remains valid",
            context["model"].validate() == "",
        )

    # ========================================================
    # 4. FIXED GEOMETRY
    # ========================================================

    print("\n===== FIXED GEOMETRY =====")

    for direction in DIRECTIONS:

        for expected in (True, False):

            context = create_context()

            relationship = make_sequence(direction)

            geometry = make_fixed_geometry(direction)

            if not expected:

                first = ROOMS[0]

                last = ROOMS[-1]

                geometry[first], geometry[last] = (
                    geometry[last],
                    geometry[first],
                )

            add_hard_sequence_constraint(
                context,
                relationship,
            )

            fix_geometry(context, geometry)

            independent = evaluate_sequence_requirement(
                geometry,
                context["plot"],
                relationship,
            )

            check(
                f"{direction}, expected {expected}: "
                "independent result",
                independent["satisfied"] == expected,
            )

            solver, status = solve_context(context)

            check(
                f"{direction}, expected {expected}: "
                "solver result",
                (
                    status in FEASIBLE
                    if expected
                    else status == cp_model.INFEASIBLE
                ),
            )

            if expected:

                report = (
                    verify_solved_hard_sequence_constraints(
                        context,
                        solver,
                    )
                )

                check(
                    f"{direction}: solved verification",
                    report["success"],
                )

    # ========================================================
    # 5. ALL NINE REGIONS
    # ========================================================

    print("\n===== REGIONAL VERIFICATION =====")

    plot = {
        "width": 720,
        "length": 720,
    }

    region_positions = {
        "rear_left": (24, 24),
        "rear": (264, 24),
        "rear_right": (504, 24),
        "left": (24, 264),
        "center": (264, 264),
        "right": (504, 264),
        "front_left": (24, 504),
        "front": (264, 504),
        "front_right": (504, 504),
    }

    for location, position in region_positions.items():

        result = evaluate_sequence_room_region(
            rectangle(*position),
            plot,
            location,
        )

        check(
            f"{location}: correct region accepted",
            result["satisfied"],
        )

    # Rear boundary at center_y = 240 inches.
    # Room length is 144, so y = 168 gives center 240.

    for y, expected in [
        (167, True),
        (168, True),
        (169, False),
    ]:

        result = evaluate_sequence_room_region(
            rectangle(0, y),
            plot,
            "rear",
        )

        check(
            f"Rear boundary y={y}: expected {expected}",
            result["satisfied"] == expected,
        )

    # ========================================================
    # 6. REGIONAL SEQUENCE SOLVING
    # ========================================================

    print("\n===== REGIONAL SEQUENCE SOLVING =====")

    for location, y, expected in [
        ("rear", 0, True),
        ("rear", 168, True),
        ("rear", 169, False),
        ("front", 504, True),
        ("front", 0, False),
    ]:

        context = create_context()

        relationship = make_sequence(
            location=location
        )

        geometry = make_fixed_geometry(
            "left_to_right"
        )

        for room in geometry.values():
            room["y"] = y

        add_hard_sequence_constraint(
            context,
            relationship,
        )

        fix_geometry(context, geometry)

        solver, status = solve_context(context)

        check(
            f"{location}, y={y}: expected {expected}",
            (
                status in FEASIBLE
                if expected
                else status == cp_model.INFEASIBLE
            ),
        )

        if expected:

            report = (
                verify_solved_hard_sequence_constraints(
                    context,
                    solver,
                )
            )

            check(
                "Regional sequence independently verified",
                report["success"],
            )

    # ========================================================
    # 7. DYNAMIC SEQUENCE PLACEMENT
    # ========================================================

    print("\n===== DYNAMIC SEQUENCE PLACEMENT =====")

    dynamic_cases = [
        ("left_to_right", "rear"),
        ("right_to_left", "front"),
        ("rear_to_front", "left"),
        ("front_to_rear", "right"),
    ]

    for direction, location in dynamic_cases:

        context = create_context()

        add_hard_sequence_constraint(
            context,
            make_sequence(
                direction=direction,
                location=location,
            ),
        )

        solver, status = solve_context(context)

        check(
            f"{direction}, {location}: feasible",
            status in FEASIBLE,
        )

        report = verify_solved_hard_sequence_constraints(
            context,
            solver,
        )

        check(
            "Dynamic sequence independently verified",
            report["success"],
        )

    # ========================================================
    # 8. MULTIPLE SEQUENCES
    # ========================================================

    print("\n===== BATCH ENFORCEMENT =====")

    context = create_context()

    requirements = [
        make_sequence(
            rooms=ROOMS[:3],
            location="rear",
        ),
        make_sequence(
            rooms=ROOMS[2:],
            location="rear",
        ),
    ]

    information = add_all_hard_sequence_constraints(
        context,
        requirements,
    )

    check(
        "Two sequence requirements preserved",
        information["total_requirements"] == 2,
    )

    check(
        "Three ordering constraints added",
        information["total_ordering_constraints"] == 3,
    )

    check(
        "Five regional constraints added",
        information["total_regional_constraints"] == 5,
    )

    solver, status = solve_context(context)

    check(
        "Multiple sequences feasible",
        status in FEASIBLE,
    )

    report = verify_solved_hard_sequence_constraints(
        context,
        solver,
        requirements,
    )

    check(
        "All original sequences verified",
        report["success"],
    )

    check(
        "Both requirements satisfied",
        report["satisfied_requirements"] == 2,
    )

    summary = get_sequence_constraint_summary(
        context
    )

    check(
        "Summary is JSON serializable",
        isinstance(json.dumps(summary), str),
    )

    # ========================================================
    # 9. CONTRADICTION DETECTION
    # ========================================================

    print("\n===== CONTRADICTION DETECTION =====")

    for direction in (
        "left_to_right",
        "rear_to_front",
    ):

        context = create_context()

        contradictory = [
            make_sequence(
                direction=direction,
                rooms=ROOMS[:3],
            ),
            make_sequence(
                direction=direction,
                rooms=[ROOMS[2], ROOMS[0]],
            ),
        ]

        before = get_model_counts(context)

        compatibility = analyze_sequence_compatibility(
            context,
            contradictory,
        )

        check(
            f"{direction}: cycle detected",
            not compatibility["compatible"],
        )

        check(
            f"{direction}: contradictory batch rejected",
            raises_value_error(
                lambda: add_all_hard_sequence_constraints(
                    context,
                    contradictory,
                )
            ),
        )

        check(
            "Contradiction rejected before model mutation",
            get_model_counts(context) == before,
        )

    context = create_context()

    compatible = [
        make_sequence(
            "left_to_right",
            rooms=ROOMS[:2],
        ),
        make_sequence(
            "right_to_left",
            rooms=list(reversed(ROOMS[:2])),
        ),
    ]

    check(
        "Equivalent reversed sequences compatible",
        analyze_sequence_compatibility(
            context,
            compatible,
        )["compatible"],
    )

    # Different axes are independent for cycle detection.

    mixed_axes = [
        make_sequence(
            "left_to_right",
            rooms=ROOMS[:2],
        ),
        make_sequence(
            "rear_to_front",
            rooms=list(reversed(ROOMS[:2])),
        ),
    ]

    check(
        "Different-axis ordering not falsely rejected",
        analyze_sequence_compatibility(
            context,
            mixed_axes,
        )["compatible"],
    )

    # ========================================================
    # 10. INITIALIZATION SAFETY
    # ========================================================

    print("\n===== INITIALIZATION SAFETY =====")

    context = create_context()

    add_all_hard_sequence_constraints(
        context,
        requirements,
    )

    before = get_model_counts(context)

    check(
        "Repeated batch rejected",
        raises_value_error(
            lambda: add_all_hard_sequence_constraints(
                context,
                requirements,
            )
        ),
    )

    check(
        "Individual after batch rejected",
        raises_value_error(
            lambda: add_hard_sequence_constraint(
                context,
                make_sequence(),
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
            lambda: add_all_hard_sequence_constraints(
                context,
                [
                    make_sequence(),
                    make_sequence("diagonal"),
                ],
            )
        ),
    )

    check(
        "Invalid batch leaves model unchanged",
        get_model_counts(context) == before,
    )

    context = create_context()

    add_hard_sequence_constraint(
        context,
        make_sequence(),
    )

    check(
        "Batch after individual rejected",
        raises_value_error(
            lambda: add_all_hard_sequence_constraints(
                context,
                requirements,
            )
        ),
    )

    # ========================================================
    # 11. CORRUPTED GEOMETRY AND REGISTRY
    # ========================================================

    print("\n===== INDEPENDENT VERIFICATION =====")

    context = create_context()

    relationship = make_sequence(
        location="rear"
    )

    geometry = make_fixed_geometry(
        "left_to_right"
    )

    geometry[ROOMS[1]]["y"] = 504

    report = evaluate_sequence_requirement(
        geometry,
        context["plot"],
        relationship,
    )

    check(
        "Ordering remains satisfied",
        report["ordering_satisfied"],
    )

    check(
        "Incorrect regional placement detected",
        not report["regional_placement_satisfied"],
    )

    check(
        "Overall sequence verification fails",
        not report["success"],
    )

    report = verify_sequence_geometry(
        {},
        context["plot"],
        [relationship],
    )

    check(
        "Missing room geometry rejected",
        not report["success"],
    )

    geometry = make_fixed_geometry(
        "left_to_right"
    )

    geometry[ROOMS[0]]["width"] = -10

    report = verify_sequence_geometry(
        geometry,
        context["plot"],
        [relationship],
    )

    check(
        "Invalid dimensions rejected",
        not report["success"],
    )

    add_all_hard_sequence_constraints(
        context,
        [relationship],
    )

    check(
        "Original registry coverage valid",
        verify_sequence_constraint_coverage(
            context,
            [relationship],
        )["success"],
    )

    record = next(
        record
        for record in context["constraint_registry"]
        if record.get("category")
        == "ordered_sequence_relationship"
    )

    record["direction"] = "right_to_left"

    check(
        "Corrupted direction metadata detected",
        not verify_sequence_constraint_coverage(
            context,
            [relationship],
        )["success"],
    )

    record["direction"] = "left_to_right"

    record["regional_constraints"] = 999

    check(
        "Corrupted regional count detected",
        not verify_sequence_constraint_coverage(
            context,
            [relationship],
        )["success"],
    )

    context["constraint_registry"] = [
        record
        for record in context["constraint_registry"]
        if record.get("category")
        != "ordered_sequence_relationship"
    ]

    check(
        "Missing semantic record detected",
        not verify_sequence_constraint_coverage(
            context,
            [relationship],
        )["success"],
    )

    # ========================================================
    # 12. EMPTY BATCH
    # ========================================================

    print("\n===== EMPTY BATCH =====")

    context = create_context()

    before = get_model_counts(context)

    information = add_all_hard_sequence_constraints(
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

    report = verify_solved_hard_sequence_constraints(
        context,
        solver,
    )

    check(
        "Empty batch verification succeeds",
        report["success"],
    )

    check(
        "Empty batch has no satisfaction percentage",
        report["satisfaction_percentage"] is None,
    )

    # ========================================================
    # 13. ORIGINAL HOUSEPLAN AI REQUIREMENT
    # ========================================================

    print("\n===== RESIDENTIAL INTEGRATION =====")

    rear_rooms = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    residential_cases = [
        ("Original rear sequence", "left_to_right", "rear"),
        ("Reversed rear sequence", "right_to_left", "rear"),
        ("Vertical side sequence", "rear_to_front", "left"),
    ]

    for name, direction, location in residential_cases:

        rooms = [
            {"id": "living_1", "type": "LivingRoom"},
            {"id": "master_1", "type": "MasterRoom"},
            {"id": "common_1", "type": "CommonRoom"},
            {"id": "bath_1", "type": "Bathroom"},
            {"id": "pooja_1", "type": "PoojaRoom"},
            {"id": "kitchen_1", "type": "Kitchen"},
            {"id": "dining_1", "type": "DiningRoom"},
            {
                "id": "attached_bath",
                "type": "Bathroom",
                "attached_to": "master_1",
            },
            {"id": "garden_1", "type": "Garden"},
            {"id": "parking_1", "type": "Parking"},
        ]

        for room in rooms:
            room["size"] = "medium"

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
            "rooms": rooms,
            "relationships": [
                make_sequence(
                    direction=direction,
                    rooms=rear_rooms,
                    location=location,
                ),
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
                    "type": "between",
                    "source": "pooja_1",
                    "targets": [
                        "bath_1",
                        "kitchen_1",
                    ],
                    "axis": (
                        "horizontal"
                        if direction in (
                            "left_to_right",
                            "right_to_left",
                        )
                        else "vertical"
                    ),
                    "priority": "hard",
                },
                {
                    "type": "located_in",
                    "source": "parking_1",
                    "location": "front",
                    "priority": "hard",
                },
                {
                    "type": "ordered_sequence",
                    "rooms": [
                        "living_1",
                        "master_1",
                    ],
                    "direction": "left_to_right",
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
                "ordered_sequence",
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

        sequence_requirements = [
            relationship
            for relationship in advanced
            if relationship["type"] == "ordered_sequence"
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

        add_all_hard_sequence_constraints(
            context,
            sequence_requirements,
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

        check(
            f"{name}: near constraints verified",
            verify_solved_hard_near_constraints(
                context,
                solver,
                near_requirements,
            )["success"],
        )

        check(
            f"{name}: far-from constraints verified",
            verify_solved_hard_far_from_constraints(
                context,
                solver,
                far_requirements,
            )["success"],
        )

        check(
            f"{name}: between constraints verified",
            verify_solved_hard_between_constraints(
                context,
                solver,
                between_requirements,
            )["success"],
        )

        sequence_report = (
            verify_solved_hard_sequence_constraints(
                context,
                solver,
                sequence_requirements,
            )
        )

        check(
            f"{name}: sequence constraints verified",
            sequence_report["success"],
        )

        evaluation = sequence_report[
            "geometry_report"
        ]["evaluations"][0]

        check(
            f"{name}: correct room ordering",
            evaluation["ordering_satisfied"],
        )

        check(
            f"{name}: correct regional placement",
            evaluation["regional_placement_satisfied"],
        )

        check(
            f"{name}: soft sequence not enforced as hard",
            sequence_report["total_requirements"] == 1,
        )

        # Export actual solved positions for inspection.

        solved_positions = []

        for room_id in rear_rooms:

            room = extract_distance_verification_rectangle(
                context,
                solver,
                room_id,
            )

            solved_positions.append({
                "room_id": room_id,
                "x_ft": round(room["x"] / 12, 2),
                "y_ft": round(room["y"] / 12, 2),
                "width_ft": round(room["width"] / 12, 2),
                "length_ft": round(room["length"] / 12, 2),
            })

        print("\nSolved sequence positions:")

        print(json.dumps(
            solved_positions,
            indent=4,
        ))

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== SEQUENCE CONSTRAINT SUMMARY =====")

    print(json.dumps({
        "version": "1.0",
        "all_four_directions_verified": True,
        "all_nine_regions_verified": True,
        "regional_boundary_verified": True,
        "dynamic_sequence_verified": True,
        "batch_enforcement_verified": True,
        "cycle_detection_verified": True,
        "independent_geometry_verified": True,
        "registry_coverage_verified": True,
        "original_houseplan_requirement_verified": True,
        "near_far_between_compatibility_verified": True,
        "residential_integration_verified": True,
        "fixed_geometry_cases": 8,
        "regional_solver_cases": 5,
        "dynamic_cases": len(dynamic_cases),
        "residential_cases": len(residential_cases),
        "soft_optimization_implemented": False,
        "tests_passed": passed,
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll sequence constraint tests passed!")


if __name__ == "__main__":

    main()

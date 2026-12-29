
"""
Diverse Hard Near Constraint Tests

Stage 4 - Milestone 7 - Step 7.3.4
"""

import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_connectivity_geometry_model,
    prepare_advanced_relationship,
    add_all_hard_near_constraints,
    create_cp_sat_solver,
    verify_solved_hard_near_constraints,
    verify_combined_connectivity_solution,
    extract_near_verification_rectangles,
    calculate_manhattan_boundary_distance,
    get_near_batch_constraint_summary,
)


TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


def make_room(
    room_id,
    room_type,
    size="medium",
    attached_to=None,
):

    room = {
        "id": room_id,
        "type": room_type,
        "size": size,
    }

    if attached_to is not None:
        room["attached_to"] = attached_to

    return room


def make_near(
    source,
    target,
    distance=None,
    unit="ft",
    priority="hard",
    weight=5,
):

    relationship = {
        "type": "near",
        "source": source,
        "target": target,
        "priority": priority,
    }

    if distance is not None:

        relationship["distance"] = distance
        relationship["unit"] = unit

    if priority == "soft":

        relationship["weight"] = weight

    return relationship


def make_binary_relationship(
    relationship_type,
    source,
    target,
):

    return {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": "hard",
    }


def make_location(room_id, location):

    return {
        "type": "located_in",
        "source": room_id,
        "location": location,
        "priority": "hard",
    }


def make_spec(
    width,
    length,
    rooms,
    relationships,
    unit="ft",
):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": unit,
        },

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": rooms,

        "relationships": relationships,
    }


def prepare_near_requirements(context):

    prepared = context["prepared_inputs"]

    available_ids = set(context["room_ids"])

    hard_near = [

        prepare_advanced_relationship(
            relationship,
            available_ids,
        )

        for relationship
        in prepared["relationships"]["hard"]

        if relationship["type"] == "near"
    ]

    soft_near = [

        prepare_advanced_relationship(
            relationship,
            available_ids,
        )

        for relationship
        in prepared["relationships"]["soft"]

        if relationship["type"] == "near"
    ]

    return hard_near, soft_near


def build_near_test_model(raw_spec):

    context = build_connectivity_geometry_model(
        deepcopy(raw_spec),
        config=TEST_CONFIG,
    )

    hard_near, soft_near = (
        prepare_near_requirements(context)
    )

    add_all_hard_near_constraints(
        context,
        hard_near,
    )

    return context, hard_near, soft_near


def solve_near_test_model(context):

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(
        context["model"]
    )

    return solver, status


def independently_measure_distance(
    rectangle_a,
    rectangle_b,
):

    # Separate reference calculation for testing.
    # Does not call the production distance function.

    horizontal_gap = max(
        0,

        rectangle_a["x"]
        - (
            rectangle_b["x"]
            + rectangle_b["width"]
        ),

        rectangle_b["x"]
        - (
            rectangle_a["x"]
            + rectangle_a["width"]
        ),
    )

    vertical_gap = max(
        0,

        rectangle_a["y"]
        - (
            rectangle_b["y"]
            + rectangle_b["length"]
        ),

        rectangle_b["y"]
        - (
            rectangle_a["y"]
            + rectangle_a["length"]
        ),
    )

    return horizontal_gap + vertical_gap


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

    model.add(variables["x"] == x)
    model.add(variables["y"] == y)
    model.add(variables["width"] == width)
    model.add(variables["length"] == length)

# ============================================================
# DIVERSE RESIDENTIAL SPECIFICATIONS
# ============================================================


# CASE 1: COMPACT 1BHK

compact_1bhk = make_spec(

    25, 35,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_near(
            "kitchen_1",
            "living_1",
            3,
        ),

        make_near(
            "bath_1",
            "master_1",
            2,
        ),
    ],
)


# CASE 2: STANDARD 2BHK

standard_2bhk = make_spec(

    40, 50,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("bath_1", "Bathroom"),
        make_room("pooja_1", "PoojaRoom"),
    ],

    [
        make_near(
            "kitchen_1", "dining_1", 5
        ),

        make_near(
            "pooja_1", "living_1", 3
        ),

        make_near(
            "bath_1", "common_1", 4
        ),

        make_near(
            "dining_1", "living_1", 6
        ),
    ],
)


# CASE 3: SPACIOUS 3BHK

spacious_3bhk = make_spec(

    60, 70,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("common_2", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("bath_1", "Bathroom"),
        make_room("bath_2", "Bathroom"),
        make_room("storage_1", "Storage"),
    ],

    [
        make_near(
            "kitchen_1", "dining_1", 4
        ),

        make_near(
            "dining_1", "living_1", 5
        ),

        make_near(
            "bath_1", "master_1", 3
        ),

        make_near(
            "bath_2", "common_1", 4
        ),

        make_near(
            "bath_2", "common_2", 4
        ),

        make_near(
            "storage_1", "kitchen_1", 2
        ),
    ],
)


# CASE 4: MULTIPLE GARDENS

multiple_gardens = make_spec(

    60, 70,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
        make_room("garden_1", "Garden"),
        make_room("garden_2", "Garden"),
    ],

    [
        make_near(
            "garden_1", "master_1", 3
        ),

        make_near(
            "garden_2", "common_1", 4
        ),

        make_near(
            "kitchen_1", "living_1", 5
        ),
    ],
)


# CASE 5: PARKING NEAR LIVING ROOM

parking_house = make_spec(

    40, 60,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
        make_room("parking_1", "Parking"),
    ],

    [
        make_near(
            "parking_1", "living_1", 3
        ),

        make_location(
            "parking_1", "front"
        ),
    ],
)


# CASE 6: DIRECTIONAL + NEAR

directional_house = make_spec(

    40, 60,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_binary_relationship(
            "left_of",
            "kitchen_1",
            "dining_1",
        ),

        make_near(
            "kitchen_1", "dining_1", 3
        ),

        make_location(
            "master_1", "right"
        ),
    ],
)


# CASE 7: ATTACHMENT + NEAR

attachment_house = make_spec(

    50, 60,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),

        make_room(
            "bath_1",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room(
            "garden_1",
            "Garden",
            attached_to="common_1",
        ),
    ],

    [
        make_near(
            "bath_1", "master_1", 0
        ),

        make_near(
            "garden_1", "common_1", 0
        ),

        make_near(
            "kitchen_1", "dining_1", 3
        ),

        make_near(
            "kitchen_1", "living_1", 5
        ),
    ],
)


# CASE 8: ZERO-DISTANCE REQUIREMENTS

zero_distance_house = make_spec(

    40, 50,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_near(
            "kitchen_1", "living_1", 0
        ),

        make_near(
            "bath_1", "master_1", 0
        ),
    ],
)


# CASE 9: METRIC MEASUREMENTS

metric_house = make_spec(

    12, 18,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_near(
            "kitchen_1",
            "dining_1",
            1.5,
            unit="m",
        ),

        make_near(
            "bath_1",
            "master_1",
            0.5,
            unit="m",
        ),
    ],

    unit="m",
)


# CASE 10: HARD + SOFT NEAR

mixed_priority_house = make_spec(

    40, 60,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_near(
            "kitchen_1", "dining_1", 5
        ),

        make_near(
            "master_1",
            "living_1",
            2,
            priority="soft",
            weight=8,
        ),

        make_near(
            "bath_1",
            "master_1",
            1,
            priority="soft",
            weight=6,
        ),
    ],
)


# CASE 11: DEFAULT NEAR DISTANCE

default_distance_house = make_spec(

    40, 50,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
    ],

    [
        make_near(
            "kitchen_1", "living_1"
        ),

        make_near(
            "bath_1", "master_1"
        ),
    ],
)


# CASE 12: NO NEAR REQUIREMENTS

no_near_house = make_spec(

    40, 50,

    [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("bath_1", "Bathroom"),
    ],

    [],
)


FEASIBLE_CASES = [

    ("Compact 1BHK", compact_1bhk, 2, 0),

    ("Standard 2BHK", standard_2bhk, 4, 0),

    ("Spacious 3BHK", spacious_3bhk, 6, 0),

    ("Multiple gardens", multiple_gardens, 3, 0),

    ("Parking house", parking_house, 1, 0),

    ("Directional house", directional_house, 1, 0),

    ("Attachment house", attachment_house, 4, 0),

    ("Zero-distance house", zero_distance_house, 2, 0),

    ("Metric house", metric_house, 2, 0),

    ("Mixed priorities", mixed_priority_house, 1, 2),

    ("Default distances", default_distance_house, 2, 0),

    ("No near requirements", no_near_house, 0, 0),
]

# ============================================================
# MAIN TEST RUNNER
# ============================================================

def main():

    print(
        "\n===== DIVERSE HARD NEAR CONSTRAINT TESTS ====="
    )

    passed = 0

    case_results = []

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )

    # ========================================================
    # 1. DIVERSE FEASIBLE RESIDENTIAL CONFIGURATIONS
    # ========================================================

    print(
        "\n===== FEASIBLE RESIDENTIAL CONFIGURATIONS ====="
    )

    for (
        name,
        raw_spec,
        expected_hard,
        expected_soft,
    ) in FEASIBLE_CASES:

        print(f"\n--- {name} ---")

        original = deepcopy(raw_spec)

        context, hard_near, soft_near = (
            build_near_test_model(raw_spec)
        )

        check(
            f"{name}: original specification unchanged",
            raw_spec == original,
        )

        check(
            f"{name}: correct hard near count",
            len(hard_near) == expected_hard,
        )

        check(
            f"{name}: correct soft near count",
            len(soft_near) == expected_soft,
        )

        check(
            f"{name}: CP-SAT model valid",
            context["model"].validate() == "",
        )

        solver, status = solve_near_test_model(
            context
        )

        check(
            f"{name}: feasible solution available",

            status in (
                cp_model.OPTIMAL,
                cp_model.FEASIBLE,
            ),
        )

        connectivity = (
            verify_combined_connectivity_solution(
                context,
                solver,
            )
        )

        check(
            f"{name}: fundamental geometry verified",

            connectivity[
                "fundamental_verified"
            ] is True,
        )

        check(
            f"{name}: directional geometry verified",

            connectivity[
                "directional_verified"
            ] is True,
        )

        check(
            f"{name}: mandatory connectivity verified",

            connectivity[
                "mandatory_connectivity_verified"
            ] is True,
        )

        near_report = (
            verify_solved_hard_near_constraints(

                context,

                solver,

                hard_near,
            )
        )

        check(
            f"{name}: combined near verification",

            near_report["success"] is True,
        )

        check(
            f"{name}: all hard near requirements satisfied",

            near_report["satisfied_requirements"]
            == expected_hard,
        )

        check(
            f"{name}: 100 percent near satisfaction",

            near_report["satisfaction_percentage"]
            == 100.0,
        )

        check(
            f"{name}: zero near violation",

            near_report["maximum_violation_distance"]
            == 0,
        )

        rectangles = (
            extract_near_verification_rectangles(
                context,
                solver,
            )
        )

        # Independently verify every original
        # hard near requirement.

        for index, requirement in enumerate(
            hard_near,
            start=1,
        ):

            source = rectangles[
                requirement["source"]
            ]

            target = rectangles[
                requirement["target"]
            ]

            independent_distance = (
                independently_measure_distance(
                    source,
                    target,
                )
            )

            production_distance = (
                calculate_manhattan_boundary_distance(
                    source,
                    target,
                )
            )

            check(
                f"{name}: requirement {index} "
                "independent threshold satisfied",

                independent_distance
                <= requirement["distance"],
            )

            check(
                f"{name}: requirement {index} "
                "distance calculation consistent",

                independent_distance
                == production_distance["distance"],
            )

        summary = get_near_batch_constraint_summary(
            context
        )

        check(
            f"{name}: correct semantic registry count",

            summary[
                "total_hard_near_requirements"
            ] == expected_hard,
        )

        check(
            f"{name}: soft optimization remains deferred",

            summary[
                "soft_optimization_implemented"
            ] is False,
        )

        case_results.append({

            "name": name,

            "status": solver.status_name(status),

            "rooms": len(context["room_ids"]),

            "hard_near_requirements": expected_hard,

            "soft_near_requirements": expected_soft,

            "satisfaction_percentage":
                near_report["satisfaction_percentage"],

            "solver_wall_time_seconds":
                solver.wall_time,
        })

    # ========================================================
    # 2. METRIC CONVERSION VERIFICATION
    # ========================================================

    print("\n===== METRIC CONVERSION =====")

    context, hard_near, _ = (
        build_near_test_model(metric_house)
    )

    distance_lookup = {

        relationship["source"]:
            relationship["distance"]

        for relationship in hard_near
    }

    check(
        "1.5 metres conservatively converted to 59 inches",

        distance_lookup["kitchen_1"] == 59,
    )

    check(
        "0.5 metres conservatively converted to 19 inches",

        distance_lookup["bath_1"] == 19,
    )

    check(
        "All metric near thresholds use inches",

        all(
            relationship["distance_unit"] == "inch"

            for relationship in hard_near
        ),
    )

    # ========================================================
    # 3. DEFAULT DISTANCE VERIFICATION
    # ========================================================

    print("\n===== DEFAULT DISTANCES =====")

    context, hard_near, _ = (
        build_near_test_model(
            default_distance_house
        )
    )

    check(
        "Both default requirements preserved",

        len(hard_near) == 2,
    )

    check(
        "Default distance is 60 inches",

        all(
            relationship["distance"] == 60

            for relationship in hard_near
        ),
    )

    check(
        "Default distance source preserved",

        all(
            relationship["distance_source"]
            == "default"

            for relationship in hard_near
        ),
    )

    # ========================================================
    # 4. SOFT NEAR MUST NOT BE ENFORCED
    # ========================================================

    print("\n===== SOFT NEAR DEFERMENT =====")

    soft_test_spec = make_spec(

        60, 60,

        [
            make_room("living_1", "LivingRoom"),
            make_room("master_1", "MasterRoom"),
            make_room("kitchen_1", "Kitchen"),
            make_room("dining_1", "DiningRoom"),
        ],

        [
            make_near(
                "kitchen_1",
                "dining_1",
                0,
            ),

            make_near(
                "master_1",
                "living_1",
                0,
                priority="soft",
                weight=10,
            ),
        ],
    )

    context, hard_near, soft_near = (
        build_near_test_model(soft_test_spec)
    )

    # Kitchen and dining touch.
    fix_rectangle(
        context,
        "kitchen_1",
        0, 0, 120, 120,
    )

    fix_rectangle(
        context,
        "dining_1",
        120, 0, 120, 120,
    )

    # Master and living are separated by 240 inches.
    fix_rectangle(
        context,
        "master_1",
        0, 240, 144, 144,
    )

    fix_rectangle(
        context,
        "living_1",
        384, 240, 144, 144,
    )

    solver, status = solve_near_test_model(
        context
    )

    check(
        "One hard near requirement",
        len(hard_near) == 1,
    )

    check(
        "One soft near requirement",
        len(soft_near) == 1,
    )

    check(
        "Soft violation does not cause infeasibility",

        status in (
            cp_model.OPTIMAL,
            cp_model.FEASIBLE,
        ),
    )

    rectangles = extract_near_verification_rectangles(
        context,
        solver,
    )

    hard_distance = independently_measure_distance(

        rectangles["kitchen_1"],

        rectangles["dining_1"],
    )

    soft_distance = independently_measure_distance(

        rectangles["master_1"],

        rectangles["living_1"],
    )

    check(
        "Hard zero-distance requirement satisfied",

        hard_distance == 0,
    )

    check(
        "Soft distance is exactly 240 inches",

        soft_distance == 240,
    )

    check(
        "Soft preference deliberately unsatisfied",

        soft_distance > soft_near[0]["distance"],
    )

    report = verify_solved_hard_near_constraints(
        context,
        solver,
        hard_near,
    )

    check(
        "Mandatory near verification still succeeds",

        report["success"] is True,
    )

    # ========================================================
    # 5. INFEASIBLE FIXED GEOMETRY
    # ========================================================

    print("\n===== INFEASIBLE FIXED GEOMETRY =====")

    infeasible_cases = [

        # actual gap, maximum permitted gap

        (1, 0),

        (37, 36),

        (61, 60),

        (120, 24),

        (240, 0),
    ]

    for actual_gap, maximum_gap in infeasible_cases:

        raw_spec = make_spec(

            60, 60,

            [
                make_room("living_1", "LivingRoom"),
                make_room("master_1", "MasterRoom"),
                make_room("kitchen_1", "Kitchen"),
                make_room("dining_1", "DiningRoom"),
            ],

            [
                make_near(
                    "kitchen_1",
                    "dining_1",
                    maximum_gap / 12,
                ),
            ],
        )

        context, hard_near, _ = (
            build_near_test_model(raw_spec)
        )

        fix_rectangle(
            context,
            "kitchen_1",
            0, 0, 120, 120,
        )

        fix_rectangle(
            context,
            "dining_1",
            120 + actual_gap,
            0,
            120,
            120,
        )

        check(
            f"Gap {actual_gap}: threshold normalized",

            hard_near[0]["distance"] == maximum_gap,
        )

        check(
            f"Gap {actual_gap}: model structurally valid",

            context["model"].validate() == "",
        )

        solver, status = solve_near_test_model(
            context
        )

        check(
            f"Gap {actual_gap} exceeds "
            f"{maximum_gap}: infeasibility proven",

            status == cp_model.INFEASIBLE,
        )

    # ========================================================
    # 6. EXACT BOUNDARY CONDITIONS
    # ========================================================

    print("\n===== EXACT BOUNDARY CONDITIONS =====")

    boundary_thresholds = [
        0, 1, 12, 36, 60
    ]

    for threshold in boundary_thresholds:

        raw_spec = make_spec(

            60, 60,

            [
                make_room("living_1", "LivingRoom"),
                make_room("master_1", "MasterRoom"),
                make_room("kitchen_1", "Kitchen"),
                make_room("dining_1", "DiningRoom"),
            ],

            [
                make_near(
                    "kitchen_1",
                    "dining_1",
                    threshold / 12,
                ),
            ],
        )

        context, hard_near, _ = (
            build_near_test_model(raw_spec)
        )

        fix_rectangle(
            context,
            "kitchen_1",
            0, 0, 120, 120,
        )

        fix_rectangle(
            context,
            "dining_1",
            120 + threshold,
            0,
            120,
            120,
        )

        solver, status = solve_near_test_model(
            context
        )

        check(
            f"Boundary {threshold}: feasible",

            status in (
                cp_model.OPTIMAL,
                cp_model.FEASIBLE,
            ),
        )

        report = verify_solved_hard_near_constraints(

            context,

            solver,

            hard_near,
        )

        check(
            f"Boundary {threshold}: verification succeeds",

            report["success"] is True,
        )

        check(
            f"Boundary {threshold}: exact distance",

            report["geometry_report"]["evaluations"][0][
                "actual_distance"
            ] == threshold,
        )

        check(
            f"Boundary {threshold}: zero violation",

            report["maximum_violation_distance"] == 0,
        )

    # ========================================================
    # 7. CONTRADICTORY REGIONAL REQUIREMENTS
    # ========================================================

    print("\n===== CONTRADICTORY REGIONAL REQUIREMENTS =====")

    contradictory_spec = make_spec(

        120, 60,

        [
            make_room("living_1", "LivingRoom"),
            make_room("master_1", "MasterRoom"),
            make_room("kitchen_1", "Kitchen"),
            make_room("dining_1", "DiningRoom"),
        ],

        [
            make_location(
                "kitchen_1", "left"
            ),

            make_location(
                "dining_1", "right"
            ),

            make_near(
                "kitchen_1",
                "dining_1",
                0,
            ),
        ],
    )

    context, hard_near, _ = (
        build_near_test_model(
            contradictory_spec
        )
    )

    check(
        "Contradictory model structurally valid",

        context["model"].validate() == "",
    )

    solver, status = solve_near_test_model(
        context
    )

    check(
        "Opposite regions and zero distance infeasible",

        status == cp_model.INFEASIBLE,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    total_hard = sum(

        result["hard_near_requirements"]

        for result in case_results
    )

    total_soft = sum(

        result["soft_near_requirements"]

        for result in case_results
    )

    print("\n===== RESIDENTIAL CASE RESULTS =====")

    print(
        json.dumps(
            case_results,
            indent=4,
        )
    )

    print("\n===== DIVERSE NEAR TEST SUMMARY =====")

    print(
        json.dumps(
            {

                "version": "1.0",

                "feasible_residential_cases":
                    len(case_results),

                "infeasible_fixed_cases":
                    len(infeasible_cases),

                "contradictory_regional_cases":
                    1,

                "exact_boundary_cases":
                    len(boundary_thresholds),

                "residential_hard_requirements_verified":
                    total_hard,

                "residential_soft_requirements_preserved":
                    total_soft,

                "metric_conversion_verified":
                    True,

                "default_distance_verified":
                    True,

                "soft_deferment_verified":
                    True,

                "connectivity_compatibility_verified":
                    True,

                "directional_compatibility_verified":
                    True,

                "independent_distance_crosscheck":
                    True,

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
        "\nAll diverse hard near constraint tests passed!"
    )


if __name__ == "__main__":

    main()

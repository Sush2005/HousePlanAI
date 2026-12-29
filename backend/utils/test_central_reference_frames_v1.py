
"""
Central Reference Frame Tests
=============================

Stage 4 - Milestone 5 - Step 5.9.2

Tests the distinction between building-relative
and plot-relative central placement.
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    execute_directional_solver,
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
# 1. TEST CONFIGURATION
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

def create_context(
    relationships,
    include_garden=False,
):

    rooms = deepcopy(BASE_ROOMS)

    if include_garden:

        rooms.append(
            make_room("garden_1", "Garden")
        )

    specification = make_spec(
        90,
        90,
        rooms,
        relationships,
    )

    return build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )


def fix_building_footprint(
    context,
    x,
    y,
    width,
    length,
):

    # Input measurements are in feet.
    # CP-SAT geometry is stored in inches.

    model = context["model"]

    building = context["building_variables"]

    fixed_values = {
        "x": x * 12,
        "y": y * 12,
        "width": width * 12,
        "length": length * 12,
    }

    for key, value in fixed_values.items():

        model.add(
            building[key] == value
        )


def is_centered_in_reference(
    rectangle,
    reference,
):

    center_x2 = (
        2 * rectangle["x"]
        + rectangle["width"]
    )

    center_y2 = (
        2 * rectangle["y"]
        + rectangle["length"]
    )

    relative_x2 = (
        center_x2 - 2 * reference["x"]
    )

    relative_y2 = (
        center_y2 - 2 * reference["y"]
    )

    return (
        2 * reference["width"]
        <= 3 * relative_x2
        <= 4 * reference["width"]

        and

        2 * reference["length"]
        <= 3 * relative_y2
        <= 4 * reference["length"]
    )


def get_plot_reference(context):

    return {
        "x": 0,
        "y": 0,
        "width": context["plot"]["width"],
        "length": context["plot"]["length"],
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


# ============================================================
# 3. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== CENTRAL REFERENCE FRAME TESTS ====="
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
    # CASE 1: OFFSET BUILDING CENTER
    # ========================================================

    print("\n--- Offset building center ---")

    context = create_context([
        make_relationship(
            "central",
            "living_1",
        ),
    ])

    fix_building_footprint(
        context,
        x=0,
        y=15,
        width=30,
        length=45,
    )

    result, geometry = solve_context(
        context
    )

    living = geometry["rectangles"][
        "living_1"
    ]

    building = geometry["building"]

    plot = get_plot_reference(context)

    check(
        "Offset building execution successful",
        result["success"],
    )

    check(
        "Living room central within building",
        is_centered_in_reference(
            living,
            building,
        ),
    )

    check(
        "Living room not central within plot",
        not is_centered_in_reference(
            living,
            plot,
        ),
    )

    check(
        "Fixed building origin preserved",
        building["x"] == 0
        and building["y"] == 180,
    )

    check(
        "Fixed building dimensions preserved",
        building["width"] == 360
        and building["length"] == 540,
    )

    check(
        "Offset building geometry verified",
        result["geometry_verified"],
    )

    summaries.append({
        "configuration": "Offset building center",
        "status": result["solver_status"],
        "building_center": True,
        "plot_center": False,
    })


    # ========================================================
    # CASE 2: PLOT CENTER BUT NOT BUILDING CENTER
    # ========================================================

    print("\n--- Plot-relative center ---")

    context = create_context([
        make_relationship(
            "located_in",
            "living_1",
            location="center",
        ),
    ])

    fix_building_footprint(
        context,
        x=0,
        y=15,
        width=45,
        length=60,
    )

    # Force the living-room center to x = 40 ft.
    # This is inside the plot's middle third,
    # but outside the building's middle third.

    variables = context["room_variables"][
        "living_1"
    ]

    context["model"].add(
        variables["center_x2"]
        == 2 * 40 * 12
    )

    result, geometry = solve_context(
        context
    )

    living = geometry["rectangles"][
        "living_1"
    ]

    check(
        "Plot center execution successful",
        result["success"],
    )

    check(
        "Living room central within plot",
        is_centered_in_reference(
            living,
            get_plot_reference(context),
        ),
    )

    check(
        "Living room not central within building",
        not is_centered_in_reference(
            living,
            geometry["building"],
        ),
    )

    check(
        "Plot center geometry verified",
        result["geometry_verified"],
    )

    summaries.append({
        "configuration": "Plot-relative center",
        "status": result["solver_status"],
        "building_center": False,
        "plot_center": True,
    })


    # ========================================================
    # CASE 3: BUILDING CENTER AND PLOT LEFT
    # ========================================================

    print("\n--- Building center and plot left ---")

    relationships = [
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "living_1",
            location="left",
        ),
    ]

    context = create_context(
        relationships
    )

    fix_building_footprint(
        context,
        x=0,
        y=15,
        width=30,
        length=45,
    )

    result, geometry = solve_context(
        context
    )

    living = geometry["rectangles"][
        "living_1"
    ]

    check(
        "Mixed reference frame execution successful",
        result["success"],
    )

    check(
        "Building-relative central requirement",
        is_centered_in_reference(
            living,
            geometry["building"],
        ),
    )

    check(
        "Plot-relative left requirement",
        3 * (
            2 * living["x"]
            + living["width"]
        )
        <= 2 * context["plot"]["width"],
    )

    check(
        "Both mandatory relationships verified",
        result[
            "all_hard_relationships_verified"
        ],
    )

    check(
        "Both relationships independently satisfied",
        all(
            check_relationship(
                relationship,
                geometry["rectangles"],
                geometry["building"],
                context["plot"],
                set(),
            )
            for relationship in relationships
        ),
    )

    summaries.append({
        "configuration": "Building center and plot left",
        "status": result["solver_status"],
        "building_center": True,
        "plot_left": True,
    })


    # ========================================================
    # CASE 4: BOTH CENTRAL REQUIREMENTS
    # ========================================================

    print("\n--- Both central reference frames ---")

    context = create_context([
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "living_1",
            location="center",
        ),
    ])

    fix_building_footprint(
        context,
        x=15,
        y=15,
        width=60,
        length=60,
    )

    result, geometry = solve_context(
        context
    )

    living = geometry["rectangles"][
        "living_1"
    ]

    check(
        "Dual center execution successful",
        result["success"],
    )

    check(
        "Building center satisfied",
        is_centered_in_reference(
            living,
            geometry["building"],
        ),
    )

    check(
        "Plot center satisfied",
        is_centered_in_reference(
            living,
            get_plot_reference(context),
        ),
    )

    check(
        "Both central requirements counted",
        result["total_hard_directional"] == 2,
    )

    check(
        "Both central requirements verified",
        result[
            "all_hard_relationships_verified"
        ],
    )

    summaries.append({
        "configuration": "Both central frames",
        "status": result["solver_status"],
        "building_center": True,
        "plot_center": True,
    })


    # ========================================================
    # CASE 5: OUTDOOR CENTRAL PLACEMENT
    # ========================================================

    print("\n--- Outdoor central placement ---")

    context = create_context(
        [
            make_relationship(
                "central",
                "living_1",
            ),

            make_relationship(
                "central",
                "garden_1",
            ),
        ],

        include_garden=True,
    )

    fix_building_footprint(
        context,
        x=0,
        y=15,
        width=30,
        length=45,
    )

    result, geometry = solve_context(
        context
    )

    living = geometry["rectangles"][
        "living_1"
    ]

    garden = geometry["rectangles"][
        "garden_1"
    ]

    check(
        "Outdoor central execution successful",
        result["success"],
    )

    check(
        "Indoor living room uses building center",
        is_centered_in_reference(
            living,
            geometry["building"],
        ),
    )

    check(
        "Outdoor garden uses plot center",
        is_centered_in_reference(
            garden,
            get_plot_reference(context),
        ),
    )

    check(
        "Garden not centered within building",
        not is_centered_in_reference(
            garden,
            geometry["building"],
        ),
    )

    check(
        "Indoor and outdoor geometry verified",
        result["geometry_verified"],
    )

    check(
        "Garden remains outside building",
        garden["x"]
        >= geometry["building"]["x"]
        + geometry["building"]["width"],
    )

    summaries.append({
        "configuration": "Outdoor central placement",
        "status": result["solver_status"],
        "living_building_center": True,
        "garden_plot_center": True,
    })


    # ========================================================
    # CASE 6: INCOMPATIBLE REFERENCE FRAMES
    # ========================================================

    print("\n--- Incompatible reference frames ---")

    context = create_context([
        make_relationship(
            "central",
            "living_1",
        ),

        make_relationship(
            "located_in",
            "living_1",
            location="center",
        ),
    ])

    fix_building_footprint(
        context,
        x=0,
        y=15,
        width=30,
        length=45,
    )

    execution = execute_directional_solver(
        context
    )

    result = execution["result"]

    check(
        "Incompatible reference frames detected",
        result["solver_status"] == "INFEASIBLE",
    )

    check(
        "Infeasibility mathematically proven",
        result["infeasibility_proven"],
    )

    check(
        "No incompatible solution returned",
        not result["solution_available"],
    )

    check(
        "Incompatible geometry not certified",
        not result["geometry_verified"],
    )

    check(
        "Verification skipped for infeasible model",
        not result["verification_performed"],
    )

    summaries.append({
        "configuration": "Incompatible reference frames",
        "status": result["solver_status"],
        "infeasibility_proven": True,
    })


    # ========================================================
    # 4. FINAL COVERAGE
    # ========================================================

    check(
        "All six configurations executed",
        len(summaries) == 6,
    )

    check(
        "Five feasible configurations",
        sum(
            summary["status"]
            in ("OPTIMAL", "FEASIBLE")
            for summary in summaries
        ) == 5,
    )

    check(
        "One proven infeasible configuration",
        sum(
            summary["status"] == "INFEASIBLE"
            for summary in summaries
        ) == 1,
    )

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summaries)
        ) == summaries,
    )

    print(
        "\n===== REFERENCE FRAME SUMMARY ====="
    )

    print(
        json.dumps(
            summaries,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Configurations:", len(summaries))

    print("Feasible configurations:", 5)

    print("Infeasible configurations:", 1)

    print("Tests passed:", passed)

    print(
        "\nAll central reference frame tests passed!"
    )


if __name__ == "__main__":

    main()

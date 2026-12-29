
"""
Reified Contact Constraint Tests
================================

Stage 4 - Milestone 6 - Step 6.3
"""

import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    initialize_connectivity_information,
    create_cp_sat_solver,
    create_reified_contact_variables,
    require_reified_contact,
    get_reified_contact_summary,
    extract_solved_reified_contacts,
    evaluate_shared_boundary_requirement,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_spec,
)


SOURCE = "living_1"
TARGET = "kitchen_1"


def create_context():

    rooms = [

        make_room(
            SOURCE,
            "LivingRoom",
        ),

        make_room(
            TARGET,
            "Kitchen",
        ),
    ]

    specification = make_spec(
        90,
        90,
        rooms,
        [],
    )

    context = build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )

    initialize_connectivity_information(
        context
    )

    return context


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

    values = {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
    }

    for key, value in values.items():

        model.add(
            variables[key] == value
        )


def extract_rectangle(
    context,
    solver,
    room_id,
):

    variables = context[
        "room_variables"
    ][room_id]

    return {

        "room_id": room_id,

        **{
            key: solver.value(
                variables[key]
            )

            for key in (
                "x",
                "y",
                "width",
                "length",
            )
        },
    }


def solve_context(context):

    solver = create_cp_sat_solver(
        TEST_CONFIG
    )

    status = solver.solve(
        context["model"]
    )

    return (
        solver,
        solver.status_name(status),
    )


def raises_value_error(function):

    try:
        function()

    except ValueError:
        return True

    return False


def main():

    print(
        "\n===== REIFIED CONTACT CONSTRAINT TESTS ====="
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
    # 1. CONTACT VARIABLE CREATION
    # ========================================================

    print("\n--- Contact variable creation ---")

    context = create_context()

    initial_constraints = len(
        context["model"].proto.constraints
    )

    record = create_reified_contact_variables(
        context,
        SOURCE,
        TARGET,
    )

    check(
        "Four contact sides created",
        len(record["side_indicators"]) == 4,
    )

    check(
        "Activation variable created",
        record["contact_active"] is not None,
    )

    check(
        "Contact initially optional",
        not record["mandatory"],
    )

    check(
        "Twenty conditional constraints",
        record["conditional_constraints"] == 20,
    )

    check(
        "One selection constraint",
        record["selection_constraints"] == 1,
    )

    check(
        "Twenty-one model constraints added",
        len(context["model"].proto.constraints)
        - initial_constraints == 21,
    )

    check(
        "CP-SAT model valid",
        context["model"].validate() == "",
    )


    # ========================================================
    # 2. CONTACT REUSE
    # ========================================================

    print("\n--- Contact definition reuse ---")

    before = len(
        context["model"].proto.constraints
    )

    reused = create_reified_contact_variables(
        context,
        SOURCE,
        TARGET,
    )

    check(
        "Identical contact definition reused",
        reused is record,
    )

    check(
        "No duplicate constraints added",
        len(context["model"].proto.constraints)
        == before,
    )

    reordered = create_reified_contact_variables(
        context,
        SOURCE,
        TARGET,
        allowed_sides=[
            "front",
            "rear",
            "right",
            "left",
        ],
    )

    check(
        "Side ordering does not duplicate contact",
        reordered is record,
    )


    # ========================================================
    # 3. MANDATORY ACTIVATION
    # ========================================================

    print("\n--- Mandatory activation ---")

    require_reified_contact(
        context,
        record,
    )

    check(
        "Contact marked mandatory",
        record["mandatory"],
    )

    check(
        "Activation constraint added",
        len(context["model"].proto.constraints)
        == before + 1,
    )

    require_reified_contact(
        context,
        record,
    )

    check(
        "Repeated activation adds no duplicates",
        len(context["model"].proto.constraints)
        == before + 1,
    )

    summary = get_reified_contact_summary(
        context
    )

    check(
        "Five Boolean variables counted",
        summary["total_boolean_variables"] == 5,
    )

    check(
        "Twenty-two contact constraints counted",
        summary["total_contact_constraints"] == 22,
    )

    check(
        "Summary JSON serialization",
        json.loads(json.dumps(summary))
        == summary,
    )


    # ========================================================
    # 4. ALL FOUR CONTACT SIDES
    # ========================================================

    print("\n--- Four mandatory contact sides ---")

    # Living room: 12 ft x 12 ft
    # Kitchen: 8 ft x 8 ft
    # All coordinates are inches.

    cases = [

        ("left", 204, 324),

        ("right", 444, 324),

        ("rear", 324, 204),

        ("front", 324, 444),
    ]

    for side, target_x, target_y in cases:

        context = create_context()

        fix_rectangle(
            context,
            SOURCE,
            300,
            300,
            144,
            144,
        )

        fix_rectangle(
            context,
            TARGET,
            target_x,
            target_y,
            96,
            96,
        )

        record = create_reified_contact_variables(
            context,
            SOURCE,
            TARGET,
        )

        require_reified_contact(
            context,
            record,
        )

        solver, status = solve_context(
            context
        )

        check(
            f"{side}: feasible solution",
            status in {"OPTIMAL", "FEASIBLE"},
        )

        contacts = extract_solved_reified_contacts(
            context,
            solver,
        )

        contact = contacts[0]

        check(
            f"{side}: contact active",
            contact["active"],
        )

        check(
            f"{side}: correct side selected",
            contact["selected_sides"] == [side],
        )

        a = extract_rectangle(
            context,
            solver,
            SOURCE,
        )

        b = extract_rectangle(
            context,
            solver,
            TARGET,
        )

        verification = (
            evaluate_shared_boundary_requirement(
                a,
                b,
                allowed_sides=[side],
            )
        )

        check(
            f"{side}: independently verified",
            verification["satisfied"],
        )

        check(
            f"{side}: shared length is 96 inches",
            verification["geometry"][
                "maximum_shared_length"
            ] == 96,
        )


    # ========================================================
    # 5. DYNAMIC SIDE SELECTION
    # ========================================================

    print("\n--- Dynamic side selection ---")

    context = create_context()

    record = create_reified_contact_variables(
        context,
        SOURCE,
        TARGET,
    )

    require_reified_contact(
        context,
        record,
    )

    solver, status = solve_context(context)

    check(
        "Unfixed room positions solved",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    contact = extract_solved_reified_contacts(
        context,
        solver,
    )[0]

    check(
        "Exactly one side selected",
        len(contact["selected_sides"]) == 1,
    )

    a = extract_rectangle(
        context,
        solver,
        SOURCE,
    )

    b = extract_rectangle(
        context,
        solver,
        TARGET,
    )

    verification = (
        evaluate_shared_boundary_requirement(
            a,
            b,
            allowed_sides=contact["selected_sides"],
        )
    )

    check(
        "Dynamic contact independently verified",
        verification["satisfied"],
    )


    # ========================================================
    # 6. CONTACT THRESHOLDS
    # ========================================================

    print("\n--- Contact thresholds ---")

    for shared_length in (35, 36, 37):

        context = create_context()

        fix_rectangle(
            context,
            SOURCE,
            300,
            300,
            144,
            144,
        )

        fix_rectangle(
            context,
            TARGET,
            444,
            444 - shared_length,
            96,
            96,
        )

        record = create_reified_contact_variables(
            context,
            SOURCE,
            TARGET,
        )

        require_reified_contact(
            context,
            record,
        )

        solver, status = solve_context(
            context
        )

        expected_feasible = (
            shared_length >= 36
        )

        check(
            f"{shared_length} inches: expected status",
            (
                status in {"OPTIMAL", "FEASIBLE"}
                if expected_feasible
                else status == "INFEASIBLE"
            ),
        )

        if expected_feasible:

            a = extract_rectangle(
                context,
                solver,
                SOURCE,
            )

            b = extract_rectangle(
                context,
                solver,
                TARGET,
            )

            result = (
                evaluate_shared_boundary_requirement(
                    a,
                    b,
                )
            )

            check(
                f"{shared_length} inches: verified",
                result["satisfied"]
                and result["geometry"][
                    "maximum_shared_length"
                ] == shared_length,
            )


    # ========================================================
    # 7. INVALID MANDATORY CONTACTS
    # ========================================================

    print("\n--- Invalid mandatory contacts ---")

    invalid_cases = [

        (
            "Corner contact",
            444,
            444,
            None,
        ),

        (
            "One-inch gap",
            445,
            324,
            None,
        ),

        (
            "Interior overlap",
            443,
            324,
            None,
        ),

        (
            "Incorrect allowed side",
            444,
            324,
            ["left"],
        ),
    ]

    for name, x, y, allowed_sides in invalid_cases:

        context = create_context()

        fix_rectangle(
            context,
            SOURCE,
            300,
            300,
            144,
            144,
        )

        fix_rectangle(
            context,
            TARGET,
            x,
            y,
            96,
            96,
        )

        record = create_reified_contact_variables(
            context,
            SOURCE,
            TARGET,
            allowed_sides=allowed_sides,
        )

        require_reified_contact(
            context,
            record,
        )

        solver, status = solve_context(
            context
        )

        check(
            f"{name}: infeasibility proven",
            status == "INFEASIBLE",
        )


    # ========================================================
    # 8. OPTIONAL CONTACT
    # ========================================================

    print("\n--- Optional contact ---")

    context = create_context()

    fix_rectangle(
        context,
        SOURCE,
        300,
        300,
        144,
        144,
    )

    fix_rectangle(
        context,
        TARGET,
        500,
        324,
        96,
        96,
    )

    record = create_reified_contact_variables(
        context,
        SOURCE,
        TARGET,
    )

    solver, status = solve_context(context)

    check(
        "Disconnected optional contact feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    contact = extract_solved_reified_contacts(
        context,
        solver,
    )[0]

    check(
        "Optional contact inactive",
        not contact["active"],
    )

    check(
        "No contact side selected",
        contact["selected_sides"] == [],
    )

    check(
        "Optional contact remains non-mandatory",
        not contact["mandatory"],
    )


    # ========================================================
    # 9. INVALID INPUT VALIDATION
    # ========================================================

    print("\n--- Invalid input validation ---")

    context = create_context()

    check(
        "Unknown source rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                "unknown",
                TARGET,
            )
        ),
    )

    check(
        "Unknown target rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                SOURCE,
                "unknown",
            )
        ),
    )

    check(
        "Self-contact rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                SOURCE,
                SOURCE,
            )
        ),
    )

    check(
        "Zero minimum rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                SOURCE,
                TARGET,
                minimum=0,
            )
        ),
    )

    check(
        "Invalid contact side rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                SOURCE,
                TARGET,
                allowed_sides=["diagonal"],
            )
        ),
    )

    check(
        "Empty contact sides rejected",
        raises_value_error(
            lambda: create_reified_contact_variables(
                context,
                SOURCE,
                TARGET,
                allowed_sides=[],
            )
        ),
    )

    check(
        "Invalid contact record rejected",
        raises_value_error(
            lambda: require_reified_contact(
                context,
                {},
            )
        ),
    )

    check(
        "Invalid requests create no contact definitions",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 0,
    )


    # ========================================================
    # 10. FINAL SUMMARY
    # ========================================================

    print("\n===== REIFIED CONTACT SUMMARY =====")

    print(
        json.dumps(
            summary,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll reified contact constraint tests passed!"
    )


if __name__ == "__main__":

    main()

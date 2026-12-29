
"""
Adjacency Constraint Tests
==========================

Stage 4 - Milestone 6 - Step 6.4
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    initialize_connectivity_information,
    canonicalize_contact_pair,
    get_or_create_canonical_contact,
    add_hard_adjacency_constraint,
    add_all_adjacency_constraints,
    get_adjacency_constraint_summary,
    get_reified_contact_summary,
    evaluate_shared_boundary_requirement,
    verify_fundamental_and_directional_geometry,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_spec,
)

from utils.test_connectivity_preparation_v1 import (
    relationship,
)

from utils.test_reified_contact_constraints_v1 import (
    fix_rectangle,
    extract_rectangle,
    solve_context,
    raises_value_error,
)


LIVING = "living_1"
KITCHEN = "kitchen_1"
DINING = "dining_1"
MASTER = "master_1"


BASE_ROOMS = [
    make_room(LIVING, "LivingRoom"),
    make_room(KITCHEN, "Kitchen"),
    make_room(DINING, "DiningRoom"),
    make_room(MASTER, "MasterRoom"),
]


def create_context(relationships=None):

    if relationships is None:
        relationships = []

    specification = make_spec(
        90,
        90,
        deepcopy(BASE_ROOMS),
        deepcopy(relationships),
    )

    context = build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )

    initialize_connectivity_information(
        context
    )

    return context


def adjacency(
    source,
    target,
    priority="hard",
):

    return relationship(
        "adjacent_to",
        source,
        target,
        priority=priority,
    )


def verify_adjacency(
    context,
    solver,
    source,
    target,
):

    a = extract_rectangle(
        context,
        solver,
        source,
    )

    b = extract_rectangle(
        context,
        solver,
        target,
    )

    return evaluate_shared_boundary_requirement(
        a,
        b,
    )["satisfied"]


def main():

    print("\n===== ADJACENCY CONSTRAINT TESTS =====")

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(
            f"Test {passed}: {name} - PASS"
        )

    # ========================================================
    # 1. CANONICAL CONTACT PAIRS
    # ========================================================

    print("\n--- Canonical contact pairs ---")

    forward = canonicalize_contact_pair(
        "room_a",
        "room_b",
        ["right"],
    )

    reverse = canonicalize_contact_pair(
        "room_b",
        "room_a",
        ["left"],
    )

    check(
        "Forward source preserved",
        forward["source"] == "room_a",
    )

    check(
        "Reverse source normalized",
        reverse["source"] == "room_a",
    )

    check(
        "Reverse target normalized",
        reverse["target"] == "room_b",
    )

    check(
        "Reverse contact side transformed",
        reverse["allowed_sides"] == ["right"],
    )

    check(
        "Reversal correctly recorded",
        reverse["reversed"]
        and not forward["reversed"],
    )

    check(
        "Self-contact rejected",
        raises_value_error(
            lambda: canonicalize_contact_pair(
                "room_a",
                "room_a",
            )
        ),
    )

    # ========================================================
    # 2. AUTOMATIC ADJACENCY APPLICATION
    # ========================================================

    print("\n--- Automatic adjacency application ---")

    relationships = [

        adjacency(KITCHEN, DINING),

        adjacency(DINING, LIVING),

        adjacency(
            LIVING,
            MASTER,
            priority="soft",
        ),
    ]

    context = create_context(
        relationships
    )

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    summary = add_all_adjacency_constraints(
        context
    )

    check(
        "Adjacency initialized",
        summary["initialized"],
    )

    check(
        "Two hard adjacency requirements",
        summary["total_hard_adjacency"] == 2,
    )

    check(
        "Two hard requirements applied",
        summary["applied_hard_adjacency"] == 2,
    )

    check(
        "One soft adjacency preserved",
        summary["total_soft_adjacency"] == 1,
    )

    check(
        "Soft adjacency deferred",
        summary["soft_adjacency_deferred"] == 1,
    )

    check(
        "Two unique contact definitions",
        summary["unique_contact_definitions"] == 2,
    )

    check(
        "All mandatory adjacency covered",
        summary["all_hard_adjacency_covered"],
    )

    check(
        "Adjacency does not require doors",
        not summary["requires_direct_access"],
    )

    check(
        "Original inputs unchanged",
        context["prepared_inputs"]
        == original_inputs,
    )

    check(
        "Duplicate initialization rejected",
        raises_value_error(
            lambda: add_all_adjacency_constraints(
                context
            )
        ),
    )

    check(
        "Mathematical model valid",
        context["model"].validate() == "",
    )

    check(
        "Summary JSON serialization",
        json.loads(json.dumps(summary))
        == summary,
    )

    # ========================================================
    # 3. SOLVE MULTIPLE ADJACENCIES
    # ========================================================

    print("\n--- Multiple adjacency solving ---")

    solver, status = solve_context(
        context
    )

    check(
        "Multiple adjacency configuration feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Kitchen and dining adjacent",
        verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    check(
        "Dining and living adjacent",
        verify_adjacency(
            context,
            solver,
            DINING,
            LIVING,
        ),
    )

    check(
        "Previous geometry layers verified",
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )["success"],
    )

    # ========================================================
    # 4. REVERSED CONTACT REUSE
    # ========================================================

    print("\n--- Reversed contact reuse ---")

    context = create_context()

    first = get_or_create_canonical_contact(
        context,
        KITCHEN,
        DINING,
        allowed_sides=["right"],
    )

    second = get_or_create_canonical_contact(
        context,
        DINING,
        KITCHEN,
        allowed_sides=["left"],
    )

    check(
        "Reversed contact definition reused",
        first is second,
    )

    check(
        "Only one contact definition created",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 1,
    )

    # ========================================================
    # 5. REVERSE SEMANTIC REQUIREMENTS
    # ========================================================

    print("\n--- Reverse semantic requirements ---")

    context = create_context([
        adjacency(KITCHEN, DINING),
        adjacency(DINING, KITCHEN),
    ])

    prepared_count = len(
        context["connectivity_information"]
        ["hard"]["adjacency"]
    )

    reverse_summary = (
        add_all_adjacency_constraints(
            context
        )
    )

    check(
        "All normalized requirements preserved",
        reverse_summary[
            "applied_hard_adjacency"
        ] == prepared_count,
    )

    check(
        "Equivalent adjacency uses one contact",
        reverse_summary[
            "unique_contact_definitions"
        ] == 1,
    )

    check(
        "Contact reuse counted correctly",
        reverse_summary[
            "reused_contact_requirements"
        ] == prepared_count - 1,
    )

    check(
        "Only one mandatory contact activation",
        get_reified_contact_summary(
            context
        )["mandatory_contacts"] == 1,
    )

    solver, status = solve_context(
        context
    )

    check(
        "Reversed adjacency configuration feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Reversed adjacency independently verified",
        verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    # ========================================================
    # 6. DIRECTIONAL AND ADJACENCY COMBINATION
    # ========================================================

    print("\n--- Combined directional constraints ---")

    context = create_context([

        adjacency(KITCHEN, DINING),

        relationship(
            "left_of",
            KITCHEN,
            DINING,
        ),
    ])

    add_all_adjacency_constraints(
        context
    )

    solver, status = solve_context(
        context
    )

    check(
        "Combined configuration feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    kitchen = extract_rectangle(
        context,
        solver,
        KITCHEN,
    )

    dining = extract_rectangle(
        context,
        solver,
        DINING,
    )

    check(
        "Kitchen directly left of dining",
        kitchen["x"] + kitchen["width"]
        == dining["x"],
    )

    check(
        "Combined adjacency independently verified",
        verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    check(
        "Fundamental and directional layers valid",
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )["success"],
    )

    # ========================================================
    # 7. IMPOSSIBLE MANDATORY ADJACENCY
    # ========================================================

    print("\n--- Impossible mandatory adjacency ---")

    context = create_context([
        adjacency(KITCHEN, DINING),
    ])

    fix_rectangle(
        context,
        KITCHEN,
        100,
        100,
        120,
        120,
    )

    fix_rectangle(
        context,
        DINING,
        300,
        100,
        120,
        120,
    )

    add_all_adjacency_constraints(
        context
    )

    solver, status = solve_context(
        context
    )

    check(
        "Disconnected hard adjacency infeasible",
        status == "INFEASIBLE",
    )

    # ========================================================
    # 8. SOFT ADJACENCY REMAINS OPTIONAL
    # ========================================================

    print("\n--- Soft adjacency deferral ---")

    context = create_context([
        adjacency(
            KITCHEN,
            DINING,
            priority="soft",
        ),
    ])

    fix_rectangle(
        context,
        KITCHEN,
        100,
        100,
        120,
        120,
    )

    fix_rectangle(
        context,
        DINING,
        300,
        100,
        120,
        120,
    )

    soft_summary = (
        add_all_adjacency_constraints(
            context
        )
    )

    check(
        "Soft adjacency not enforced",
        soft_summary[
            "applied_hard_adjacency"
        ] == 0,
    )

    check(
        "No mandatory contact created",
        get_reified_contact_summary(
            context
        )["mandatory_contacts"] == 0,
    )

    solver, status = solve_context(
        context
    )

    check(
        "Disconnected soft adjacency feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Unsatisfied soft preference preserved",
        soft_summary[
            "soft_adjacency_deferred"
        ] == 1
        and not verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    # ========================================================
    # 9. EMPTY AND INVALID REQUIREMENTS
    # ========================================================

    print("\n--- Empty and invalid requirements ---")

    context = create_context()

    empty_summary = (
        add_all_adjacency_constraints(
            context
        )
    )

    check(
        "Empty adjacency configuration accepted",
        empty_summary["initialized"],
    )

    check(
        "Zero mandatory adjacency",
        empty_summary[
            "applied_hard_adjacency"
        ] == 0,
    )

    check(
        "Empty coverage valid",
        empty_summary[
            "all_hard_adjacency_covered"
        ],
    )

    context = create_context([
        adjacency(
            KITCHEN,
            DINING,
            priority="soft",
        ),
    ])

    soft_record = context[
        "connectivity_information"
    ]["soft"]["adjacency"][0]

    check(
        "Soft record rejected as mandatory",
        raises_value_error(
            lambda: add_hard_adjacency_constraint(
                context,
                soft_record,
            )
        ),
    )

    check(
        "Invalid activation creates no contact",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 0,
    )

    # ========================================================
    # 10. FINAL SUMMARY
    # ========================================================

    print("\n===== ADJACENCY SUMMARY =====")

    print(
        json.dumps(
            summary,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll adjacency constraint tests passed!"
    )


if __name__ == "__main__":

    main()

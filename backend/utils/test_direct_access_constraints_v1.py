
"""
Connection and Access Constraint Tests
======================================

Stage 4 - Milestone 6 - Step 6.5
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    add_all_adjacency_constraints,
    add_all_direct_access_constraints,
    add_hard_direct_access_constraint,
    get_direct_access_constraint_summary,
    get_reified_contact_summary,
    verify_fundamental_and_directional_geometry,
)

from utils.test_adjacency_constraints_v1 import (
    create_context,
    adjacency,
    verify_adjacency,
    LIVING,
    KITCHEN,
    DINING,
    MASTER,
)

from utils.test_connectivity_preparation_v1 import (
    relationship,
)

from utils.test_reified_contact_constraints_v1 import (
    fix_rectangle,
    solve_context,
    raises_value_error,
)


def connection(source, target, priority="hard"):

    return relationship(
        "connected",
        source,
        target,
        priority=priority,
    )


def access(source, target, priority="hard"):

    return relationship(
        "access",
        source,
        target,
        priority=priority,
    )


def main():

    print("\n===== DIRECT ACCESS CONSTRAINT TESTS =====")

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. AUTOMATIC CONSTRAINT APPLICATION
    # ========================================================

    print("\n--- Automatic direct access application ---")

    context = create_context([

        connection(KITCHEN, DINING),

        access(DINING, LIVING),

        connection(
            LIVING,
            MASTER,
            priority="soft",
        ),

        access(
            MASTER,
            LIVING,
            priority="soft",
        ),
    ])

    original = deepcopy(context["prepared_inputs"])

    summary = add_all_direct_access_constraints(
        context
    )

    check(
        "Direct access initialized",
        summary["initialized"],
    )

    check(
        "One hard connection",
        summary["total_hard_connection"] == 1,
    )

    check(
        "One hard access",
        summary["total_hard_access"] == 1,
    )

    check(
        "Both mandatory requirements applied",
        summary["applied_hard_direct_access"] == 2,
    )

    check(
        "One soft connection preserved",
        summary["total_soft_connection"] == 1,
    )

    check(
        "One soft access preserved",
        summary["total_soft_access"] == 1,
    )

    check(
        "Both soft requirements deferred",
        summary["soft_direct_access_deferred"] == 2,
    )

    check(
        "Two unique contact definitions",
        summary["unique_contact_definitions"] == 2,
    )

    check(
        "All mandatory requirements covered",
        summary["all_hard_direct_access_covered"],
    )

    check(
        "Original inputs unchanged",
        context["prepared_inputs"] == original,
    )

    check(
        "Model valid",
        context["model"].validate() == "",
    )

    check(
        "Duplicate initialization rejected",
        raises_value_error(
            lambda: add_all_direct_access_constraints(
                context
            )
        ),
    )

    # ========================================================
    # 2. SEMANTIC REQUIREMENT PRESERVATION
    # ========================================================

    print("\n--- Direct access semantics ---")

    records = summary["applied_relationships"]

    check(
        "Connection type preserved",
        records[0]["type"] == "connected",
    )

    check(
        "Access type preserved",
        records[1]["type"] == "access",
    )

    check(
        "Connection source and target preserved",
        records[0]["source"] == KITCHEN
        and records[0]["target"] == DINING,
    )

    check(
        "Access source and target preserved",
        records[1]["source"] == DINING
        and records[1]["target"] == LIVING,
    )

    check(
        "Both require shared boundaries",
        all(
            record["requires_shared_boundary"]
            for record in records
        ),
    )

    check(
        "Both require direct access",
        all(
            record["requires_direct_access"]
            for record in records
        ),
    )

    check(
        "Door planning remains pending",
        all(
            record["door_planning_pending"]
            for record in records
        ),
    )

    check(
        "Two pending door requirements",
        summary["door_requirements_pending"] == 2,
    )

    check(
        "Doors not falsely marked implemented",
        not summary["doors_implemented"],
    )

    check(
        "Summary JSON serialization",
        json.loads(json.dumps(summary)) == summary,
    )

    # ========================================================
    # 3. SOLVING AND INDEPENDENT GEOMETRY CHECK
    # ========================================================

    print("\n--- Direct access solving ---")

    solver, status = solve_context(context)

    check(
        "Multiple direct access requirements feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Kitchen-dining boundary verified",
        verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    check(
        "Dining-living boundary verified",
        verify_adjacency(
            context,
            solver,
            DINING,
            LIVING,
        ),
    )

    check(
        "Previous geometry layers remain valid",
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )["success"],
    )

    # ========================================================
    # 4. CROSS-RELATIONSHIP CONTACT REUSE
    # ========================================================

    print("\n--- Cross-relationship contact reuse ---")

    context = create_context([

        adjacency(KITCHEN, DINING),

        connection(KITCHEN, DINING),

        access(DINING, KITCHEN),
    ])

    adjacency_summary = (
        add_all_adjacency_constraints(context)
    )

    reuse_summary = (
        add_all_direct_access_constraints(context)
    )

    contact_summary = get_reified_contact_summary(
        context
    )

    check(
        "One adjacency requirement preserved",
        adjacency_summary["applied_hard_adjacency"] == 1,
    )

    check(
        "Two direct access requirements preserved",
        reuse_summary["applied_hard_direct_access"] == 2,
    )

    check(
        "All three requirements share one contact",
        contact_summary["total_contact_definitions"] == 1,
    )

    check(
        "Only one mandatory activation",
        contact_summary["mandatory_contacts"] == 1,
    )

    check(
        "Only five Boolean variables",
        contact_summary["total_boolean_variables"] == 5,
    )

    check(
        "Only twenty-two mathematical constraints",
        contact_summary["total_contact_constraints"] == 22,
    )

    check(
        "Contact reuse with adjacency counted",
        reuse_summary["contacts_shared_with_adjacency"] == 1,
    )

    check(
        "Direct access reuse counted",
        reuse_summary["reused_contact_requirements"] == 1,
    )

    all_records = (
        adjacency_summary["applied_relationships"]
        + reuse_summary["applied_relationships"]
    )

    check(
        "All semantic records reference same contact",
        len({
            record["contact_id"]
            for record in all_records
        }) == 1,
    )

    check(
        "Adjacency and direct access semantics distinct",
        not all_records[0]["requires_direct_access"]
        and all(
            record["requires_direct_access"]
            for record in all_records[1:]
        ),
    )

    solver, status = solve_context(context)

    check(
        "Combined semantic requirements feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Shared contact independently verified",
        verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    # ========================================================
    # 5. MANDATORY DIRECT ACCESS INFEASIBILITY
    # ========================================================

    print("\n--- Impossible mandatory direct access ---")

    for name, builder in (
        ("Connection", connection),
        ("Access", access),
    ):

        context = create_context([
            builder(KITCHEN, DINING)
        ])

        fix_rectangle(
            context,
            KITCHEN,
            100, 100, 120, 120,
        )

        fix_rectangle(
            context,
            DINING,
            300, 100, 120, 120,
        )

        add_all_direct_access_constraints(
            context
        )

        solver, status = solve_context(context)

        check(
            f"{name}: disconnected rooms infeasible",
            status == "INFEASIBLE",
        )

    # ========================================================
    # 6. SOFT DIRECT ACCESS DEFERRAL
    # ========================================================

    print("\n--- Soft direct access deferral ---")

    context = create_context([

        connection(
            KITCHEN,
            DINING,
            priority="soft",
        ),

        access(
            DINING,
            KITCHEN,
            priority="soft",
        ),
    ])

    fix_rectangle(
        context,
        KITCHEN,
        100, 100, 120, 120,
    )

    fix_rectangle(
        context,
        DINING,
        300, 100, 120, 120,
    )

    soft_summary = (
        add_all_direct_access_constraints(context)
    )

    check(
        "No hard direct access applied",
        soft_summary["applied_hard_direct_access"] == 0,
    )

    check(
        "Both soft requirements preserved",
        soft_summary["soft_direct_access_deferred"] == 2,
    )

    check(
        "No contact definitions created",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 0,
    )

    solver, status = solve_context(context)

    check(
        "Disconnected soft requirements feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Unsatisfied soft geometry accepted",
        not verify_adjacency(
            context,
            solver,
            KITCHEN,
            DINING,
        ),
    )

    # ========================================================
    # 7. EMPTY AND INVALID REQUIREMENTS
    # ========================================================

    print("\n--- Empty and invalid requirements ---")

    context = create_context()

    empty_summary = (
        add_all_direct_access_constraints(context)
    )

    check(
        "Empty configuration accepted",
        empty_summary["initialized"],
    )

    check(
        "Zero direct access requirements",
        empty_summary["total_hard_direct_access"] == 0,
    )

    check(
        "Empty coverage valid",
        empty_summary["all_hard_direct_access_covered"],
    )

    context = create_context([

        connection(
            KITCHEN,
            DINING,
            priority="soft",
        ),

        adjacency(KITCHEN, DINING),
    ])

    information = context["connectivity_information"]

    soft_record = information["soft"]["connection"][0]

    adjacency_record = information["hard"]["adjacency"][0]

    check(
        "Soft connection rejected as mandatory",
        raises_value_error(
            lambda: add_hard_direct_access_constraint(
                context,
                soft_record,
            )
        ),
    )

    check(
        "Adjacency rejected as direct access",
        raises_value_error(
            lambda: add_hard_direct_access_constraint(
                context,
                adjacency_record,
            )
        ),
    )

    check(
        "Invalid requests create no contacts",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 0,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== DIRECT ACCESS SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll direct access constraint tests passed!"
    )


if __name__ == "__main__":

    main()


"""
Attachment Constraint Tests
===========================

Stage 4 - Milestone 6 - Step 6.6
"""

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    initialize_connectivity_information,
    add_all_adjacency_constraints,
    add_all_direct_access_constraints,
    add_all_attachment_constraints,
    add_hard_attachment_constraint,
    get_attachment_constraint_summary,
    get_reified_contact_summary,
    verify_fundamental_and_directional_geometry,
    evaluate_shared_boundary_requirement,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_spec,
)

from utils.test_adjacency_constraints_v1 import (
    adjacency,
)

from utils.test_direct_access_constraints_v1 import (
    connection,
    access,
)

from utils.test_reified_contact_constraints_v1 import (
    fix_rectangle,
    extract_rectangle,
    solve_context,
    raises_value_error,
)


LIVING = "living_1"
MASTER = "master_1"
COMMON = "common_1"
KITCHEN = "kitchen_1"
BATHROOM_1 = "bathroom_1"
BATHROOM_2 = "bathroom_2"
GARDEN = "garden_1"


def make_attached_room(
    room_id,
    room_type,
    parent,
):

    room = make_room(room_id, room_type)

    room["attached_to"] = parent

    return room


def create_context(
    relationships=None,
    include_attachments=True,
):

    rooms = [
        make_room(LIVING, "LivingRoom"),
        make_room(MASTER, "MasterRoom"),
        make_room(COMMON, "CommonRoom"),
        make_room(KITCHEN, "Kitchen"),
    ]

    if include_attachments:

        rooms.extend([
            make_attached_room(
                BATHROOM_1,
                "Bathroom",
                MASTER,
            ),

            make_attached_room(
                BATHROOM_2,
                "Bathroom",
                COMMON,
            ),

            make_attached_room(
                GARDEN,
                "Garden",
                LIVING,
            ),
        ])

    specification = make_spec(
        90,
        90,
        rooms,
        deepcopy(relationships or []),
    )

    context = build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )

    initialize_connectivity_information(
        context
    )

    return context


def verify_attachment(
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

    print("\n===== ATTACHMENT CONSTRAINT TESTS =====")

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. AUTOMATIC ATTACHMENT APPLICATION
    # ========================================================

    print("\n--- Automatic attachment application ---")

    context = create_context()

    original = deepcopy(context["prepared_inputs"])

    summary = add_all_attachment_constraints(
        context
    )

    check(
        "Attachment constraints initialized",
        summary["initialized"],
    )

    check(
        "Three attachments prepared",
        summary["total_attachments"] == 3,
    )

    check(
        "Three attachments applied",
        summary["applied_attachments"] == 3,
    )

    check(
        "Two indoor attachments",
        summary["indoor_attachments"] == 2,
    )

    check(
        "One indoor-outdoor attachment",
        summary["indoor_outdoor_attachments"] == 1,
    )

    check(
        "Three unique contact definitions",
        summary["unique_contact_definitions"] == 3,
    )

    check(
        "All attachments covered",
        summary["all_attachments_covered"],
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
            lambda: add_all_attachment_constraints(
                context
            )
        ),
    )

    # ========================================================
    # 2. ATTACHMENT SEMANTICS
    # ========================================================

    print("\n--- Attachment semantics ---")

    records = {
        record["source"]: record
        for record in summary[
            "applied_attachments_details"
        ]
    }

    check(
        "Master bathroom parent preserved",
        records[BATHROOM_1]["parent_room"] == MASTER,
    )

    check(
        "Common bathroom parent preserved",
        records[BATHROOM_2]["parent_room"] == COMMON,
    )

    check(
        "Garden parent preserved",
        records[GARDEN]["parent_room"] == LIVING,
    )

    check(
        "All attachments mandatory",
        all(
            record["priority"] == "hard"
            for record in records.values()
        ),
    )

    check(
        "All require shared boundaries",
        all(
            record["requires_shared_boundary"]
            for record in records.values()
        ),
    )

    check(
        "All require direct access",
        all(
            record["requires_direct_access"]
            for record in records.values()
        ),
    )

    check(
        "Bathroom remains indoor",
        not records[BATHROOM_1]["source_is_outdoor"],
    )

    check(
        "Garden remains outdoor",
        records[GARDEN]["source_is_outdoor"],
    )

    check(
        "Bathroom does not cross building boundary",
        not records[BATHROOM_1][
            "crosses_building_boundary"
        ],
    )

    check(
        "Garden crosses building boundary",
        records[GARDEN][
            "crosses_building_boundary"
        ],
    )

    check(
        "Three pending door requirements",
        summary["door_requirements_pending"] == 3,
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
    # 3. SOLVE MULTIPLE ATTACHMENTS
    # ========================================================

    print("\n--- Multiple attachment solving ---")

    solver, status = solve_context(context)

    check(
        "Multiple attachments feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Master bathroom contact verified",
        verify_attachment(
            context,
            solver,
            BATHROOM_1,
            MASTER,
        ),
    )

    check(
        "Common bathroom contact verified",
        verify_attachment(
            context,
            solver,
            BATHROOM_2,
            COMMON,
        ),
    )

    check(
        "Living garden contact verified",
        verify_attachment(
            context,
            solver,
            GARDEN,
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

    print("\n--- Attachment contact reuse ---")

    context = create_context([
        adjacency(MASTER, BATHROOM_1),
        connection(BATHROOM_1, MASTER),
        access(MASTER, BATHROOM_1),
    ])

    add_all_adjacency_constraints(context)

    add_all_direct_access_constraints(context)

    reuse_summary = add_all_attachment_constraints(
        context
    )

    contact_summary = get_reified_contact_summary(
        context
    )

    check(
        "All three attachments preserved",
        reuse_summary["applied_attachments"] == 3,
    )

    check(
        "Attachment reuses relationship contact",
        reuse_summary[
            "contacts_shared_with_relationships"
        ] == 1,
    )

    check(
        "Only three geometric contacts created",
        contact_summary["total_contact_definitions"] == 3,
    )

    check(
        "Only three mandatory activations",
        contact_summary["mandatory_contacts"] == 3,
    )

    check(
        "Fifteen Boolean variables",
        contact_summary["total_boolean_variables"] == 15,
    )

    check(
        "Sixty-six contact constraints",
        contact_summary["total_contact_constraints"] == 66,
    )

    solver, status = solve_context(context)

    check(
        "Combined requirements feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    check(
        "Reused bathroom contact verified",
        verify_attachment(
            context,
            solver,
            BATHROOM_1,
            MASTER,
        ),
    )

    # ========================================================
    # 5. IMPOSSIBLE ATTACHMENT
    # ========================================================

    print("\n--- Impossible mandatory attachment ---")

    context = create_context()

    fix_rectangle(
        context,
        MASTER,
        100, 100, 144, 144,
    )

    fix_rectangle(
        context,
        BATHROOM_1,
        400, 100, 72, 96,
    )

    # Control: geometry without attachment enforcement
    # should remain feasible.

    solver, status = solve_context(context)

    check(
        "Disconnected geometry feasible before enforcement",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    add_all_attachment_constraints(context)

    solver, status = solve_context(context)

    check(
        "Disconnected attachment infeasibility proven",
        status == "INFEASIBLE",
    )

    # ========================================================
    # 6. INVALID ATTACHMENT REQUIREMENTS
    # ========================================================

    print("\n--- Invalid attachment requirements ---")

    context = create_context()

    original_attachment = deepcopy(
        context["prepared_inputs"]["attachments"][0]
    )

    invalid_cases = [

        (
            "Unknown source rejected",
            {"source": "unknown_room"},
        ),

        (
            "Unknown target rejected",
            {"target": "unknown_room"},
        ),

        (
            "Self-attachment rejected",
            {"target": original_attachment["source"]},
        ),

        (
            "Soft attachment rejected",
            {"priority": "soft"},
        ),

        (
            "Incorrect parent rejected",
            {"target": KITCHEN},
        ),

        (
            "Missing shared boundary requirement rejected",
            {"requires_shared_boundary": False},
        ),

        (
            "Missing direct access requirement rejected",
            {"requires_direct_access": False},
        ),

        (
            "Zero minimum boundary rejected",
            {"min_shared_boundary": 0},
        ),

        (
            "Invalid contact side rejected",
            {"allowed_sides": ["diagonal"]},
        ),
    ]

    for name, changes in invalid_cases:

        invalid_attachment = deepcopy(
            original_attachment
        )

        invalid_attachment.update(changes)

        check(
            name,
            raises_value_error(
                lambda: add_hard_attachment_constraint(
                    context,
                    invalid_attachment,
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
    # 7. EMPTY ATTACHMENT CONFIGURATION
    # ========================================================

    print("\n--- Empty attachment configuration ---")

    context = create_context(
        include_attachments=False,
    )

    empty_summary = add_all_attachment_constraints(
        context
    )

    check(
        "Empty configuration accepted",
        empty_summary["initialized"],
    )

    check(
        "Zero attachments prepared",
        empty_summary["total_attachments"] == 0,
    )

    check(
        "Zero attachments applied",
        empty_summary["applied_attachments"] == 0,
    )

    check(
        "Empty coverage valid",
        empty_summary["all_attachments_covered"],
    )

    check(
        "No pending door requirements",
        empty_summary["door_requirements_pending"] == 0,
    )

    check(
        "No contact definitions created",
        get_reified_contact_summary(
            context
        )["total_contact_definitions"] == 0,
    )

    solver, status = solve_context(context)

    check(
        "Empty attachment configuration feasible",
        status in {"OPTIMAL", "FEASIBLE"},
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== ATTACHMENT SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll attachment constraint tests passed!"
    )


if __name__ == "__main__":

    main()

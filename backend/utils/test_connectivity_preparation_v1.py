
"""
Connectivity Preparation Tests
==============================

Stage 4 - Milestone 6 - Step 6.1
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    classify_connectivity_relationship,
    validate_connectivity_relationship,
    prepare_connectivity_relationship,
    prepare_connectivity_attachment,
    initialize_connectivity_information,
    get_connectivity_relationship_summary,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_multiple_directional_requirements_v1 import (
    make_room,
    make_spec,
)


# ============================================================
# 1. TEST CONFIGURATION
# ============================================================

BASE_ROOMS = [

    make_room("living_1", "LivingRoom"),

    make_room("master_1", "MasterRoom"),

    make_room("kitchen_1", "Kitchen"),

    make_room("dining_1", "DiningRoom"),

    make_room("bathroom_1", "Bathroom"),

    make_room("garden_1", "Garden"),
]

BASE_ROOMS[4]["attached_to"] = "master_1"

BASE_ROOMS[5]["attached_to"] = "living_1"


def relationship(
    relationship_type,
    source,
    target,
    priority="hard",
    weight=5,
):
    result = {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if priority == "soft":

        result["weight"] = weight

    return result


BASE_RELATIONSHIPS = [

    relationship(
        "adjacent_to",
        "kitchen_1",
        "dining_1",
    ),

    relationship(
        "connected",
        "master_1",
        "living_1",
    ),

    relationship(
        "access",
        "living_1",
        "garden_1",
    ),

    relationship(
        "adjacent_to",
        "living_1",
        "dining_1",
        priority="soft",
        weight=8,
    ),

    relationship(
        "near",
        "kitchen_1",
        "living_1",
        priority="soft",
    ),

    relationship(
        "left_of",
        "kitchen_1",
        "dining_1",
    ),
]


def create_context(
    rooms=None,
    relationships=None,
):

    if rooms is None:

        rooms = BASE_ROOMS

    if relationships is None:

        relationships = BASE_RELATIONSHIPS

    specification = make_spec(
        90,
        90,
        deepcopy(rooms),
        deepcopy(relationships),
    )

    return build_directional_geometry_model(
        specification,
        config=TEST_CONFIG,
    )


def raises_value_error(function):

    try:

        function()

    except ValueError:

        return True

    return False


# ============================================================
# 2. MAIN TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== CONNECTIVITY PREPARATION TESTS ====="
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
    # 3. CLASSIFICATION TESTS
    # ========================================================

    print("\n--- Relationship classification ---")

    check(
        "Adjacency classified correctly",
        classify_connectivity_relationship(
            "adjacent_to"
        ) == "adjacency",
    )

    check(
        "Connection classified correctly",
        classify_connectivity_relationship(
            "connected"
        ) == "connection",
    )

    check(
        "Access classified correctly",
        classify_connectivity_relationship(
            "access"
        ) == "access",
    )

    check(
        "Near excluded from connectivity",
        classify_connectivity_relationship(
            "near"
        ) is None,
    )

    check(
        "Directional relationship excluded",
        classify_connectivity_relationship(
            "left_of"
        ) is None,
    )

    check(
        "Invalid relationship type rejected",
        raises_value_error(
            lambda: classify_connectivity_relationship(
                None
            )
        ),
    )


    # ========================================================
    # 4. CONTEXT PREPARATION
    # ========================================================

    print("\n--- Connectivity initialization ---")

    context = create_context()

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_constraint_count = len(
        context["model"].proto.constraints
    )

    information = (
        initialize_connectivity_information(
            context
        )
    )

    check(
        "Connectivity information initialized",
        "connectivity_information" in context,
    )

    check(
        "Connectivity version correct",
        information["version"] == "1.0",
    )

    check(
        "One hard adjacency",
        len(
            information["hard"]["adjacency"]
        ) == 1,
    )

    check(
        "One hard connection",
        len(
            information["hard"]["connection"]
        ) == 1,
    )

    check(
        "One hard access",
        len(
            information["hard"]["access"]
        ) == 1,
    )

    check(
        "One soft adjacency",
        len(
            information["soft"]["adjacency"]
        ) == 1,
    )

    check(
        "Soft preference weight preserved",
        information["soft"]["adjacency"][0][
            "weight"
        ] == 8,
    )

    check(
        "Two attachments prepared",
        len(information["attachments"]) == 2,
    )

    check(
        "Near relationship deferred",
        len(
            information["deferred"]["soft"]
        ) == 1
        and information["deferred"]["soft"][0][
            "type"
        ] == "near",
    )

    check(
        "Directional relationship preserved",
        len(
            information["non_connectivity"]["hard"]
        ) == 1,
    )

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"]
        == original_inputs,
    )

    check(
        "No mathematical constraints added",
        len(context["model"].proto.constraints)
        == original_constraint_count,
    )

    check(
        "Duplicate initialization rejected",
        raises_value_error(
            lambda: initialize_connectivity_information(
                context
            )
        ),
    )


    # ========================================================
    # 5. CONNECTIVITY SEMANTICS
    # ========================================================

    print("\n--- Connectivity semantics ---")

    adjacency = information["hard"]["adjacency"][0]

    connection = information["hard"]["connection"][0]

    access = information["hard"]["access"][0]

    check(
        "Adjacency requires shared boundary",
        adjacency["requires_shared_boundary"],
    )

    check(
        "Adjacency does not require direct access",
        not adjacency["requires_direct_access"],
    )

    check(
        "Connection requires direct access",
        connection["requires_direct_access"],
    )

    check(
        "Access requires direct access",
        access["requires_direct_access"],
    )

    check(
        "Minimum shared boundary is 36 inches",
        all(
            record["min_shared_boundary"] == 36

            for record in (
                adjacency,
                connection,
                access,
            )
        ),
    )

    check(
        "All four contact sides supported",
        set(adjacency["allowed_sides"])
        == {"left", "right", "rear", "front"},
    )


    # ========================================================
    # 6. ATTACHMENT SEMANTICS
    # ========================================================

    print("\n--- Attachment preparation ---")

    attachments = {

        item["source"]: item

        for item in information["attachments"]
    }

    check(
        "Bathroom attached to master bedroom",
        attachments["bathroom_1"]["target"]
        == "master_1",
    )

    check(
        "Garden attached to living room",
        attachments["garden_1"]["target"]
        == "living_1",
    )

    check(
        "All attachments mandatory",
        all(
            item["priority"] == "hard"

            for item in attachments.values()
        ),
    )

    check(
        "All attachments require direct access",
        all(
            item["requires_direct_access"]

            for item in attachments.values()
        ),
    )

    check(
        "All attachments require shared boundary",
        all(
            item["requires_shared_boundary"]

            for item in attachments.values()
        ),
    )

    check(
        "Attachment minimum length preserved",
        all(
            item["min_shared_boundary"] == 36

            for item in attachments.values()
        ),
    )


    # ========================================================
    # 7. NEGATIVE VALIDATION TESTS
    # ========================================================

    print("\n--- Invalid connectivity requirements ---")

    room_ids = set(context["room_ids"])

    check(
        "Unknown source rejected",
        raises_value_error(
            lambda: validate_connectivity_relationship(
                relationship(
                    "connected",
                    "unknown_room",
                    "living_1",
                ),
                room_ids,
            )
        ),
    )

    check(
        "Unknown target rejected",
        raises_value_error(
            lambda: validate_connectivity_relationship(
                relationship(
                    "access",
                    "living_1",
                    "unknown_room",
                ),
                room_ids,
            )
        ),
    )

    check(
        "Self-connection rejected",
        raises_value_error(
            lambda: validate_connectivity_relationship(
                relationship(
                    "connected",
                    "living_1",
                    "living_1",
                ),
                room_ids,
            )
        ),
    )

    check(
        "Invalid priority rejected",
        raises_value_error(
            lambda: validate_connectivity_relationship(
                relationship(
                    "connected",
                    "living_1",
                    "master_1",
                    priority="invalid",
                ),
                room_ids,
            )
        ),
    )

    check(
        "Unsupported connectivity type rejected",
        raises_value_error(
            lambda: prepare_connectivity_relationship(
                relationship(
                    "near",
                    "living_1",
                    "master_1",
                ),
                room_ids,
            )
        ),
    )

    invalid_attachment = deepcopy(
        attachments["bathroom_1"]
    )

    invalid_attachment["priority"] = "soft"

    check(
        "Soft attachment rejected",
        raises_value_error(
            lambda: prepare_connectivity_attachment(
                invalid_attachment,
                room_ids,
            )
        ),
    )

    invalid_attachment = deepcopy(
        attachments["bathroom_1"]
    )

    invalid_attachment["min_shared_boundary"] = 0

    check(
        "Zero attachment boundary rejected",
        raises_value_error(
            lambda: prepare_connectivity_attachment(
                invalid_attachment,
                room_ids,
            )
        ),
    )


    # ========================================================
    # 8. SUMMARY TESTS
    # ========================================================

    print("\n--- Connectivity summary ---")

    summary = (
        get_connectivity_relationship_summary(
            context
        )
    )

    check(
        "Three hard connectivity relationships",
        summary["total_hard_connectivity"] == 3,
    )

    check(
        "One soft connectivity relationship",
        summary["total_soft_connectivity"] == 1,
    )

    check(
        "Two attachments counted",
        summary["total_attachments"] == 2,
    )

    check(
        "Five mandatory connectivity requirements",
        summary["total_mandatory_connectivity"] == 5,
    )

    check(
        "Six total connectivity requirements",
        summary["total_connectivity_requirements"] == 6,
    )

    check(
        "One deferred soft relationship",
        summary["deferred_soft_relationships"] == 1,
    )

    check(
        "Constraints not falsely marked implemented",
        not summary["constraints_implemented"],
    )

    check(
        "Summary JSON serialization",
        json.loads(
            json.dumps(summary)
        ) == summary,
    )


    # ========================================================
    # 9. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- No connectivity requirements ---")

    rooms = deepcopy(BASE_ROOMS)

    for room in rooms:

        room.pop("attached_to", None)

    empty_context = create_context(
        rooms=rooms,
        relationships=[],
    )

    initialize_connectivity_information(
        empty_context
    )

    empty_summary = (
        get_connectivity_relationship_summary(
            empty_context
        )
    )

    check(
        "Empty connectivity configuration accepted",
        empty_summary["initialized"],
    )

    check(
        "Zero connectivity requirements",
        empty_summary[
            "total_connectivity_requirements"
        ] == 0,
    )

    check(
        "Zero attachments",
        empty_summary["total_attachments"] == 0,
    )


    # ========================================================
    # 10. FINAL SUMMARY
    # ========================================================

    print("\n===== CONNECTIVITY SUMMARY =====")

    print(
        json.dumps(
            summary,
            indent=4,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity preparation tests passed!"
    )


if __name__ == "__main__":

    main()

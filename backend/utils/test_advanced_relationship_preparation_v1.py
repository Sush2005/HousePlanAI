
"""
Advanced Relationship Preparation Tests
=======================================

Stage 4 - Milestone 7 - Step 7.1.3
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_connectivity_geometry_model,
    validate_advanced_preparation_prerequisites,
    create_empty_advanced_relationship_groups,
    prepare_advanced_relationships,
    collect_advanced_relationship_records,
    summarize_advanced_relationship_information,
    initialize_advanced_relationship_information,
    get_advanced_relationship_summary,
)


TEST_CONFIG = {

    "timeout_seconds": 30.0,

    "num_search_workers": 1,

    "random_seed": 42,

    "log_search_progress": False,
}


# ============================================================
# TEST HELPERS
# ============================================================

def create_raw_spec(include_relationships=True):

    rooms = [

        {
            "id": room_id,
            "type": room_type,
            "size": "medium",
        }

        for room_id, room_type in [

            ("living_1", "LivingRoom"),

            ("master_1", "MasterRoom"),

            ("kitchen_1", "Kitchen"),

            ("dining_1", "DiningRoom"),

            ("bathroom_1", "Bathroom"),

            ("pooja_1", "PoojaRoom"),
        ]
    ]

    relationships = [

        # HARD ADVANCED RELATIONSHIPS

        {
            "type": "near",
            "source": "kitchen_1",
            "target": "dining_1",
            "distance": 4,
            "unit": "ft",
            "priority": "hard",
        },

        {
            "type": "between",
            "source": "pooja_1",
            "targets": [
                "living_1",
                "dining_1",
            ],
            "axis": "horizontal",
            "priority": "hard",
        },

        {
            "type": "ordered_sequence",
            "rooms": [
                "bathroom_1",
                "pooja_1",
                "kitchen_1",
                "dining_1",
            ],
            "direction": "left_to_right",
            "location": "rear",
            "priority": "hard",
        },

        # SOFT ADVANCED RELATIONSHIPS

        {
            "type": "far_from",
            "source": "bathroom_1",
            "target": "kitchen_1",
            "distance": 8,
            "unit": "ft",
            "priority": "soft",
            "weight": 8,
        },

        {
            "type": "near",
            "source": "living_1",
            "target": "master_1",
            "priority": "soft",
            "weight": 5,
        },

        # PREVIOUSLY IMPLEMENTED RELATIONSHIPS

        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "dining_1",
            "priority": "hard",
        },

        {
            "type": "connected",
            "source": "living_1",
            "target": "dining_1",
            "priority": "hard",
        },

        {
            "type": "adjacent_to",
            "source": "kitchen_1",
            "target": "dining_1",
            "priority": "soft",
            "weight": 6,
        },
    ]

    return {

        "plot": {

            "width": 60,

            "length": 80,

            "unit": "ft",
        },

        "building": {

            "total_floors": 1,

            "floor_level": 0,
        },

        "house_type": "custom",

        "rooms": rooms,

        "relationships": (

            relationships

            if include_relationships

            else []
        ),
    }


def create_context(include_relationships=True):

    return build_connectivity_geometry_model(

        create_raw_spec(include_relationships),

        config=TEST_CONFIG,
    )


def raises_value_error(function):

    try:

        function()

    except ValueError:

        return True

    return False


# ============================================================
# MAIN TEST RUNNER
# ============================================================

def main():

    print(
        "\n===== ADVANCED RELATIONSHIP PREPARATION TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. EMPTY GROUP STRUCTURE
    # ========================================================

    groups = create_empty_advanced_relationship_groups()

    expected_categories = {

        "proximity",

        "intermediate_placement",

        "ordered_placement",
    }

    check(
        "Hard and soft groups created",
        set(groups) == {"hard", "soft"},
    )

    for priority in ["hard", "soft"]:

        check(
            f"{priority}: correct categories",

            set(groups[priority]) == expected_categories,
        )

        for category in expected_categories:

            check(
                f"{priority}/{category}: initially empty",

                groups[priority][category] == [],
            )

    groups["hard"]["proximity"].append("test")

    check(
        "Hard and soft lists independent",

        groups["soft"]["proximity"] == [],
    )

    check(
        "Different category lists independent",

        groups["hard"]["ordered_placement"] == [],
    )

    check(
        "New group creation independent",

        create_empty_advanced_relationship_groups()
        ["hard"]["proximity"] == [],
    )

    # ========================================================
    # 2. CONTEXT PREREQUISITES
    # ========================================================

    context = create_context()

    room_ids = validate_advanced_preparation_prerequisites(
        context
    )

    check(
        "Real connectivity context accepted",

        room_ids == set(context["room_ids"]),
    )

    check(
        "Six room identities available",

        len(room_ids) == 6,
    )

    for invalid_context in [None, [], "context", {}]:

        check(
            f"Invalid context rejected: {invalid_context}",

            raises_value_error(

                lambda: (
                    validate_advanced_preparation_prerequisites(
                        invalid_context
                    )
                )
            ),
        )

    for key in [

        "model",

        "room_ids",

        "prepared_inputs",

        "connectivity_model",

        "connectivity_information",
    ]:

        invalid_context = dict(context)

        invalid_context.pop(key)

        check(
            f"Missing prerequisite rejected: {key}",

            raises_value_error(

                lambda: (
                    validate_advanced_preparation_prerequisites(
                        invalid_context
                    )
                )
            ),
        )

    invalid_context = dict(context)

    invalid_context["connectivity_model"] = {

        **context["connectivity_model"],

        "initialized": False,
    }

    check(
        "Uninitialized connectivity model rejected",

        raises_value_error(

            lambda: prepare_advanced_relationships(
                invalid_context
            )
        ),
    )

    # ========================================================
    # 3. PREPARATION WITHOUT CONTEXT MUTATION
    # ========================================================

    original_relationships = deepcopy(

        context["prepared_inputs"]["relationships"]
    )

    original_variables = len(
        context["model"].proto.variables
    )

    original_constraints = len(
        context["model"].proto.constraints
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    information = prepare_advanced_relationships(
        context
    )

    check(
        "Preparation version correct",

        information["version"] == "1.0",
    )

    check(
        "Preparation does not initialize context",

        "advanced_relationship_information"
        not in context,
    )

    check(
        "Original prepared relationships unchanged",

        context["prepared_inputs"]["relationships"]
        == original_relationships,
    )

    check(
        "No CP-SAT variables added",

        len(context["model"].proto.variables)
        == original_variables,
    )

    check(
        "No mathematical constraints added",

        len(context["model"].proto.constraints)
        == original_constraints,
    )

    check(
        "Constraint registry unchanged",

        context["constraint_registry"]
        == original_registry,
    )

    # ========================================================
    # 4. HARD RELATIONSHIP GROUPING
    # ========================================================

    hard = information["hard"]

    check(
        "One hard proximity relationship",

        len(hard["proximity"]) == 1,
    )

    check(
        "One hard intermediate relationship",

        len(hard["intermediate_placement"]) == 1,
    )

    check(
        "One hard ordered relationship",

        len(hard["ordered_placement"]) == 1,
    )

    hard_near = hard["proximity"][0]

    check(
        "Hard near type preserved",

        hard_near["type"] == "near",
    )

    check(
        "Hard near distance is 48 inches",

        hard_near["distance"] == 48,
    )

    check(
        "Hard near explicit distance preserved",

        hard_near["distance_source"] == "explicit",
    )

    hard_between = hard["intermediate_placement"][0]

    check(
        "Between source preserved",

        hard_between["source"] == "pooja_1",
    )

    check(
        "Between targets preserved",

        hard_between["targets"]
        == ["living_1", "dining_1"],
    )

    check(
        "Between horizontal axis preserved",

        hard_between["axis"] == "horizontal",
    )

    hard_sequence = hard["ordered_placement"][0]

    check(
        "Four sequence rooms preserved",

        hard_sequence["room_count"] == 4,
    )

    check(
        "Three ordered pairs generated",

        hard_sequence["pair_count"] == 3,
    )

    check(
        "Rear sequence location preserved",

        hard_sequence["location"] == "rear",
    )

    check(
        "Regional sequence recognized",

        hard_sequence["requires_regional_placement"],
    )

    # ========================================================
    # 5. SOFT RELATIONSHIP GROUPING
    # ========================================================

    soft = information["soft"]

    check(
        "Two soft proximity relationships",

        len(soft["proximity"]) == 2,
    )

    check(
        "No soft intermediate relationships",

        soft["intermediate_placement"] == [],
    )

    check(
        "No soft ordered relationships",

        soft["ordered_placement"] == [],
    )

    soft_far = next(

        record for record in soft["proximity"]

        if record["type"] == "far_from"
    )

    soft_near = next(

        record for record in soft["proximity"]

        if record["type"] == "near"
    )

    check(
        "Soft far distance is 96 inches",

        soft_far["distance"] == 96,
    )

    check(
        "Soft far weight preserved",

        soft_far["weight"] == 8,
    )

    check(
        "Soft near default distance is 60 inches",

        soft_near["distance"] == 60,
    )

    check(
        "Soft near default distance recognized",

        soft_near["distance_source"] == "default",
    )

    check(
        "Soft near weight preserved",

        soft_near["weight"] == 5,
    )

    # ========================================================
    # 6. NON-ADVANCED RELATIONSHIPS
    # ========================================================

    non_advanced = information["non_advanced"]

    check(
        "Two non-advanced hard relationships preserved",

        len(non_advanced["hard"]) == 2,
    )

    check(
        "One non-advanced soft relationship preserved",

        len(non_advanced["soft"]) == 1,
    )

    check(
        "Directional and connectivity types preserved",

        {

            record["type"]

            for record in non_advanced["hard"]

        } == {"left_of", "connected"},
    )

    check(
        "Soft adjacency preserved",

        non_advanced["soft"][0]["type"]
        == "adjacent_to",
    )

    check(
        "Soft adjacency weight preserved",

        non_advanced["soft"][0]["weight"] == 6,
    )

    # ========================================================
    # 7. FLAT RELATIONSHIP COLLECTION
    # ========================================================

    hard_records = collect_advanced_relationship_records(

        information,

        priority="hard",
    )

    soft_records = collect_advanced_relationship_records(

        information,

        priority="soft",
    )

    all_records = collect_advanced_relationship_records(
        information
    )

    check(
        "Three hard advanced records collected",

        len(hard_records) == 3,
    )

    check(
        "Two soft advanced records collected",

        len(soft_records) == 2,
    )

    check(
        "Five total advanced records collected",

        len(all_records) == 5,
    )

    check(
        "All hard records have hard priority",

        all(

            record["priority"] == "hard"

            for record in hard_records
        ),
    )

    check(
        "All hard weight placeholders removed",

        all(

            "weight" not in record

            for record in hard_records
        ),
    )

    check(
        "All soft records have soft priority",

        all(

            record["priority"] == "soft"

            for record in soft_records
        ),
    )

    for priority in ["medium", "", 5, []]:

        check(
            f"Invalid collection priority rejected: {priority}",

            raises_value_error(

                lambda: collect_advanced_relationship_records(

                    information,

                    priority=priority,
                )
            ),
        )

    # ========================================================
    # 8. SUMMARY STATISTICS
    # ========================================================

    summary = summarize_advanced_relationship_information(
        information
    )

    expected_values = {

        "total_hard_advanced": 3,

        "total_soft_advanced": 2,

        "total_advanced_relationships": 5,

        "total_non_advanced_hard": 2,

        "total_non_advanced_soft": 1,

        "total_soft_weight": 13,

        "explicit_proximity_distances": 2,

        "default_proximity_distances": 1,

        "hard_ordered_pairs": 3,

        "soft_ordered_pairs": 0,

        "hard_regional_sequences": 1,

        "soft_regional_sequences": 0,

        "distance_metric": "manhattan_boundary",

        "unit": "inch",

        "mathematical_constraints_implemented": False,

        "soft_optimization_implemented": False,
    }

    for key, expected in expected_values.items():

        check(
            f"Summary {key}: {expected}",

            summary[key] == expected,
        )

    check(
        "Relationship type counts correct",

        summary["relationship_type_counts"] == {

            "between": 1,

            "far_from": 1,

            "near": 2,

            "ordered_sequence": 1,
        },
    )

    check(
        "All original relationships accounted for",

        summary["total_advanced_relationships"]

        + summary["total_non_advanced_hard"]

        + summary["total_non_advanced_soft"]

        == 8,
    )

    # ========================================================
    # 9. CONTEXT INITIALIZATION
    # ========================================================

    check(
        "Summary unavailable before initialization",

        raises_value_error(

            lambda: get_advanced_relationship_summary(
                context
            )
        ),
    )

    initialized = (
        initialize_advanced_relationship_information(
            context
        )
    )

    check(
        "Advanced information stored in context",

        "advanced_relationship_information" in context,
    )

    check(
        "Initialized information matches preparation",

        initialized == information,
    )

    check(
        "Context summary marked initialized",

        get_advanced_relationship_summary(
            context
        )["initialized"] is True,
    )

    check(
        "Repeated initialization rejected",

        raises_value_error(

            lambda: (
                initialize_advanced_relationship_information(
                    context
                )
            )
        ),
    )

    check(
        "Repeated initialization preserves information",

        context["advanced_relationship_information"]
        == initialized,
    )

    check(
        "Initialization adds no variables",

        len(context["model"].proto.variables)
        == original_variables,
    )

    check(
        "Initialization adds no constraints",

        len(context["model"].proto.constraints)
        == original_constraints,
    )

    check(
        "Initialization preserves constraint registry",

        context["constraint_registry"]
        == original_registry,
    )

    # ========================================================
    # 10. MUTATION PROTECTION
    # ========================================================

    independent_records = (
        collect_advanced_relationship_records(
            initialized
        )
    )

    independent_records[0]["source"] = "modified"

    check(
        "Collected records are independent copies",

        initialized["hard"]["proximity"][0]["source"]
        == "kitchen_1",
    )

    independent_information = (
        prepare_advanced_relationships(context)
    )

    independent_information["hard"][
        "ordered_placement"
    ][0]["rooms"].append("modified")

    check(
        "Independent preparation protects stored context",

        "modified" not in initialized["hard"][
            "ordered_placement"
        ][0]["rooms"],
    )

    check(
        "Original prepared relationships still unchanged",

        context["prepared_inputs"]["relationships"]
        == original_relationships,
    )

    # ========================================================
    # 11. EMPTY RELATIONSHIP CONFIGURATION
    # ========================================================

    empty_context = create_context(
        include_relationships=False
    )

    initialize_advanced_relationship_information(
        empty_context
    )

    empty_summary = get_advanced_relationship_summary(
        empty_context
    )

    for key in [

        "total_hard_advanced",

        "total_soft_advanced",

        "total_advanced_relationships",

        "total_non_advanced_hard",

        "total_non_advanced_soft",

        "total_soft_weight",

        "hard_ordered_pairs",

        "soft_ordered_pairs",

        "hard_regional_sequences",

        "soft_regional_sequences",
    ]:

        check(
            f"Empty configuration: {key} is zero",

            empty_summary[key] == 0,
        )

    check(
        "Empty configuration initialized successfully",

        empty_summary["initialized"] is True,
    )

    # ========================================================
    # 12. SERIALIZATION AND MODEL VALIDITY
    # ========================================================

    check(
        "Advanced information JSON serializable",

        isinstance(

            json.dumps(initialized, allow_nan=False),

            str,
        ),
    )

    check(
        "Advanced summary JSON serializable",

        isinstance(

            json.dumps(

                get_advanced_relationship_summary(context),

                allow_nan=False,
            ),

            str,
        ),
    )

    check(
        "Existing CP-SAT model remains valid",

        context["model"].validate() == "",
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== ADVANCED RELATIONSHIP PREPARATION SUMMARY ====="
    )

    print(

        json.dumps(

            get_advanced_relationship_summary(context),

            indent=4,

            allow_nan=False,
        )
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll advanced relationship preparation tests passed!"
    )


if __name__ == "__main__":

    main()

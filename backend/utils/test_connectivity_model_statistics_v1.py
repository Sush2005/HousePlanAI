
"""
Connectivity Model Validation and Statistics Tests
==================================================

Stage 4 - Milestone 6 - Step 6.9.2
"""

import json

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_directional_geometry_model,
    build_connectivity_geometry_model,
    validate_connectivity_solver_readiness,
    get_connectivity_model_statistics,
    get_connectivity_constraint_registry_statistics,
    compare_directional_and_connectivity_models,
    CONNECTIVITY_REGISTRY_CATEGORIES,
)

from utils.test_connectivity_model_builder_v1 import (
    create_raw_spec,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def main():

    print(
        "\n===== CONNECTIVITY MODEL STATISTICS TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. MODEL PREPARATION
    # ========================================================

    print("\n--- Model preparation ---")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    context = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    original_inputs = deepcopy(
        context["prepared_inputs"]
    )

    original_registry = deepcopy(
        context["constraint_registry"]
    )

    original_metadata = deepcopy(
        context["connectivity_model"]
    )

    original_variables = len(
        context["model"].proto.variables
    )

    original_constraints = len(
        context["model"].proto.constraints
    )

    check(
        "Connectivity model initialized",
        context["connectivity_model"]["initialized"],
    )

    check(
        "Six rooms available",
        len(context["room_ids"]) == 6,
    )

    # ========================================================
    # 2. SOLVER READINESS
    # ========================================================

    print("\n--- Solver execution readiness ---")

    readiness = validate_connectivity_solver_readiness(
        context
    )

    check(
        "Readiness validation successful",
        readiness["success"],
    )

    check(
        "Model ready for execution",
        readiness["ready_for_execution"],
    )

    check(
        "Mathematical model valid",
        readiness["model_valid"],
    )

    check(
        "Constraint coverage verified",
        readiness["constraint_coverage_verified"],
    )

    check(
        "Solver configuration valid",
        readiness["solver_config_valid"],
    )

    check(
        "Solver not executed",
        not readiness["solver_executed"],
    )

    check(
        "Feasibility not falsely proven",
        not readiness["feasibility_proven"],
    )

    check(
        "Geometry not falsely verified",
        not readiness["geometry_verified"],
    )

    # ========================================================
    # 3. VARIABLE STATISTICS
    # ========================================================

    print("\n--- Variable statistics ---")

    statistics = get_connectivity_model_statistics(
        context
    )

    variables = statistics["variables"]

    check(
        "Six rooms reported",
        statistics["total_rooms"] == 6,
    )

    check(
        "Fifty-four room geometry variables",
        variables["room_geometry_variables"] == 54,
    )

    check(
        "Nine building geometry variables",
        variables["building_geometry_variables"] == 9,
    )

    check(
        "Twenty contact side Boolean variables",
        variables["contact_side_boolean_variables"] == 20,
    )

    check(
        "Five activation Boolean variables",
        variables[
            "contact_activation_boolean_variables"
        ] == 5,
    )

    check(
        "Twenty-five contact Boolean variables",
        variables["total_contact_boolean_variables"] == 25,
    )

    check(
        "Eighty-eight explicit scalar variables",
        variables["explicit_scalar_variables"] == 88,
    )

    check(
        "Actual variable count matches CP-SAT model",
        variables["actual_cp_sat_variables"]
        == original_variables,
    )

    # ========================================================
    # 4. INTERVAL STATISTICS
    # ========================================================

    print("\n--- Interval statistics ---")

    intervals = statistics["intervals"]

    check(
        "Twelve room intervals",
        intervals["room_intervals"] == 12,
    )

    check(
        "Two building intervals",
        intervals["building_intervals"] == 2,
    )

    check(
        "Fourteen total intervals",
        intervals["total_intervals"] == 14,
    )

    # ========================================================
    # 5. MATHEMATICAL CONSTRAINT STATISTICS
    # ========================================================

    print("\n--- Mathematical constraint statistics ---")

    constraints = statistics["constraints"]

    check(
        "Actual constraint count matches CP-SAT model",
        constraints["actual_cp_sat_constraints"]
        == original_constraints,
    )

    check(
        "One hundred conditional contact constraints",
        constraints["contact_conditional_constraints"]
        == 100,
    )

    check(
        "Five contact selection constraints",
        constraints["contact_selection_constraints"] == 5,
    )

    check(
        "Five contact activation constraints",
        constraints["contact_activation_constraints"] == 5,
    )

    check(
        "One hundred and ten contact constraints",
        constraints["total_contact_constraints"] == 110,
    )

    # ========================================================
    # 6. REGISTRY STATISTICS
    # ========================================================

    print("\n--- Registry statistics ---")

    registry = (
        get_connectivity_constraint_registry_statistics(
            context
        )
    )

    check(
        "Registry count correct",
        registry["total_registered_constraints"]
        == len(context["constraint_registry"]),
    )

    check(
        "Category counts sum to registry count",
        sum(registry["category_counts"].values())
        == registry["total_registered_constraints"],
    )

    check(
        "Six semantic connectivity records",
        registry["semantic_connectivity_records"] == 6,
    )

    check(
        "Reified contact records available",
        registry["reified_contact_records"] > 0,
    )

    check(
        "Registry and mathematical counts distinguished",
        not registry[
            "registry_is_mathematical_constraint_count"
        ],
    )

    # ========================================================
    # 7. CONNECTIVITY STATISTICS
    # ========================================================

    print("\n--- Connectivity statistics ---")

    connectivity = statistics["connectivity"]

    check(
        "Six mandatory requirements",
        connectivity["mandatory_requirements"] == 6,
    )

    check(
        "Six applied requirements",
        connectivity["applied_mandatory_requirements"] == 6,
    )

    check(
        "Five unique geometric contacts",
        connectivity["unique_geometric_contacts"] == 5,
    )

    check(
        "Five mandatory contacts",
        connectivity["mandatory_contacts"] == 5,
    )

    check(
        "Zero optional contacts",
        connectivity["optional_contacts"] == 0,
    )

    check(
        "One reused contact requirement",
        connectivity["reused_contact_requirements"] == 1,
    )

    check(
        "One soft preference",
        connectivity["soft_preferences"] == 1,
    )

    check(
        "Three perimeter requirements",
        connectivity["perimeter_requirements"] == 3,
    )

    check(
        "Four direct access requirements",
        connectivity["direct_access_requirements"] == 4,
    )

    # ========================================================
    # 8. PENDING REQUIREMENTS
    # ========================================================

    print("\n--- Pending requirements ---")

    pending = statistics["pending"]

    check(
        "No deferred hard advanced relationships",
        pending["deferred_hard_advanced_relationships"] == 0,
    )

    check(
        "No deferred soft advanced relationships",
        pending["deferred_soft_advanced_relationships"] == 0,
    )

    check(
        "Soft optimization remains pending",
        pending["soft_optimization_pending"],
    )

    check(
        "Door planning remains pending",
        pending["door_planning_pending"],
    )

    check(
        "Circulation verification remains pending",
        pending["circulation_verification_pending"],
    )

    # ========================================================
    # 9. MODEL COMPLEXITY COMPARISON
    # ========================================================

    print("\n--- Model complexity comparison ---")

    directional = build_directional_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    comparison = (
        compare_directional_and_connectivity_models(
            directional,
            context,
        )
    )

    check(
        "Comparison successful",
        comparison["success"],
    )

    check(
        "Identical prepared inputs",
        comparison["identical_prepared_inputs"],
    )

    check(
        "Connectivity adds twenty-five variables",
        comparison["additional_variables"] == 25,
    )

    check(
        "Connectivity adds one hundred and ten constraints",
        comparison["additional_constraints"] == 110,
    )

    check(
        "Variable complexity increases",
        comparison["variable_growth_percentage"] > 0,
    )

    check(
        "Constraint complexity increases",
        comparison["constraint_growth_percentage"] > 0,
    )

    check(
        "Comparison does not execute solver",
        not comparison["solver_executed"],
    )

    # ========================================================
    # 10. EMPTY CONNECTIVITY MODEL
    # ========================================================

    print("\n--- Empty connectivity model ---")

    empty_spec = create_raw_spec(
        include_requirements=False
    )

    empty_context = build_connectivity_geometry_model(
        empty_spec,
        config=TEST_CONFIG,
    )

    empty_statistics = get_connectivity_model_statistics(
        empty_context
    )

    check(
        "Empty connectivity model ready",
        empty_statistics["ready_for_execution"],
    )

    check(
        "Zero mandatory requirements",
        empty_statistics["connectivity"][
            "mandatory_requirements"
        ] == 0,
    )

    check(
        "Zero contact Boolean variables",
        empty_statistics["variables"][
            "total_contact_boolean_variables"
        ] == 0,
    )

    check(
        "Zero contact constraints",
        empty_statistics["constraints"][
            "total_contact_constraints"
        ] == 0,
    )

    check(
        "Sixty-three explicit geometry variables",
        empty_statistics["variables"][
            "explicit_scalar_variables"
        ] == 63,
    )

    empty_directional = build_directional_geometry_model(
        empty_spec,
        config=TEST_CONFIG,
    )

    empty_comparison = (
        compare_directional_and_connectivity_models(
            empty_directional,
            empty_context,
        )
    )

    check(
        "Empty connectivity adds no variables",
        empty_comparison["additional_variables"] == 0,
    )

    check(
        "Empty connectivity adds no constraints",
        empty_comparison["additional_constraints"] == 0,
    )

    # ========================================================
    # 11. INVALID MODEL READINESS
    # ========================================================

    print("\n--- Invalid model readiness ---")

    check(
        "Directional-only model rejected",
        raises_value_error(
            lambda:
                validate_connectivity_solver_readiness(
                    directional
                )
        ),
    )

    damaged = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    damaged["connectivity_model"][
        "build_completed"
    ] = False

    check(
        "Incomplete model rejected",
        raises_value_error(
            lambda:
                validate_connectivity_solver_readiness(
                    damaged
                )
        ),
    )

    damaged = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    record = next(
        item
        for item in damaged["constraint_registry"]
        if item.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    )

    damaged["constraint_registry"].remove(record)

    check(
        "Fresh validation detects missing constraint",
        raises_value_error(
            lambda:
                validate_connectivity_solver_readiness(
                    damaged
                )
        ),
    )

    check(
        "Statistics reject damaged model",
        raises_value_error(
            lambda:
                get_connectivity_model_statistics(
                    damaged
                )
        ),
    )

    damaged = build_connectivity_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    damaged["config"]["timeout_seconds"] = -1

    check(
        "Invalid solver configuration rejected",
        raises_value_error(
            lambda:
                validate_connectivity_solver_readiness(
                    damaged
                )
        ),
    )

    check(
        "Different architectural inputs rejected",
        raises_value_error(
            lambda:
                compare_directional_and_connectivity_models(
                    directional,
                    empty_context,
                )
        ),
    )

    check(
        "Connectivity model rejected as baseline",
        raises_value_error(
            lambda:
                compare_directional_and_connectivity_models(
                    context,
                    context,
                )
        ),
    )

    # ========================================================
    # 12. INPUT AND MODEL PRESERVATION
    # ========================================================

    print("\n--- Input and model preservation ---")

    check(
        "Original raw specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original prepared inputs unchanged",
        context["prepared_inputs"] == original_inputs,
    )

    check(
        "Original constraint registry unchanged",
        context["constraint_registry"] == original_registry,
    )

    check(
        "Original model metadata unchanged",
        context["connectivity_model"] == original_metadata,
    )

    check(
        "No additional variables created",
        len(context["model"].proto.variables)
        == original_variables,
    )

    check(
        "No additional constraints created",
        len(context["model"].proto.constraints)
        == original_constraints,
    )

    check(
        "Statistics JSON serializable",
        json.loads(json.dumps(statistics)) == statistics,
    )

    check(
        "Comparison JSON serializable",
        json.loads(json.dumps(comparison)) == comparison,
    )

    check(
        "Readiness report JSON serializable",
        json.loads(json.dumps(readiness)) == readiness,
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print(
        "\n===== CONNECTIVITY MODEL STATISTICS ====="
    )

    print(json.dumps(statistics, indent=4))

    print(
        "\n===== MODEL COMPLEXITY COMPARISON ====="
    )

    print(json.dumps(comparison, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity model statistics tests passed!"
    )


if __name__ == "__main__":

    main()

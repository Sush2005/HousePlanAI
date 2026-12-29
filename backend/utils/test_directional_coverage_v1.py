"""
Directional Constraint Coverage Tests
=====================================

Validates complete, missing, duplicate,
unexpected and deferred registrations.
"""

from copy import deepcopy
import json

from utils.spatial_constraint_solver_v1 import (
    add_all_horizontal_relationship_constraints,
    add_all_vertical_relationship_constraints,
    add_all_regional_relationship_constraints,
    add_all_central_relationship_constraints,

    validate_directional_category_coverage,
    validate_directional_constraint_coverage,
)

from utils.test_horizontal_constraints_v1 import (
    make_context,
)


# ============================================================
# 1. TEST HELPERS
# ============================================================

def get_relationships():

    return [
        {
            "type": "left_of",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "hard",
        },

        {
            "type": "behind",
            "source": "kitchen_1",
            "target": "living_1",
            "priority": "hard",
        },

        {
            "type": "located_in",
            "source": "master_1",
            "location": "rear_right",
            "priority": "hard",
        },

        {
            "type": "central",
            "source": "living_1",
            "priority": "hard",
        },
    ]


def build_context(relationships=None):

    if relationships is None:

        relationships = get_relationships()

    context = make_context(
        relationships=relationships
    )

    add_all_horizontal_relationship_constraints(
        context
    )

    add_all_vertical_relationship_constraints(
        context
    )

    add_all_regional_relationship_constraints(
        context
    )

    add_all_central_relationship_constraints(
        context
    )

    return context


def get_registry_entry(context, category):

    return next(
        entry
        for entry in context["constraint_registry"]
        if entry["category"] == category
    )


def get_report(context):

    return validate_directional_constraint_coverage(
        context
    )


def passed(number, name):

    print(f"Test {number}: {name} - PASS")


# ============================================================
# 2. TEST EXECUTION
# ============================================================

def main():

    print(
        "\n===== DIRECTIONAL COVERAGE TESTS ====="
    )

    # Test 1: Complete coverage

    context = build_context()

    report = get_report(context)

    assert report["success"]
    assert report["coverage_percentage"] == 100.0

    passed(1, "Complete directional coverage")

    # Test 2: All four categories

    assert report["passed_categories"] == 4
    assert report["failed_categories"] == 0

    passed(2, "All four categories covered")

    # Test 3: Exact relationship accounting

    assert report["total_hard_directional"] == 4
    assert report["total_registered"] == 4
    assert report["total_covered"] == 4

    passed(3, "Exact relationship accounting")

    # Test 4: No missing relationships

    assert report["missing_count"] == 0

    passed(4, "Zero missing relationships")

    # Test 5: No unexpected relationships

    assert report["unexpected_count"] == 0

    passed(5, "Zero unexpected relationships")

    # Test 6: No duplicate relationships

    assert report["duplicate_count"] == 0

    passed(6, "Zero duplicate relationships")

    # Test 7: Empty requirements

    empty = get_report(build_context([]))

    assert empty["success"]
    assert empty["total_hard_directional"] == 0
    assert empty["coverage_percentage"] == 100.0

    passed(7, "Empty directional requirements")

    # Test 8: Missing horizontal registration

    context = build_context()

    entry = get_registry_entry(
        context,
        "horizontal_relationship",
    )

    context["constraint_registry"].remove(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["missing_count"] == 1
    assert report["coverage_percentage"] == 75.0

    passed(8, "Missing horizontal registration")

    # Test 9: Missing vertical registration

    context = build_context()

    entry = get_registry_entry(
        context,
        "vertical_relationship",
    )

    context["constraint_registry"].remove(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["missing_count"] == 1
    assert "vertical" in report[
        "failed_category_names"
    ]

    passed(9, "Missing vertical registration")

    # Test 10: Missing regional registration

    context = build_context()

    entry = get_registry_entry(
        context,
        "regional_relationship",
    )

    context["constraint_registry"].remove(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["missing_count"] == 1
    assert "regional" in report[
        "failed_category_names"
    ]

    passed(10, "Missing regional registration")

    # Test 11: Missing central registration

    context = build_context()

    entry = get_registry_entry(
        context,
        "central_relationship",
    )

    context["constraint_registry"].remove(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["missing_count"] == 1
    assert "central" in report[
        "failed_category_names"
    ]

    passed(11, "Missing central registration")

    # Test 12: Duplicate registration

    context = build_context()

    entry = deepcopy(
        get_registry_entry(
            context,
            "horizontal_relationship",
        )
    )

    context["constraint_registry"].append(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["duplicate_count"] == 1

    passed(12, "Duplicate registration detected")

    # Test 13: Unexpected registration

    context = build_context()

    entry = deepcopy(
        get_registry_entry(
            context,
            "horizontal_relationship",
        )
    )

    entry["target"] = "master_1"

    context["constraint_registry"].append(entry)

    report = get_report(context)

    assert not report["success"]
    assert report["unexpected_count"] == 1

    passed(13, "Unexpected registration detected")

    # Test 14: Wrong identity with correct count

    context = build_context()

    entry = get_registry_entry(
        context,
        "horizontal_relationship",
    )

    entry["target"] = "master_1"

    report = get_report(context)

    assert not report["success"]
    assert report["total_registered"] == 4
    assert report["missing_count"] == 1
    assert report["unexpected_count"] == 1

    passed(14, "Incorrect relationship identity")

    # Test 15: Invalid registration priority

    context = build_context()

    entry = get_registry_entry(
        context,
        "horizontal_relationship",
    )

    entry["priority"] = "soft"

    report = get_report(context)

    assert not report["success"]
    assert report["invalid_count"] == 1

    passed(15, "Invalid registration priority")

    # Test 16: Malformed registration

    context = build_context()

    entry = get_registry_entry(
        context,
        "horizontal_relationship",
    )

    del entry["target"]

    report = get_report(context)

    assert not report["success"]
    assert report["invalid_count"] == 1

    passed(16, "Malformed registration")

    # Test 17: Missing initialization

    context = build_context()

    context[
        "horizontal_constraints_initialized"
    ] = False

    report = get_report(context)

    assert not report["success"]
    assert "horizontal" in report[
        "failed_category_names"
    ]

    passed(17, "Missing initialization detected")

    # Test 18: Soft relationship preservation

    relationships = get_relationships()

    relationships.append({
        "type": "right_of",
        "source": "kitchen_1",
        "target": "living_1",
        "priority": "soft",
        "weight": 5,
    })

    report = get_report(
        build_context(relationships)
    )

    assert report["success"]
    assert report["soft_directional_deferred"] == 1
    assert report["total_registered"] == 4

    passed(18, "Soft directional deferral")

    # Test 19: Deferred hard relationship

    relationships = get_relationships()

    relationships.append({
        "type": "adjacent_to",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "hard",
    })

    report = get_report(
        build_context(relationships)
    )

    assert report["success"]
    assert report[
        "non_directional_hard_deferred"
    ] == 1

    assert not report[
        "all_hard_relationships_covered"
    ]

    passed(19, "Deferred hard requirement preserved")

    # Test 20: Deferred soft relationship

    relationships = get_relationships()

    relationships.append({
        "type": "near",
        "source": "kitchen_1",
        "target": "dining_1",
        "priority": "soft",
        "weight": 8,
    })

    report = get_report(
        build_context(relationships)
    )

    assert report["success"]
    assert report[
        "non_directional_soft_deferred"
    ] == 1

    passed(20, "Deferred soft requirement preserved")

    # Test 21: Stale directional information

    context = build_context()

    context["directional_information"][
        "hard"
    ]["horizontal"].clear()

    report = get_report(context)

    assert not report["success"]
    assert not report[
        "directional_information_consistent"
    ]

    assert report["total_hard_directional"] == 4

    passed(21, "Stale directional information")

    # Test 22: Missing directional information

    context = build_context()

    del context["directional_information"]

    report = get_report(context)

    assert not report["success"]

    passed(22, "Missing directional information")

    # Test 23: Individual category validation

    context = build_context()

    report = (
        validate_directional_category_coverage(
            context,
            "horizontal",
        )
    )

    assert report["success"]
    assert report["total_expected"] == 1
    assert report["total_registered"] == 1

    passed(23, "Individual category coverage")

    # Test 24: Unsupported category rejection

    try:

        validate_directional_category_coverage(
            context,
            "unknown",
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Unsupported category was accepted."
        )

    passed(24, "Unsupported category rejection")

    # Test 25: Prepared input preservation

    context = build_context()

    original = deepcopy(
        context["prepared_inputs"]
    )

    get_report(context)

    assert context["prepared_inputs"] == original

    passed(25, "Prepared input preservation")

    # Test 26: Registry preservation

    original = deepcopy(
        context["constraint_registry"]
    )

    get_report(context)

    assert context["constraint_registry"] == original

    passed(26, "Constraint registry preservation")

    # Test 27: Mathematical model preservation

    original = str(context["model"].proto)

    get_report(context)

    assert str(context["model"].proto) == original

    passed(27, "Mathematical model preservation")

    # Test 28: Repeated verification

    assert get_report(context) == get_report(context)

    passed(28, "Repeated coverage consistency")

    # Test 29: JSON serialization

    final_report = get_report(context)

    json.dumps(final_report)

    passed(29, "JSON serialization")

    # Test 30: Complete hard relationship coverage

    assert final_report[
        "all_hard_relationships_covered"
    ]

    passed(30, "Complete hard relationship coverage")

    print(
        "\n===== DIRECTIONAL COVERAGE SUMMARY ====="
    )

    summary_keys = [
        "success",
        "total_categories",
        "passed_categories",
        "failed_categories",
        "total_hard_directional",
        "total_registered",
        "total_covered",
        "coverage_percentage",
        "missing_count",
        "unexpected_count",
        "duplicate_count",
        "invalid_count",
        "all_hard_relationships_covered",
    ]

    print(json.dumps({
        key: final_report[key]
        for key in summary_keys
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed: 30")
    print("Directional categories: 4")
    print("CP-SAT executions: 0")

    print(
        "\nAll directional coverage tests passed!"
    )


if __name__ == "__main__":

    main()
    
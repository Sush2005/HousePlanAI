
import json

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
    validate_complete_geometry_model,
    get_geometry_model_statistics,
    create_cp_sat_solver,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
    INVALID_CASES,
)


# ==========================================
# 1. Verify solved mathematical geometry
# ==========================================

def verify_solved_geometry(context, solver):

    for room_id, room in context[
        "room_variables"
    ].items():

        x = solver.value(room["x"])

        y = solver.value(room["y"])

        width = solver.value(room["width"])

        length = solver.value(room["length"])

        # Verify basic variable domains.

        for name, value in (
            ("x", x),
            ("y", y),
            ("width", width),
            ("length", length),
        ):

            minimum, maximum = room[
                "domains"
            ][name]

            assert minimum <= value <= maximum

        # Verify derived geometry.

        assert solver.value(
            room["x_end"]
        ) == x + width

        assert solver.value(
            room["y_end"]
        ) == y + length

        assert solver.value(
            room["center_x2"]
        ) == 2 * x + width

        assert solver.value(
            room["center_y2"]
        ) == 2 * y + length

        assert solver.value(
            room["area"]
        ) == width * length

        # Verify horizontal interval.

        x_interval = room["x_interval"]

        assert solver.value(
            x_interval.start_expr()
        ) == x

        assert solver.value(
            x_interval.size_expr()
        ) == width

        assert solver.value(
            x_interval.end_expr()
        ) == x + width

        # Verify vertical interval.

        y_interval = room["y_interval"]

        assert solver.value(
            y_interval.start_expr()
        ) == y

        assert solver.value(
            y_interval.size_expr()
        ) == length

        assert solver.value(
            y_interval.end_expr()
        ) == y + length

    return True


# ==========================================
# 2. Validate accepted specifications
# ==========================================

def test_valid_specification(
    raw_spec,
    specification_validator,
):

    original = deepcopy(raw_spec)

    context = build_geometry_model(
        raw_spec,
        config={
            "timeout_seconds": 10,
            "num_search_workers": 1,
        },
    )

    assert validate_complete_geometry_model(
        context
    )

    # Reuse previous scenario-specific tests.

    specification_validator(
        context["prepared_inputs"]
    )

    stats = get_geometry_model_statistics(
        context
    )

    room_count = len(raw_spec["rooms"])

    # Validate dynamic model size.

    assert stats["total_rooms"] == room_count

    assert stats["basic_variables"] == (
        4 * room_count
    )

    assert stats["derived_variables"] == (
        5 * room_count
    )

    assert stats["total_geometry_variables"] == (
        9 * room_count
    )

    assert stats["total_intervals"] == (
        2 * room_count
    )

    assert stats[
        "geometry_definition_constraints"
    ] == 5 * room_count

    assert stats[
        "interval_definition_constraints"
    ] == 2 * room_count

    assert stats[
        "total_registered_constraints"
    ] == 7 * room_count

    assert stats["model_variable_count"] == (
        9 * room_count
    )

    assert stats["model_constraint_count"] == (
        7 * room_count
    )

    assert stats["model_valid"]

    # Ensure statistics are JSON serializable.

    assert json.loads(
        json.dumps(stats)
    ) == stats

    # Solve mathematical geometry.

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(
        context["model"]
    )

    assert status in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ), solver.status_name(status)

    # Independently verify solved values.

    assert verify_solved_geometry(
        context,
        solver,
    )

    # Original user requirements must not change.

    assert raw_spec == original

    return {
        "rooms": room_count,
        "variables": stats[
            "total_geometry_variables"
        ],
        "intervals": stats[
            "total_intervals"
        ],
        "constraints": stats[
            "total_registered_constraints"
        ],
        "status": solver.status_name(status),
        "solve_time": solver.wall_time,
    }


# ==========================================
# 3. Validate rejected specifications
# ==========================================

def test_invalid_specification(raw_spec):

    try:

        build_geometry_model(raw_spec)

    except ValueError as error:

        return str(error)

    raise AssertionError(
        "Invalid specification was accepted."
    )


# ==========================================
# 4. Additional integration tests
# ==========================================

def test_independent_models():

    raw_spec = VALID_CASES[0][1]

    first = build_geometry_model(raw_spec)

    second = build_geometry_model(raw_spec)

    assert first["model"] is not second["model"]

    assert (
        first["room_variables"]
        is not second["room_variables"]
    )

    original_count = len(
        second["constraint_registry"]
    )

    first["constraint_registry"].append({
        "type": "test_constraint"
    })

    assert len(
        second["constraint_registry"]
    ) == original_count


def test_incomplete_geometry_rejection():

    context = build_geometry_model(
        VALID_CASES[0][1]
    )

    room_id = context["room_ids"][0]

    del context["room_variables"][
        room_id
    ]["area"]

    try:

        validate_complete_geometry_model(
            context
        )

    except ValueError:

        return

    raise AssertionError(
        "Incomplete geometry was accepted."
    )


def test_incorrect_interval_pairing():

    context = build_geometry_model(
        VALID_CASES[0][1]
    )

    intervals = context["y_intervals"]

    intervals[0], intervals[1] = (
        intervals[1],
        intervals[0],
    )

    try:

        validate_complete_geometry_model(
            context
        )

    except ValueError:

        return

    raise AssertionError(
        "Incorrect interval pairing was accepted."
    )


def test_geometry_only_boundary_behavior():

    # Confirm that full plot containment has
    # NOT been implemented yet.

    context = build_geometry_model(
        VALID_CASES[0][1]
    )

    model = context["model"]

    living = context[
        "room_variables"
    ]["living_1"]

    # The room starts one inch inside the plot
    # but its full width extends outside.

    model.add(living["x"] == 1)

    model.add(
        living["width"]
        == context["plot"]["width"]
    )

    solver = create_cp_sat_solver({
        "timeout_seconds": 5,
        "num_search_workers": 1,
    })

    status = solver.solve(model)

    assert status in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    )

    assert solver.value(
        living["x_end"]
    ) > context["plot"]["width"]


# ==========================================
# 5. Integration test runner
# ==========================================

def run_test_suite():

    passed = 0

    failed = 0

    index = 0

    print(
        "\n===== GEOMETRY MODEL INTEGRATION TESTS ====="
    )

    # Valid architectural specifications.

    for name, raw_spec, validator in VALID_CASES:

        index += 1

        try:

            result = test_valid_specification(
                raw_spec,
                validator,
            )

            passed += 1

            print(f"\nTest {index}: {name} - PASS")

            for key, value in result.items():

                if key == "solve_time":

                    print(
                        f"  {key}: {value:.4f}s"
                    )

                else:

                    print(f"  {key}: {value}")

        except Exception as error:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print(
                "  Error:",
                type(error).__name__,
                str(error),
            )

    # Invalid architectural specifications.

    for name, raw_spec in INVALID_CASES:

        index += 1

        try:

            message = test_invalid_specification(
                raw_spec
            )

            passed += 1

            print(f"\nTest {index}: {name} - PASS")

            print("  Correctly rejected:", message)

        except Exception as error:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print(
                "  Error:",
                type(error).__name__,
                str(error),
            )

    # Additional integration tests.

    additional_tests = [
        (
            "Independent model contexts",
            test_independent_models,
        ),
        (
            "Incomplete geometry rejection",
            test_incomplete_geometry_rejection,
        ),
        (
            "Incorrect interval pairing rejection",
            test_incorrect_interval_pairing,
        ),
        (
            "Geometry-only boundary behavior",
            test_geometry_only_boundary_behavior,
        ),
    ]

    for name, function in additional_tests:

        index += 1

        try:

            function()

            passed += 1

            print(f"\nTest {index}: {name} - PASS")

        except Exception as error:

            failed += 1

            print(f"\nTest {index}: {name} - FAIL")

            print(
                "  Error:",
                type(error).__name__,
                str(error),
            )

    print("\n===== FINAL INTEGRATION SUMMARY =====")

    print("Total tests:", index)

    print("Passed:", passed)

    print("Failed:", failed)

    print(
        f"Success rate: {passed / index * 100:.2f}%"
    )

    if failed:

        raise SystemExit(1)

    print(
        "\nAll geometry model integration tests passed!"
    )


if __name__ == "__main__":

    run_test_suite()

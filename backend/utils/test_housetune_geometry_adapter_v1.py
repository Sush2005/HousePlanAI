import json

from copy import deepcopy
from pathlib import Path

from utils.housetune_geometry_adapter_v1 import (
    prepare_housetune_targets,
    validate_normalized_geometry,
)

from utils.test_advanced_solver_integration_v1 import (
    make_original_houseplan_spec,
)


BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "housetune_predictions_v1.json"
)

OUTPUT_PATH = (
    BACKEND_DIRECTORY
    / "generated"
    / "housetune_targets_v1.json"
)


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    def rejects(function):

        try:

            function()

        except ValueError:

            return True

        return False

    print("\n===== INPUT PREPARATION =====")

    response = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    raw_spec = make_original_houseplan_spec()

    original_response = deepcopy(response)

    original_spec = deepcopy(raw_spec)

    result = prepare_housetune_targets(
        response,
        raw_spec,
    )

    check("Adapter successful", result["success"])

    check(
        "Seven learned room targets",
        result["target_count"] == 7,
    )

    check(
        "Twenty-eight geometry targets",
        result["target_parameter_count"] == 28,
    )

    check(
        "Original predictions unchanged",
        response == original_response,
    )

    check(
        "Original specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Hard constraints unchanged",
        not result["hard_constraints_modified"],
    )

    print("\n===== TARGET VALIDATION =====")

    for room in result["targets"]:

        room_id = room["room_id"]

        targets = room["targets"]

        check(
            f"{room_id}: integer targets",
            all(
                type(value) is int
                for value in targets.values()
            ),
        )

        check(
            f"{room_id}: positive dimensions",
            targets["width"] > 0
            and targets["length"] > 0,
        )

        check(
            f"{room_id}: soft priority",
            room["priority"] == "soft",
        )

        check(
            f"{room_id}: valid center targets",
            0 <= targets["center_x2"] <= 1440
            and 0 <= targets["center_y2"] <= 1680,
        )

        print(room_id, targets)

    check(
        "Architectural-only spaces excluded",
        set(result["excluded_room_ids"]) == {
            "pooja_1",
            "garden_1",
            "parking_1",
        },
    )

    print("\n===== INVALID INPUT TESTS =====")

    check(
        "Negative geometry rejected",
        rejects(
            lambda: validate_normalized_geometry({
                "center_x": -0.2,
                "center_y": 0.5,
                "width": 0.2,
                "length": 0.3,
            })
        ),
    )

    check(
        "Negative weight rejected",
        rejects(
            lambda: prepare_housetune_targets(
                response,
                raw_spec,
                position_weight=-1,
            )
        ),
    )

    duplicate = deepcopy(response)

    duplicate["predictions"].append(
        deepcopy(duplicate["predictions"][0])
    )

    check(
        "Duplicate prediction rejected",
        rejects(
            lambda: prepare_housetune_targets(
                duplicate,
                raw_spec,
            )
        ),
    )

    missing = deepcopy(response)

    missing["predictions"].pop()

    check(
        "Missing prediction rejected",
        rejects(
            lambda: prepare_housetune_targets(
                missing,
                raw_spec,
            )
        ),
    )

    print("\n===== EXPORT =====")

    OUTPUT_PATH.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8",
    )

    check(
        "Target JSON generated",
        OUTPUT_PATH.is_file(),
    )

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll geometry adapter tests passed!")


if __name__ == "__main__":

    main()

import json
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_fundamental_geometry_model,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


DIRECTIONAL_TYPES = {
    "left_of",
    "right_of",
    "behind",
    "in_front_of",
}

LOCATION_TYPES = {
    "located_in",
    "central",
}


def inspect_case(case_name, raw_spec):

    context = build_fundamental_geometry_model(
        deepcopy(raw_spec)
    )

    prepared = context["prepared_inputs"]

    relationships = prepared["relationships"]

    print(f"\n===== {case_name} =====")

    print("\nPlot:")

    print(
        json.dumps(
            context["plot"],
            indent=4,
        )
    )

    print("\nRoom IDs:")

    print(context["room_ids"])

    print("\nRaw relationships:")

    print(
        json.dumps(
            raw_spec.get("relationships", []),
            indent=4,
        )
    )

    print("\nPrepared relationships:")

    print(
        json.dumps(
            relationships,
            indent=4,
        )
    )

    print("\nGeometry variables:")

    room_id = context["room_ids"][0]

    variables = context["room_variables"][room_id]

    print("Sample room:", room_id)

    print("Available keys:", list(variables.keys()))

    print("\nCoordinate domains:")

    for key in (
        "x",
        "y",
        "width",
        "length",
        "x_end",
        "y_end",
        "center_x2",
        "center_y2",
    ):

        print(
            key,
            ":",
            list(variables[key].proto.domain),
        )

    return relationships


def main():

    print(
        "\n===== DIRECTIONAL INPUT INSPECTION ====="
    )

    selected_cases = {
        "Standard 2BHK",
        "Geographic placement",
        "Mixed hard and soft constraints",
        "Ordered sequence",
        "Between relationship",
    }

    inspected = 0

    for name, raw_spec, validator in VALID_CASES:

        if name in selected_cases:

            inspect_case(name, raw_spec)

            inspected += 1

    assert inspected == len(selected_cases)

    print("\n===== INSPECTION SUMMARY =====")

    print("Configurations inspected:", inspected)

    print("Directional types:")

    print(sorted(DIRECTIONAL_TYPES))

    print("Location types:")

    print(sorted(LOCATION_TYPES))

    print(
        "\nDirectional input inspection completed!"
    )


if __name__ == "__main__":

    main()

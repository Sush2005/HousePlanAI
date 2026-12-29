
from pprint import pprint

from utils.spatial_constraint_solver_v1 import (
    build_geometry_model,
)

from utils.test_diverse_solver_inputs_v1 import (
    VALID_CASES,
)


print("\n===== PRACTICAL DIMENSION INSPECTION =====")


selected_cases = {
    "Compact 1BHK",
    "Standard 2BHK",
    "Explicit user override",
    "Multiple gardens",
}


for name, raw_spec, validator in VALID_CASES:

    if name not in selected_cases:
        continue

    context = build_geometry_model(raw_spec)

    print(f"\n===== {name.upper()} =====")

    for room in context["prepared_inputs"]["rooms"]:

        bounds = room["bounds"]

        print(f"\nRoom ID: {room['id']}")

        print(f"Room type: {room['type']}")

        print("\nPhysical guidelines:")

        pprint(bounds.get("physical_guidelines"))

        print("\nPrepared dimension bounds:")

        pprint({
            "min_width": bounds["min_width"],
            "max_width": bounds["max_width"],
            "min_length": bounds["min_length"],
            "max_length": bounds["max_length"],
        })

        print("\nPrepared area bounds:")

        pprint({
            "min_area": bounds["min_area"],
            "max_area": bounds["max_area"],
        })

        print("\nOriginal user requirements:")

        pprint(room["original_requirements"])

        print("\nSoft constraints:")

        pprint(bounds.get("soft_constraints"))

        print("-" * 50)


print("\nPractical dimension inspection completed!")

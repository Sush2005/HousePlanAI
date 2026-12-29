
import json
import time

from pathlib import Path
from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_advanced_geometry_model,
    create_cp_sat_solver,
)


# ============================================================
# CONFIGURATION
# ============================================================

BACKEND = Path(__file__).resolve().parents[1]

TEST_DIRECTORY = (
    BACKEND
    / "generated"
    / "diverse_prompt_tests_v2"
    / "test_20261130_174556_198906"
)

CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


# ============================================================
# LOAD ORIGINAL SPECIFICATION
# ============================================================

def load_spec():

    path = (
        TEST_DIRECTORY
        / "raw_architectural_spec.json"
    )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


# ============================================================
# FEASIBILITY TEST
# ============================================================

def test_feasibility(name, spec):

    print("\n" + "=" * 65)
    print(name)
    print("=" * 65)

    start = time.perf_counter()

    try:

        context = build_advanced_geometry_model(
            deepcopy(spec),
            config=CONFIG,
        )

        solver = create_cp_sat_solver(CONFIG)

        solver.solve(context["model"])

        status = solver.status_name(
            solver.response_proto.status
        )

        elapsed = time.perf_counter() - start

        result = {
            "test": name,
            "status": status,
            "feasible": status in (
                "OPTIMAL",
                "FEASIBLE",
            ),
            "elapsed_seconds": round(elapsed, 3),
            "room_count": len(spec["rooms"]),
            "relationship_count": len(
                spec.get("relationships", [])
            ),
        }

    except Exception as error:

        result = {
            "test": name,
            "status": "ERROR",
            "feasible": False,
            "error": str(error),
        }

    print(json.dumps(result, indent=4))

    return result


# ============================================================
# DIAGNOSTIC SPECIFICATION HELPERS
# ============================================================

def remove_relationships(spec, condition):

    modified = deepcopy(spec)

    modified["relationships"] = [
        relationship
        for relationship in modified["relationships"]
        if not condition(relationship)
    ]

    return modified


def remove_rooms(spec, room_ids):

    modified = deepcopy(spec)

    modified["rooms"] = [
        room
        for room in modified["rooms"]
        if room["id"] not in room_ids
    ]

    modified["relationships"] = [
        relationship
        for relationship in modified["relationships"]
        if relationship.get("source") not in room_ids
        and relationship.get("target") not in room_ids
    ]

    return modified


# ============================================================
# MAIN DIAGNOSTIC TESTS
# ============================================================

def main():

    original = load_spec()

    original_copy = deepcopy(original)

    results = []

    # --------------------------------------------------------
    # TEST 1: ORIGINAL REQUIREMENTS
    # --------------------------------------------------------

    results.append(
        test_feasibility(
            "Test 1 - Original complete specification",
            original,
        )
    )

    # --------------------------------------------------------
    # TEST 2: REMOVE GARDEN LEFT-OF PARKING
    # --------------------------------------------------------

    spec = remove_relationships(
        original,
        lambda r: (
            r["type"] == "left_of"
            and r.get("source") == "garden_1"
            and r.get("target") == "parking_1"
        ),
    )

    results.append(
        test_feasibility(
            "Test 2 - Without garden left-of parking",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 3: REMOVE GARDEN DIRECTION ONLY
    # --------------------------------------------------------

    spec = remove_relationships(
        original,
        lambda r: (
            r["type"] == "located_in"
            and r.get("source") == "garden_1"
        ),
    )

    results.append(
        test_feasibility(
            "Test 3 - Without garden direction",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 4: REMOVE PARKING DIRECTION ONLY
    # --------------------------------------------------------

    spec = remove_relationships(
        original,
        lambda r: (
            r["type"] == "located_in"
            and r.get("source") == "parking_1"
        ),
    )

    results.append(
        test_feasibility(
            "Test 4 - Without parking direction",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 5: REMOVE GARDEN
    # --------------------------------------------------------

    spec = remove_rooms(
        original,
        {"garden_1"},
    )

    results.append(
        test_feasibility(
            "Test 5 - Without garden",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 6: REMOVE PARKING
    # --------------------------------------------------------

    spec = remove_rooms(
        original,
        {"parking_1"},
    )

    results.append(
        test_feasibility(
            "Test 6 - Without parking",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 7: INDOOR ROOMS ONLY
    # --------------------------------------------------------

    spec = remove_rooms(
        original,
        {"garden_1", "parking_1"},
    )

    results.append(
        test_feasibility(
            "Test 7 - Indoor rooms only",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 8: REMOVE ALL SPATIAL RELATIONSHIPS
    # --------------------------------------------------------

    spec = deepcopy(original)

    spec["relationships"] = []

    results.append(
        test_feasibility(
            "Test 8 - Dimensions and attachments only",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 9: REMOVE EXACT DIMENSIONS
    # --------------------------------------------------------

    spec = deepcopy(original)

    for room in spec["rooms"]:

        dimensions = room.get("dimensions")

        if (
            dimensions
            and dimensions.get("mode") == "exact"
        ):

            room.pop("dimensions")

    results.append(
        test_feasibility(
            "Test 9 - Flexible room dimensions",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 10: REMOVE ATTACHED BATHROOM REQUIREMENT
    # --------------------------------------------------------

    spec = deepcopy(original)

    for room in spec["rooms"]:

        room.pop("attached_to", None)

    results.append(
        test_feasibility(
            "Test 10 - Without bathroom attachment",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 11: REMOVE EACH HARD RELATIONSHIP INDIVIDUALLY
    # --------------------------------------------------------

    for index, relationship in enumerate(
        original["relationships"]
    ):

        if relationship.get("priority") != "hard":
            continue

        spec = deepcopy(original)

        removed = spec["relationships"].pop(index)

        name = (
            f"Individual removal {index + 1}: "
            f"{removed['type']} "
            f"{removed.get('source', '')} "
            f"{removed.get('target', removed.get('location', ''))}"
        )

        results.append(
            test_feasibility(name, spec)
        )


    # --------------------------------------------------------
    # TEST 12: PLOT SIZE SENSITIVITY
    # --------------------------------------------------------

    for width, length in [
        (45, 50),
        (50, 50),
        (40, 60),
        (50, 60),
        (60, 70),
    ]:

        spec = deepcopy(original)

        spec["plot"]["width"] = width
        spec["plot"]["length"] = length

        results.append(
            test_feasibility(
                f"Plot sensitivity - {width} x {length} ft",
                spec,
            )
        )

    # --------------------------------------------------------
    # TEST 13: FLEXIBLE OUTDOOR PLACEMENT
    # --------------------------------------------------------

    spec = remove_relationships(
        original,
        lambda r: (
            r.get("source") in {
                "parking_1",
                "garden_1",
            }
            or r.get("target") in {
                "parking_1",
                "garden_1",
            }
        ),
    )

    results.append(
        test_feasibility(
            "Flexible outdoor placement",
            spec,
        )
    )

    # --------------------------------------------------------
    # TEST 14: EXACT MINIMUM PARKING DIMENSIONS
    # --------------------------------------------------------

    spec = deepcopy(original)

    for room in spec["rooms"]:

        if room["id"] == "parking_1":

            room["dimensions"] = {
                "width": 9,
                "length": 16,
                "unit": "ft",
                "mode": "exact",
                "priority": "hard",
            }

    results.append(
        test_feasibility(
            "Original requirements with 9 x 16 ft parking",
            spec,
        )
    )



    # --------------------------------------------------------
    # FINAL REPORT
    # --------------------------------------------------------

    print("\n" + "=" * 65)
    print("FINAL DIAGNOSTIC SUMMARY")
    print("=" * 65)

    for result in results:

        print(
            f"{result['status']:12} | "
            f"{result['test']}"
        )

    assert original == original_copy, (
        "Original specification was modified."
    )

    report = {
        "original_specification_unchanged": True,
        "gemini_called": False,
        "housetune_called": False,
        "total_tests": len(results),
        "feasible_tests": sum(
            result["feasible"]
            for result in results
        ),
        "results": results,
    }

    output_path = (
        TEST_DIRECTORY
        / "infeasibility_diagnostic_report.json"
    )

    output_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\nOriginal specification unchanged.")
    print("Diagnostic report:", output_path)


if __name__ == "__main__":
    main()

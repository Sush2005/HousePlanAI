
"""
Connectivity Scalability and Performance Tests
================================================

Stage 4 - Milestone 6 - Step 6.10.6
"""

import json

from copy import deepcopy
from itertools import combinations
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from utils.spatial_constraint_solver_v1 import (
    build_connectivity_geometry_model,
    get_connectivity_model_statistics,
    safely_solve_connectivity_geometry,
)

from utils.test_connectivity_end_to_end_v1 import (
    get_exported_rooms,
    assert_json_compatible,
)


# ============================================================
# 1. BENCHMARK CONFIGURATION
# ============================================================

TEST_CONFIG = {
    "timeout_seconds": 30.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}

REPETITIONS = 3

LEARNED_TYPES = {
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "Kitchen",
    "Bathroom",
    "DiningRoom",
    "Storage",
}

ARCHITECTURAL_TYPES = {
    "Garden",
    "Parking",
    "PoojaRoom",
}


# ============================================================
# 2. SPECIFICATION HELPERS
# ============================================================

def room(room_id, room_type, attached_to=None):

    result = {
        "id": room_id,
        "type": room_type,
        "size": "medium",
    }

    if attached_to is not None:

        result["attached_to"] = attached_to

    return result


def relationship(kind, source, target):

    return {
        "type": kind,
        "source": source,
        "target": target,
        "priority": "hard",
    }


def create_spec(width, length, rooms, relationships):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": "ft",
        },
        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },
        "house_type": "custom",
        "rooms": rooms,
        "relationships": relationships,
    }


# ============================================================
# 3. SCALABILITY CONFIGURATIONS
# ============================================================

compact_rooms = [

    room("living_1", "LivingRoom"),

    room("master_1", "MasterRoom"),

    room("kitchen_1", "Kitchen"),

    room(
        "bathroom_1",
        "Bathroom",
        "master_1",
    ),
]

compact_relationships = [

    relationship(
        "connected", "living_1", "master_1"
    ),

    relationship(
        "access", "living_1", "kitchen_1"
    ),
]

compact_house = create_spec(
    40,
    50,
    compact_rooms,
    compact_relationships,
)


standard_rooms = deepcopy(compact_rooms) + [

    room("common_1", "CommonRoom"),

    room("dining_1", "DiningRoom"),

    room("garden_1", "Garden", "living_1"),

    room("parking_1", "Parking"),
]

standard_relationships = deepcopy(
    compact_relationships
) + [

    relationship(
        "connected", "living_1", "common_1"
    ),

    relationship(
        "access", "kitchen_1", "dining_1"
    ),

    relationship(
        "access", "living_1", "parking_1"
    ),
]

standard_house = create_spec(
    60,
    80,
    standard_rooms,
    standard_relationships,
)


spacious_rooms = deepcopy(standard_rooms) + [

    room("common_2", "CommonRoom"),

    room(
        "bathroom_2",
        "Bathroom",
        "common_2",
    ),
]

spacious_relationships = deepcopy(
    standard_relationships
) + [

    relationship(
        "connected", "living_1", "common_2"
    ),
]

spacious_house = create_spec(
    80,
    100,
    spacious_rooms,
    spacious_relationships,
)


large_rooms = deepcopy(spacious_rooms) + [

    room("common_3", "CommonRoom"),

    room(
        "bathroom_3",
        "Bathroom",
        "common_3",
    ),

    room("pooja_1", "PoojaRoom"),
]

large_relationships = deepcopy(
    spacious_relationships
) + [

    relationship(
        "connected", "living_1", "common_3"
    ),

    relationship(
        "adjacent_to", "living_1", "pooja_1"
    ),
]

large_house = create_spec(
    100,
    120,
    large_rooms,
    large_relationships,
)


maximum_rooms = deepcopy(large_rooms) + [

    room("storage_1", "Storage"),

    room("bathroom_4", "Bathroom"),
]

maximum_relationships = deepcopy(
    large_relationships
) + [

    relationship(
        "adjacent_to", "kitchen_1", "storage_1"
    ),

    relationship(
        "access", "common_1", "bathroom_4"
    ),
]

maximum_house = create_spec(
    120,
    150,
    maximum_rooms,
    maximum_relationships,
)


BENCHMARK_CASES = [

    ("Compact 1BHK", compact_house, 4, 0),

    ("Standard 2BHK", standard_house, 6, 2),

    ("Spacious 3BHK", spacious_house, 8, 2),

    ("Large 4BHK", large_house, 10, 3),

    (
        "Maximum learned-room capacity",
        maximum_house,
        12,
        3,
    ),
]


# ============================================================
# 4. INDEPENDENT GEOMETRIC VERIFICATION
# ============================================================

def rectangles_overlap(first, second):

    overlap_width = min(
        first["x"] + first["width"],
        second["x"] + second["width"],
    ) - max(first["x"], second["x"])

    overlap_length = min(
        first["y"] + first["length"],
        second["y"] + second["length"],
    ) - max(first["y"], second["y"])

    return (
        overlap_width > 0
        and overlap_length > 0
    )


def shared_boundary_length(first, second):

    vertical_overlap = max(

        0,

        min(
            first["y"] + first["length"],
            second["y"] + second["length"],
        ) - max(first["y"], second["y"]),
    )

    horizontal_overlap = max(

        0,

        min(
            first["x"] + first["width"],
            second["x"] + second["width"],
        ) - max(first["x"], second["x"]),
    )

    lengths = [0]

    if (

        first["x"] + first["width"] == second["x"]

        or second["x"] + second["width"] == first["x"]
    ):

        lengths.append(vertical_overlap)

    if (

        first["y"] + first["length"] == second["y"]

        or second["y"] + second["length"] == first["y"]
    ):

        lengths.append(horizontal_overlap)

    return max(lengths)


def verify_all_contacts(raw_spec, rectangles):

    checked = 0

    for record in raw_spec["relationships"]:

        source = rectangles[record["source"]]

        target = rectangles[record["target"]]

        assert shared_boundary_length(
            source, target
        ) >= 36, record

        checked += 1

    for record in raw_spec["rooms"]:

        parent = record.get("attached_to")

        if parent is None:

            continue

        assert shared_boundary_length(

            rectangles[record["id"]],

            rectangles[parent],

        ) >= 36, record

        checked += 1

    return checked


# ============================================================
# 5. BENCHMARK EXECUTION
# ============================================================

def main():

    print("\n===== CONNECTIVITY SCALABILITY TESTS =====")

    passed = 0

    case_reports = []

    original_config = deepcopy(TEST_CONFIG)

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    for (
        case_name,
        raw_spec,
        expected_learned,
        expected_architectural,
    ) in BENCHMARK_CASES:

        print(f"\n--- {case_name} ---")

        original_spec = deepcopy(raw_spec)

        # ----------------------------------------------------
        # 6. MODEL COMPLEXITY
        # ----------------------------------------------------

        build_start = perf_counter()

        context = build_connectivity_geometry_model(

            raw_spec,

            config=TEST_CONFIG,
        )

        build_seconds = perf_counter() - build_start

        statistics = get_connectivity_model_statistics(
            context
        )

        learned_count = sum(

            record["type"] in LEARNED_TYPES

            for record in raw_spec["rooms"]
        )

        architectural_count = sum(

            record["type"] in ARCHITECTURAL_TYPES

            for record in raw_spec["rooms"]
        )

        total_rooms = len(raw_spec["rooms"])

        check(
            "Expected learned-room count",
            learned_count == expected_learned,
        )

        check(
            "Expected architectural-space count",
            architectural_count == expected_architectural,
        )

        check(
            "All spaces classified",
            learned_count + architectural_count
            == total_rooms,
        )

        check(
            "Learned-room capacity respected",
            learned_count <= 12,
        )

        check(
            "Model ready for execution",
            statistics["ready_for_execution"],
        )

        check(
            "Constraint coverage verified",
            statistics["constraint_coverage_verified"],
        )

        check(
            "Mathematical variables available",
            statistics["variables"][
                "actual_cp_sat_variables"
            ] > 0,
        )

        check(
            "Mathematical constraints available",
            statistics["constraints"][
                "actual_cp_sat_constraints"
            ] > 0,
        )

        check(
            "Model construction does not execute solver",
            statistics["solver_executed"] is False,
        )

        # ----------------------------------------------------
        # 7. REPEATED SOLVER EXECUTION
        # ----------------------------------------------------

        run_reports = []

        for run_number in range(1, REPETITIONS + 1):

            print(f"\nRun {run_number}/{REPETITIONS}")

            start = perf_counter()

            response = safely_solve_connectivity_geometry(

                raw_spec,

                config=TEST_CONFIG,

                include_error_details=True,
            )

            total_seconds = perf_counter() - start

            if not response["success"]:

                print(json.dumps(response, indent=4))

            check(
                "Pipeline successful",
                response["success"] is True,
            )

            check(
                "Feasible mathematical solution",
                response["solver"]["status"]
                in {"OPTIMAL", "FEASIBLE"},
            )

            check(
                "Verified geometry available",
                response["geometry_available"] is True,
            )

            exported_rooms = get_exported_rooms(response)

            check(
                "All room identities preserved",
                set(exported_rooms) == {
                    record["id"]
                    for record in raw_spec["rooms"]
                },
            )

            rectangles = {

                room_id: record["geometry_inches"]

                for room_id, record
                in exported_rooms.items()
            }

            # -----------------------------------------------
            # 8. INDEPENDENT NON-OVERLAP CHECK
            # -----------------------------------------------

            checked_pairs = 0

            for first_id, second_id in combinations(
                rectangles, 2
            ):

                assert not rectangles_overlap(

                    rectangles[first_id],

                    rectangles[second_id],

                ), f"Overlap: {first_id}, {second_id}"

                checked_pairs += 1

            check(
                "All room pairs independently verified",
                checked_pairs
                == total_rooms * (total_rooms - 1) // 2,
            )

            # -----------------------------------------------
            # 9. INDEPENDENT CONTACT CHECK
            # -----------------------------------------------

            checked_requirements = verify_all_contacts(

                raw_spec,

                rectangles,
            )

            expected_requirements = (

                len(raw_spec["relationships"])

                + sum(
                    record.get("attached_to") is not None

                    for record in raw_spec["rooms"]
                )
            )

            check(
                "All mandatory contacts independently verified",
                checked_requirements == expected_requirements,
            )

            check(
                "Mandatory connectivity satisfaction 100%",
                response["verification"][
                    "mandatory_connectivity_satisfaction"
                ] == 100.0,
            )

            execution = response["diagnostics"][
                "execution_statistics"
            ]

            check(
                "Valid solver wall time",
                execution["wall_time_seconds"] >= 0,
            )

            check(
                "Valid search branch count",
                execution["num_branches"] >= 0,
            )

            check(
                "Valid conflict count",
                execution["num_conflicts"] >= 0,
            )

            check(
                "Doors not falsely verified",
                not response["implementation_status"][
                    "doors_verified"
                ],
            )

            check(
                "Circulation not falsely verified",
                not response["implementation_status"][
                    "circulation_verified"
                ],
            )

            check(
                "Response JSON serializable",
                assert_json_compatible(response),
            )

            check(
                "Original specification unchanged",
                raw_spec == original_spec,
            )

            run_reports.append({

                "run": run_number,

                "solver_status":
                    response["solver"]["status"],

                "solver_wall_time_seconds":
                    execution["wall_time_seconds"],

                "end_to_end_seconds":
                    total_seconds,

                "num_conflicts":
                    execution["num_conflicts"],

                "num_branches":
                    execution["num_branches"],

                "num_booleans":
                    execution["num_booleans"],

                "checked_room_pairs":
                    checked_pairs,

                "verified_requirements":
                    checked_requirements,

                "mandatory_satisfaction": 100.0,
            })

        # ----------------------------------------------------
        # 10. AGGREGATE PERFORMANCE METRICS
        # ----------------------------------------------------

        solver_times = [

            record["solver_wall_time_seconds"]

            for record in run_reports
        ]

        end_to_end_times = [

            record["end_to_end_seconds"]

            for record in run_reports
        ]

        report = {

            "case": case_name,

            "total_rooms": total_rooms,

            "learned_rooms": learned_count,

            "architectural_spaces":
                architectural_count,

            "mandatory_requirements":
                statistics["connectivity"][
                    "mandatory_requirements"
                ],

            "unique_contacts":
                statistics["connectivity"][
                    "unique_geometric_contacts"
                ],

            "mathematical_variables":
                statistics["variables"][
                    "actual_cp_sat_variables"
                ],

            "mathematical_constraints":
                statistics["constraints"][
                    "actual_cp_sat_constraints"
                ],

            "model_build_seconds": build_seconds,

            "successful_runs": len(run_reports),

            "mean_solver_seconds": mean(solver_times),

            "median_solver_seconds": median(solver_times),

            "minimum_solver_seconds": min(solver_times),

            "maximum_solver_seconds": max(solver_times),

            "mean_end_to_end_seconds":
                mean(end_to_end_times),

            "mean_search_branches": mean(

                record["num_branches"]

                for record in run_reports
            ),

            "mean_conflicts": mean(

                record["num_conflicts"]

                for record in run_reports
            ),

            "mandatory_satisfaction": 100.0,

            "runs": run_reports,
        }

        check(
            "All repeated runs successful",
            len(run_reports) == REPETITIONS,
        )

        check(
            "Valid aggregated performance metrics",
            report["minimum_solver_seconds"]
            <= report["mean_solver_seconds"]
            <= report["maximum_solver_seconds"],
        )

        case_reports.append(report)

    # ========================================================
    # 11. FINAL COVERAGE
    # ========================================================

    print("\n--- Final scalability coverage ---")

    check(
        "All five configurations passed",
        len(case_reports) == 5,
    )

    total_runs = sum(

        record["successful_runs"]

        for record in case_reports
    )

    check(
        "All fifteen benchmark runs successful",
        total_runs == 15,
    )

    check(
        "Maximum learned-room capacity tested",
        case_reports[-1]["learned_rooms"] == 12,
    )

    check(
        "Maximum total-space configuration tested",
        case_reports[-1]["total_rooms"] == 15,
    )

    check(
        "Variable count increases with configuration size",
        all(

            first["mathematical_variables"]
            < second["mathematical_variables"]

            for first, second in zip(
                case_reports,
                case_reports[1:],
            )
        ),
    )

    check(
        "Constraint count increases with configuration size",
        all(

            first["mathematical_constraints"]
            < second["mathematical_constraints"]

            for first, second in zip(
                case_reports,
                case_reports[1:],
            )
        ),
    )

    check(
        "Full mandatory satisfaction across configurations",
        all(

            record["mandatory_satisfaction"] == 100.0

            for record in case_reports
        ),
    )

    check(
        "Original solver configuration unchanged",
        TEST_CONFIG == original_config,
    )

    # ========================================================
    # 12. PERFORMANCE SUMMARY
    # ========================================================

    all_runs = [

        run

        for report in case_reports

        for run in report["runs"]
    ]

    summary = {

        "version": "1.0",

        "stage": "connectivity_scalability",

        "success": True,

        "configurations_tested": len(case_reports),

        "repetitions_per_configuration": REPETITIONS,

        "total_benchmark_runs": total_runs,

        "successful_runs": total_runs,

        "minimum_room_count": 4,

        "maximum_room_count": 15,

        "maximum_learned_room_count": 12,

        "total_room_instances": sum(

            report["total_rooms"]
            * report["successful_runs"]

            for report in case_reports
        ),

        "total_checked_room_pairs": sum(

            run["checked_room_pairs"]

            for run in all_runs
        ),

        "total_verified_requirements": sum(

            run["verified_requirements"]

            for run in all_runs
        ),

        "mean_solver_seconds": mean(

            run["solver_wall_time_seconds"]

            for run in all_runs
        ),

        "maximum_solver_seconds": max(

            run["solver_wall_time_seconds"]

            for run in all_runs
        ),

        "mean_end_to_end_seconds": mean(

            run["end_to_end_seconds"]

            for run in all_runs
        ),

        "mandatory_connectivity_satisfaction": 100.0,

        "doors_verified": False,

        "circulation_verified": False,

        "soft_optimization_implemented": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,

        "case_reports": case_reports,
    }

    # ========================================================
    # 13. SAVE BENCHMARK REPORT
    # ========================================================

    report_directory = (

        Path(__file__).resolve().parents[1]

        / "generated"
    )

    report_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = (

        report_directory

        / "connectivity_scalability_report_v1.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False,
        )

    print("\n===== PERFORMANCE COMPARISON =====")

    for report in case_reports:

        print(

            f"{report['case']}: "

            f"Rooms={report['total_rooms']}, "

            f"Variables={report['mathematical_variables']}, "

            f"Constraints={report['mathematical_constraints']}, "

            f"Mean solver time="
            f"{report['mean_solver_seconds']:.6f}s"
        )

    print("\n===== CONNECTIVITY SCALABILITY SUMMARY =====")

    print(json.dumps(summary, indent=4))

    print("\nReport saved to:", report_path)

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll connectivity scalability tests passed!")


if __name__ == "__main__":

    main()

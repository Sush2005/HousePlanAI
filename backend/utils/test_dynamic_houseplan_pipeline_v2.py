
"""
HousePlan AI - Dynamic End-to-End Pipeline Testing V2

Supports:
1. Natural-language prompts using Gemini
2. Offline structured architectural specifications
3. HouseTune inference
4. Hybrid spatial solving
5. Compactness optimization
6. Accessibility repair
7. Door planning
8. Architectural rendering
9. Automated evaluation reports
"""

import json
import time
import traceback

from pathlib import Path
from datetime import datetime
from copy import deepcopy

from utils.intelligent_parser_router_v2 import (
    handle_intelligent_house_prompt_v2,
    DEFAULT_ONLINE_TIMEOUT_SECONDS,
)

from utils.vastu_visualizer_v1 import (
    generate_vastu_visualization_bundle,
)

from utils.vastu_schema_v1 import (
    validate_vastu_preferences,
)

from utils.vastu_spatial_optimizer_v1 import (
    prepare_vastu_specification,
)

from utils.vastu_evaluator_v1 import (
    evaluate_floorplan_vastu,
)

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
)

from utils.housetune_inference_v1 import (
    HouseTuneInferenceEngine,
    export_housetune_predictions,
)

from utils.hybrid_spatial_solver_v1 import (
    build_hybrid_geometry_model,
    solve_hybrid_geometry,
)

from utils.compact_geometry_optimizer_v2 import (
    refine_compact_geometry,
)

from utils.accessibility_geometry_repair_v2 import (
    repair_accessible_geometry,
)

from utils.architectural_door_planner_v2 import (
    generate_architectural_doors,
)

from utils.architectural_floorplan_renderer_v2 import (
    generate_architectural_floorplan,
)

from utils.dynamic_architectural_partition_v2 import (
    analyze_architectural_partition,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

BACKEND = Path(__file__).resolve().parents[1]

OUTPUT_ROOT = (
    BACKEND
    / "generated"
    / "diverse_prompt_tests_v2"
)

SOLVER_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}

REFINEMENT_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


# ============================================================
# 2. GENERAL UTILITIES
# ============================================================

def save_json(data, path):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    return str(path)


def create_output_directory():

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    directory = OUTPUT_ROOT / f"test_{timestamp}"

    directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    return directory


def print_heading(title):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)


def execute_stage(
    stage_name,
    function,
    report,
):

    print_heading(stage_name)

    start = time.perf_counter()

    try:

        result = function()

        elapsed = time.perf_counter() - start

        report["stages"][stage_name] = {
            "execution_success": True,
            "elapsed_seconds": round(elapsed, 3),
        }

        print(
            f"Stage executed in {elapsed:.3f} seconds"
        )

        return result

    except Exception as error:

        elapsed = time.perf_counter() - start

        report["stages"][stage_name] = {
            "execution_success": False,
            "elapsed_seconds": round(elapsed, 3),
            "error": str(error),
        }

        raise


def require_success(result, stage_name):

    if not isinstance(result, dict):

        raise RuntimeError(
            f"{stage_name}: invalid response format"
        )

    if not result.get("success"):

        reason = (
            result.get("failure_reason")
            or result.get("fallback_reason")
            or result.get("error")
            or result.get("status")
            or "Unknown failure"
        )

        raise RuntimeError(
            f"{stage_name} unsuccessful: {reason}"
        )

    print(f"{stage_name}: PASS")


def require_hard_geometry(result, stage_name):

    verification = result.get(
        "verification", {}
    )

    if not verification.get("success"):

        raise RuntimeError(
            f"{stage_name}: geometry verification failed"
        )

    if not verification.get(
        "all_supported_hard_geometry_verified"
    ):

        raise RuntimeError(
            f"{stage_name}: mandatory constraints "
            "were not fully verified"
        )

    print("Mandatory geometry constraints: PASS")


# ============================================================
# 3. NATURAL-LANGUAGE PARSING
# ============================================================


def parse_natural_language(
    prompt,
    force_offline=False,
    timeout_seconds=DEFAULT_ONLINE_TIMEOUT_SECONDS,
):

    response = handle_intelligent_house_prompt_v2(

        prompt=prompt,

        force_offline=force_offline,

        timeout_seconds=timeout_seconds,
    )

    parser_response = response["parser_response"]

    router = response["router"]

    status = parser_response.get("status")

    print("Parser status:", status)

    print("Parser used:", router["parser_used"])

    print("Fallback used:", router["fallback_used"])

    print(
        "Fallback reason:",
        router["fallback_reason"],
    )

    print(
        "Online waiting time:",
        router["online_elapsed_seconds"],
        "seconds",
    )

    print(
        "Total parsing time:",
        router["total_elapsed_seconds"],
        "seconds",
    )

    if (
        status != "success"
        or not response["user_response"].get(
            "can_generate_plan"
        )
    ):

        return {
            "success": False,
            "status": status,
            "response": response,
            "raw_spec": None,
        }

    raw_spec = parser_response.get(
        "specification"
    )

    if not isinstance(raw_spec, dict):

        raise ValueError(
            "Parser returned success but no raw "
            "architectural specification was found."
        )

    if router.get(
        "requires_specification_review"
    ):

        print(
            "\nWARNING: Offline specification "
            "requires review."
        )

        print("\nExtracted specification:")

        print(json.dumps(
            raw_spec,
            indent=4,
            ensure_ascii=False,
        ))

        print("\nParser assumptions:")

        print(json.dumps(
            parser_response.get("assumptions", []),
            indent=4,
            ensure_ascii=False,
        ))

        print("\nArchitectural preferences:")

        print(json.dumps(
            response.get("architectural_preferences", {}),
            indent=4,
            ensure_ascii=False,
        ))

        print("\nParser warnings:")

        print(json.dumps(
            parser_response.get("warnings", []),
            indent=4,
            ensure_ascii=False,
        ))

    return {
        "success": True,
        "status": status,
        "response": response,
        "raw_spec": deepcopy(raw_spec),
    }


# ============================================================
# 4. OFFLINE SPECIFICATION LOADING
# ============================================================

def load_offline_specification(file_path):

    path = Path(file_path)

    if not path.is_absolute():

        path = BACKEND / path

    if not path.is_file():

        raise FileNotFoundError(
            f"Specification file not found: {path}"
        )

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    # Support either a direct raw specification
    # or a response containing "specification".

    if "specification" in data:

        data = data["specification"]

    if not isinstance(data, dict):

        raise ValueError(
            "Invalid architectural specification"
        )

    return data


# ============================================================
# 5. ROOM PRESERVATION EVALUATION
# ============================================================

def evaluate_room_preservation(
    validated_spec,
    geometry,
):

    expected = {
        room["id"]: room["type"]
        for room in validated_spec["rooms"]
    }

    actual = {
        room["room_id"]: room["room_type"]
        for room in geometry["rooms"]
    }

    missing = sorted(
        set(expected) - set(actual)
    )

    unexpected = sorted(
        set(actual) - set(expected)
    )

    incorrect_types = []

    for room_id in expected.keys() & actual.keys():

        if expected[room_id] != actual[room_id]:

            incorrect_types.append({
                "room_id": room_id,
                "expected": expected[room_id],
                "actual": actual[room_id],
            })

    duplicate_ids = (
        len(actual) != len(geometry["rooms"])
    )

    success = (
        not missing
        and not unexpected
        and not incorrect_types
        and not duplicate_ids
    )

    return {
        "success": success,
        "expected_room_count": len(expected),
        "actual_room_count": len(geometry["rooms"]),
        "missing_rooms": missing,
        "unexpected_rooms": unexpected,
        "incorrect_room_types": incorrect_types,
        "duplicate_room_ids": duplicate_ids,
    }


# ============================================================
# 6. EXPLICIT DOOR RELATIONSHIP EVALUATION
# ============================================================

def evaluate_requested_door_connections(
    validated_spec,
    door_plan,
):

    graph = door_plan["verification"][
        "door_connectivity_graph"
    ]

    indoor_ids = set(graph)

    satisfied = []
    unsatisfied = []
    not_evaluated = []

    for relationship in validated_spec.get(
        "relationships", []
    ):

        if relationship.get("priority") != "hard":
            continue

        if relationship.get("type") not in (
            "access",
            "connected",
        ):
            continue

        source = relationship.get("source")
        target = relationship.get("target")

        record = {
            "type": relationship["type"],
            "source": source,
            "target": target,
        }

        if (
            source not in indoor_ids
            or target not in indoor_ids
        ):

            not_evaluated.append(record)
            continue

        if target in graph.get(source, []):

            satisfied.append(record)

        else:

            unsatisfied.append(record)

    return {
        "all_evaluated_connections_have_direct_doors": (
            not unsatisfied
        ),
        "satisfied": satisfied,
        "unsatisfied": unsatisfied,
        "outdoor_connections_not_evaluated": (
            not_evaluated
        ),
    }


# ============================================================
# 7. FINAL EVALUATION
# ============================================================

def evaluate_final_houseplan(
    validated_spec,
    repaired_response,
    architectural_response,
):

    geometry = repaired_response["geometry"]

    verification = repaired_response["verification"]

    door_plan = repaired_response["door_plan"]

    door_verification = door_plan["verification"]

    partition = analyze_architectural_partition(
        geometry
    )

    room_report = evaluate_room_preservation(
        validated_spec,
        geometry,
    )

    requested_doors = (
        evaluate_requested_door_connections(
            validated_spec,
            door_plan,
        )
    )

    wall_report = architectural_response[
        "architectural_walls"
    ]

    files_exist = all(
        Path(path).is_file()
        and Path(path).stat().st_size > 0
        for path in architectural_response[
            "files"
        ].values()
    )

    checks = {
        "room_preservation": room_report["success"],

        "mandatory_geometry": bool(
            verification.get(
                "all_supported_hard_geometry_verified"
            )
        ),

        "geometry_verification": bool(
            verification.get("success")
        ),

        "area_conservation": bool(
            partition["area_summary"][
                "area_conservation_verified"
            ]
        ),

        "door_verification": bool(
            door_verification.get("success")
        ),

        "full_indoor_door_accessibility": (
            door_verification[
                "door_accessibility_percentage"
            ] == 100.0
        ),

        "main_entrance": bool(
            door_verification.get(
                "main_entrance_verified"
            )
        ),

        "wall_coverage": bool(
            wall_report["verification"][
                "wall_coverage_verified"
            ]
        ),

        "opening_consistency": bool(
            wall_report["verification"][
                "opening_consistency_verified"
            ]
        ),

        "rendering_success": bool(
            architectural_response["success"]
        ),

        "exported_files_exist": files_exist,
    }

    passed = sum(
        bool(value)
        for value in checks.values()
    )

    total = len(checks)

    warnings = list(
        architectural_response.get("warnings", [])
    )

    if requested_doors["unsatisfied"]:

        warnings.append(
            "Some mandatory access/connected "
            "relationships do not have direct "
            "door openings."
        )

    if requested_doors[
        "outdoor_connections_not_evaluated"
    ]:

        warnings.append(
            "Outdoor access relationships require "
            "additional verification."
        )

    if partition["has_unallocated_space"]:

        warnings.append(
            "Some indoor space remains unallocated."
        )

    geometry_passed = all(checks.values())

    door_requirements_passed = (
        not requested_doors["unsatisfied"]
    )

    return {
        "success": (
            geometry_passed
            and door_requirements_passed
        ),

        "geometry_and_rendering_passed": (
            geometry_passed
        ),

        "checks": checks,

        "checks_passed": passed,

        "total_checks": total,

        "check_pass_percentage": round(
            passed / total * 100,
            2,
        ),

        "room_preservation": room_report,

        "requested_door_connections": (
            requested_doors
        ),

        "area_summary": partition["area_summary"],

        "gap_free_geometry": (
            partition["gap_free_geometry"]
        ),

        "door_accessibility_percentage": (
            door_verification[
                "door_accessibility_percentage"
            ]
        ),

        "internal_door_count": (
            door_plan["internal_door_count"]
        ),

        "total_door_count": (
            door_plan["total_door_count"]
        ),

        "wall_summary": wall_report["summary"],

        "warnings": warnings,

        # These require independent evaluation.
        "natural_language_fidelity_verified": False,

        "soft_preference_satisfaction_verified": False,

        "swing_clearance_verified": False,

        "outdoor_access_verified": False,

        "structural_safety_verified": False,

        "construction_ready": False,
    }


# ============================================================
# 8. COMPLETE DYNAMIC PIPELINE
# ============================================================


def run_dynamic_pipeline(
    prompt,
    engine,
    raw_spec=None,
    force_offline=False,
    timeout_seconds=DEFAULT_ONLINE_TIMEOUT_SECONDS,
    review_callback=None,
    vastu_preferences=None,
):

    start_time = time.perf_counter()

    output_directory = create_output_directory()

    report = {
        "pipeline_version": "2.0",

        "success": False,

        "status": "RUNNING",

        "prompt": prompt,

        "mode": (
            "existing_json"
            if raw_spec is not None
            else (
                "forced_offline"
                if force_offline
                else "automatic"
            )
        ),

        "parser_used": (
            "existing_json"
            if raw_spec is not None
            else None
        ),

        "router": None,

        "architectural_preferences": None,

        "specification_review": {
            "required": False,
            "approved": None,
        },

        "output_directory": str(
            output_directory
        ),

        "stages": {},

        "evaluation": None,

        "failure_stage": None,

        "error": None,
    }



    (output_directory / "user_prompt.txt").write_text(
        prompt,
        encoding="utf-8",
    )

    try:
        # NEW: VASTU PREFERENCE VALIDATION

        current_stage = "0. VASTU PREFERENCE VALIDATION"

        vastu_preferences = (
            validate_vastu_preferences(
                vastu_preferences or {}
            )
        )

        vastu_enabled = vastu_preferences["enabled"]

        if vastu_enabled:

            report["vastu_preferences"] = deepcopy(
                vastu_preferences
            )

            print("\nVASTU PLANNING ENABLED")

            print(
                "Plot facing:",
                vastu_preferences["plot_facing"],
            )

            print(
                "Mode:",
                vastu_preferences["mode"],
            )

        

        # ----------------------------------------------------
        # STAGE 1: GEMINI PARSING
        # ----------------------------------------------------

        
        # ----------------------------------------------------
        # STAGE 1: INTELLIGENT PARSING
        # ----------------------------------------------------

        
        if raw_spec is None:

            current_stage = (
                "1. INTELLIGENT PARSING"
            )

            parsed = execute_stage(

                current_stage,

                lambda: parse_natural_language(

                    prompt,

                    force_offline=force_offline,

                    timeout_seconds=timeout_seconds,
                ),

                report,
            )

            parser_result = parsed["response"]

            router = parser_result["router"]

            report["router"] = deepcopy(
                router
            )

            report["parser_used"] = (
                router["parser_used"]
            )

            report["architectural_preferences"] = (
                deepcopy(
                    parser_result.get(
                        "architectural_preferences"
                    )
                )
            )

            report["parser_response"] = (
                parser_result.get(
                    "user_response"
                )
            )

            save_json(

                parser_result,

                output_directory
                / "intelligent_parser_response.json",
            )

            save_json(

                router,

                output_directory
                / "parser_router_metadata.json",
            )

            # Stop if clarification or unsupported.

            if not parsed["success"]:

                report["status"] = (
                    parsed["status"]
                )

                report["failure_stage"] = (
                    current_stage
                )

                print(
                    "\nParser did not return "
                    "a valid plan."
                )

                print(json.dumps(

                    report["parser_response"],

                    indent=4,

                    ensure_ascii=False,
                ))

                return report

            raw_spec = parsed["raw_spec"]

            # Save the extracted specification
            # even if the user rejects it.

            save_json(

                raw_spec,

                output_directory
                / "raw_architectural_spec.json",
            )

            # --------------------------------------------
            # OFFLINE SPECIFICATION REVIEW
            # --------------------------------------------

            review_required = router.get(

                "requires_specification_review",

                False,
            )

            report["specification_review"][
                "required"
            ] = review_required

            if review_required:

                current_stage = (
                    "1B. SPECIFICATION REVIEW"
                )

                if review_callback is None:

                    report["status"] = (
                        "review_required"
                    )

                    report["failure_stage"] = (
                        current_stage
                    )

                    print(
                        "\nSpecification approval "
                        "is required before generation."
                    )

                    return report

                approved = (
                    review_callback(
                        deepcopy(parser_result)
                    ) is True
                )

                report["specification_review"][
                    "approved"
                ] = approved

                if not approved:

                    report["status"] = (
                        "review_rejected"
                    )

                    report["failure_stage"] = (
                        current_stage
                    )

                    print(
                        "\nSpecification rejected. "
                        "Floor plan generation stopped."
                    )

                    return report

                print(
                    "\nOffline specification approved."
                )

        
        else:

            print_heading(
                "1. EXISTING JSON SPECIFICATION"
            )

            raw_spec = deepcopy(raw_spec)

            report["stages"][
                "1. INTELLIGENT PARSING"
            ] = {
                "skipped": True,
                "reason": (
                    "Existing JSON specification"
                ),
            }

        # NEW: PREPARE VASTU SPECIFICATION

        if vastu_enabled:

            current_stage = "1C. VASTU SPECIFICATION"

            raw_spec, _ = prepare_vastu_specification(
                raw_spec,
                vastu_preferences,
            )

        # EXISTING CODE - KEEP UNCHANGED

        save_json(
            raw_spec,
            output_directory
            / "raw_architectural_spec.json",
        )

    


        # ----------------------------------------------------
        # STAGE 2: SPECIFICATION VALIDATION
        # ----------------------------------------------------

        current_stage = "2. SPECIFICATION VALIDATION"

        validated_spec = execute_stage(
            current_stage,
            lambda: validate_architectural_spec_v2(
                deepcopy(raw_spec)
            ),
            report,
        )

        save_json(
            validated_spec,
            output_directory
            / "architectural_spec.json",
        )

        print("Architectural specification validated.")

        print("\nExtracted rooms:")

        for room in validated_spec["rooms"]:

            print(
                f" - {room['id']}: {room['type']}"
            )

        print(
            "\nTotal spaces:",
            len(validated_spec["rooms"]),
        )

        # ----------------------------------------------------
        # STAGE 3: HOUSETUNE INFERENCE
        # ----------------------------------------------------

        current_stage = "3. HOUSETUNE INFERENCE"

        inference = execute_stage(
            current_stage,
            lambda: engine.predict(
                prompt,
                deepcopy(raw_spec),
            ),
            report,
        )

        require_success(
            inference,
            "HouseTune inference",
        )

        prediction_path = (
            output_directory
            / "housetune_predictions.json"
        )

        export_housetune_predictions(
            inference,
            prediction_path,
        )

        exported_inference = json.loads(
            prediction_path.read_text(
                encoding="utf-8"
            )
        )

        print(
            "Learned rooms:",
            inference["active_room_count"],
        )

        # ----------------------------------------------------
        # STAGE 4: HYBRID SPATIAL SOLVER
        # ----------------------------------------------------

        current_stage = "4. HYBRID SPATIAL SOLVER"

        hybrid = execute_stage(
            current_stage,
            lambda: solve_hybrid_geometry(
                deepcopy(raw_spec),
                deepcopy(exported_inference),
                config=SOLVER_CONFIG,
                vastu_preferences=vastu_preferences,
            ),
            report,
        )

        save_json(
            hybrid,
            output_directory
            / "hybrid_geometry.json",
        )

        require_success(
            hybrid,
            "Hybrid spatial solver",
        )

        require_hard_geometry(
            hybrid,
            "Hybrid spatial solver",
        )

        print("Solver status:", hybrid.get("status"))

        # ----------------------------------------------------
        # STAGE 5: COMPACTNESS REFINEMENT
        # ----------------------------------------------------

        current_stage = "5. COMPACTNESS REFINEMENT"

        def compactness_stage():

            context = build_hybrid_geometry_model(
                deepcopy(raw_spec),
                deepcopy(exported_inference),
                config=REFINEMENT_CONFIG,
                vastu_preferences=vastu_preferences,
            )

            return refine_compact_geometry(
                context,
                deepcopy(hybrid),
                config=REFINEMENT_CONFIG,
            )

        compact = execute_stage(
            current_stage,
            compactness_stage,
            report,
        )

        save_json(
            compact,
            output_directory
            / "compact_geometry.json",
        )

        require_success(
            compact,
            "Compactness refinement",
        )

        require_hard_geometry(
            compact,
            "Compactness refinement",
        )

        print(json.dumps(
            compact.get("comparison", {}),
            indent=4,
        ))

        # ----------------------------------------------------
        # STAGE 6: ACCESSIBILITY REPAIR
        # ----------------------------------------------------

        current_stage = "6. ACCESSIBILITY REPAIR"

        def accessibility_stage():

            context = build_hybrid_geometry_model(
                deepcopy(raw_spec),
                deepcopy(exported_inference),
                config=REFINEMENT_CONFIG,
                vastu_preferences=vastu_preferences,
            )

            return repair_accessible_geometry(
                context,
                deepcopy(compact),
                config=REFINEMENT_CONFIG,
                front_only=False,
            )

        repaired = execute_stage(
            current_stage,
            accessibility_stage,
            report,
        )

        save_json(
            repaired,
            output_directory
            / "accessibility_repaired_geometry.json",
        )

        require_success(
            repaired,
            "Accessibility repair",
        )

        require_hard_geometry(
            repaired,
            "Accessibility repair",
        )

        accessibility = repaired["accessibility"]

        if not accessibility[
            "all_rooms_potentially_accessible"
        ]:

            raise RuntimeError(
                "Not all indoor rooms are accessible."
            )

        print(
            "Potential accessibility:",
            accessibility[
                "potential_accessibility_percentage"
            ],
            "%",
        )

        # ----------------------------------------------------
        # STAGE 7: DOOR PLANNING
        # ----------------------------------------------------

        current_stage = "7. DOOR PLANNING"

        doors = execute_stage(
            current_stage,
            lambda: generate_architectural_doors(
                repaired["geometry"]
            ),
            report,
        )

        save_json(
            doors,
            output_directory / "door_plan.json",
        )

        require_success(
            doors,
            "Architectural door planning",
        )

        if not doors["verification"]["success"]:

            raise RuntimeError(
                "Door verification failed."
            )

        if not doors["verification"][
            "all_rooms_connected_by_planned_doors"
        ]:

            raise RuntimeError(
                "Some rooms remain unreachable."
            )

        repaired["door_plan"] = doors

        repaired["doors_implemented"] = True

        save_json(
            repaired,
            output_directory
            / "accessibility_repaired_geometry.json",
        )

        print(
            "Internal doors:",
            doors["internal_door_count"],
        )

        print(
            "Total doors:",
            doors["total_door_count"],
        )

        # ----------------------------------------------------
        # STAGE 8: ARCHITECTURAL RENDERING
        # ----------------------------------------------------

        current_stage = "8. ARCHITECTURAL RENDERING"

        architectural = execute_stage(
            current_stage,
            lambda: generate_architectural_floorplan(
                repaired,
                output_directory,
                include_windows=True,
            ),
            report,
        )

        require_success(
            architectural,
            "Architectural rendering",
        )

        report["files"] = architectural["files"]

        # ----------------------------------------------------
        # STAGE 9: FINAL EVALUATION
        # ----------------------------------------------------

        current_stage = "9. FINAL EVALUATION"

        evaluation = execute_stage(
            current_stage,
            lambda: evaluate_final_houseplan(
                validated_spec,
                repaired,
                architectural,
            ),
            report,
        )

        
        report["evaluation"] = evaluation

        report["success"] = evaluation["success"]

        report["status"] = (
            "SUCCESS"
            if evaluation["success"]
            else "GENERATED_WITH_UNRESOLVED_REQUIREMENTS"
        )

        # ----------------------------------------------------
        # STAGE 10: OPTIONAL VASTU ANALYSIS
        # ----------------------------------------------------

        if vastu_enabled and evaluation["success"]:

            current_stage = "10. VASTU ANALYSIS"

            try:

                floorplan_path = Path(
                    architectural["files"]["json"]
                )

                vastu_output_directory = (
                    output_directory
                    / "vastu_visualization"
                )

                vastu_result = execute_stage(
                    current_stage,
                    lambda: generate_vastu_visualization_bundle(
                        floorplan=floorplan_path,
                        output_directory=vastu_output_directory,
                        plot_facing=vastu_preferences[
                            "plot_facing"
                        ],
                    ),
                    report,
                )

                require_success(
                    vastu_result,
                    "Vastu visualization",
                )

                report["vastu"] = {
                    "enabled": True,
                    "success": True,
                    "status": "SUCCESS",
                    "preferences": deepcopy(
                        vastu_preferences
                    ),
                    "overall_score": vastu_result[
                        "overall_score"
                    ],
                    "plot_facing": vastu_result[
                        "plot_facing"
                    ],
                    "default_view": "clean",
                    "direction_grid_optional": True,
                    "files": vastu_result["files"],
                    "report": vastu_result["report"],
                    "engineering_verified": False,
                    "construction_ready": False,
                }

                print(
                    "\nVastu compatibility:",
                    vastu_result["overall_score"],
                    "/ 100",
                )

            except Exception as vastu_error:

                report["stages"][current_stage][
                    "execution_success"
                ] = False

                report["stages"][current_stage][
                    "error"
                ] = str(vastu_error)

                report["vastu"] = {
                    "enabled": True,
                    "success": False,
                    "status": "ANALYSIS_FAILED",
                    "preferences": deepcopy(
                        vastu_preferences
                    ),
                    "error": str(vastu_error),
                }

                evaluation["warnings"].append(
                    "Vastu visualization could not be "
                    "completed. The architectural floor "
                    "plan remains available."
                )

                print(
                    "Vastu analysis warning:",
                    str(vastu_error),
                )

        else:

            report["vastu"] = {
                "enabled": vastu_enabled,
                "success": False,
                "status": (
                    "SKIPPED_ARCHITECTURAL_FAILURE"
                    if vastu_enabled
                    else "DISABLED"
                ),
            }

        return report


    except Exception as error:

        report["success"] = False

        report["status"] = "FAILED"

        report["failure_stage"] = current_stage

        report["error"] = str(error)

        print_heading("PIPELINE FAILURE")

        print("Failed stage:", current_stage)

        print("Reason:", str(error))

        (output_directory / "error_traceback.txt").write_text(
            traceback.format_exc(),
            encoding="utf-8",
        )

        return report

    finally:

        report["total_execution_seconds"] = round(
            time.perf_counter() - start_time,
            3,
        )

        save_json(
            report,
            output_directory
            / "evaluation_report.json",
        )

        print_pipeline_summary(report)


# ============================================================
# 9. TERMINAL SUMMARY
# ============================================================

def print_pipeline_summary(report):

    print_heading("FINAL PIPELINE SUMMARY")

    print("Status:", report["status"])

    print("Success:", report["success"])

    print(
        "Total execution time:",
        report["total_execution_seconds"],
        "seconds",
    )

    evaluation = report.get("evaluation")

    if evaluation:

        print(
            "\nVerification checks:",
            f"{evaluation['checks_passed']}/"
            f"{evaluation['total_checks']}",
        )

        for name, passed in evaluation[
            "checks"
        ].items():

            print(
                f" - {name}: "
                f"{'PASS' if passed else 'FAIL'}"
            )

        print(
            "\nDoor accessibility:",
            evaluation[
                "door_accessibility_percentage"
            ],
            "%",
        )

        print(
            "Gap-free geometry:",
            evaluation["gap_free_geometry"],
        )

        print(
            "Internal doors:",
            evaluation["internal_door_count"],
        )

        print(
            "Total doors:",
            evaluation["total_door_count"],
        )

        print("\nArea summary:")

        print(json.dumps(
            evaluation["area_summary"],
            indent=4,
        ))

        if evaluation["warnings"]:

            print("\nWarnings:")

            for warning in evaluation["warnings"]:

                print(" -", warning)

                
    vastu = report.get("vastu", {})

    if vastu.get("enabled"):

        print("\nVastu analysis:")

        print(
            "Status:",
            vastu.get("status"),
        )

        if vastu.get("success"):

            print(
                "Overall compatibility:",
                vastu["overall_score"],
                "/ 100",
            )

            print(
                "Plot facing:",
                vastu["plot_facing"],
            )

            print(
                "Mode:",
                vastu["preferences"]["mode"],
            )

            print("\nVastu generated files:")

            for name, path in vastu["files"].items():

                print(f" - {name}: {path}")

        elif vastu.get("error"):

            print(
                "Analysis warning:",
                vastu["error"],
            )
        

    if report.get("failure_stage"):

        print(
            "\nFailure stage:",
            report["failure_stage"],
        )

    if report.get("error"):

        print("Error:", report["error"])

    if report.get("files"):

        print("\nGenerated files:")

        for extension, path in report["files"].items():

            print(f" {extension.upper()}: {path}")

    print(
        "\nOutput directory:",
        report["output_directory"],
    )

    print(
        "\nEvaluation report saved successfully."
    )


# ============================================================
# 10. INTERACTIVE TERMINAL
# ============================================================


def approve_offline_specification(
    parser_result,
):

    print("\n" + "=" * 65)

    print("OFFLINE SPECIFICATION REVIEW")

    print("=" * 65)

    print(
        "Please verify the extracted rooms, "
        "dimensions, relationships and assumptions."
    )

    print(
        "Some architectural preferences may "
        "not yet be enforced by the solver."
    )

    while True:

        choice = input(

            "\nApprove this specification "
            "and generate the floor plan? (y/n): "

        ).strip().lower()

        if choice in ("y", "yes"):

            return True

        if choice in ("n", "no"):

            return False

        print("Please enter y or n.")


def main():

    OUTPUT_ROOT.mkdir(

        parents=True,

        exist_ok=True,
    )

    engine = HouseTuneInferenceEngine()

    session_reports = []

    while True:

        print_heading(

            "HOUSEPLAN AI - INTELLIGENT "
            "DYNAMIC TESTING V2"
        )

        print(
            "1. Automatic parsing "
            "(Gemini + offline fallback)"
        )

        print(
            "2. Forced offline "
            "natural-language parsing"
        )

        print(
            "3. Test existing JSON specification"
        )

        print("4. Exit")

        choice = input(

            "\nSelect testing mode: "

        ).strip()

        if choice == "4":

            print(
                "\nTesting session completed."
            )

            break

        if choice not in ("1", "2", "3"):

            print("Invalid choice.")

            continue

        raw_spec = None

        force_offline = (
            choice == "2"
        )

        # -----------------------------------------------
        # NATURAL-LANGUAGE MODES
        # -----------------------------------------------

        if choice in ("1", "2"):

            prompt = input(

                "\nEnter your house requirements:\n"

            ).strip()

        # -----------------------------------------------
        # EXISTING JSON MODE
        # -----------------------------------------------

        else:

            file_path = input(

                "\nEnter JSON specification path:\n"

            ).strip().strip('"')

            try:

                raw_spec = (
                    load_offline_specification(
                        file_path
                    )
                )

            except Exception as error:

                print(
                    "Unable to load JSON:",
                    error,
                )

                continue

            prompt = input(

                "\nEnter matching natural-language "
                "description for HouseTune:\n"

            ).strip()

        if not prompt:

            print("Prompt cannot be empty.")

            continue

        # -----------------------------------------------
        # EXECUTE COMPLETE PIPELINE
        # -----------------------------------------------

        report = run_dynamic_pipeline(

            prompt=prompt,

            engine=engine,

            raw_spec=raw_spec,

            force_offline=force_offline,

            timeout_seconds=(
                DEFAULT_ONLINE_TIMEOUT_SECONDS
            ),

            review_callback=(
                approve_offline_specification
            ),
        )

        # -----------------------------------------------
        # SESSION REPORT
        # -----------------------------------------------

        session_reports.append({

            "prompt": prompt,

            "mode": report["mode"],

            "parser_used": report.get(
                "parser_used"
            ),

            "router": report.get(
                "router"
            ),

            "specification_review": report.get(
                "specification_review"
            ),

            "success": report["success"],

            "status": report["status"],

            "failure_stage": (
                report["failure_stage"]
            ),

            "execution_seconds": (
                report["total_execution_seconds"]
            ),

            "output_directory": (
                report["output_directory"]
            ),
        })

        save_json(

            {
                "total_runs": len(
                    session_reports
                ),

                "successful_runs": sum(

                    r["success"]

                    for r in session_reports
                ),

                "runs": session_reports,
            },

            OUTPUT_ROOT
            / "session_test_report.json",
        )

        input(

            "\nPress Enter to return "
            "to the menu..."
        )


if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print("\nTesting interrupted by user.")


"""
HousePlan AI - Vastu Pipeline Integration Test V1

Compares standard generation against optional
Vastu-aware generation using the same specification.
"""

import json
from copy import deepcopy
from pathlib import Path

from utils.housetune_inference_v1 import (
    HouseTuneInferenceEngine,
)

from utils.test_dynamic_houseplan_pipeline_v2 import (
    run_dynamic_pipeline,
)

from utils.vastu_evaluator_v1 import (
    evaluate_floorplan_vastu,
)


BACKEND = Path(__file__).resolve().parents[1]

REFERENCE_DIRECTORY = (
    BACKEND
    / "generated"
    / "diverse_prompt_tests_v2"
    / "test_20261130_192732_287572"
)

SPECIFICATION_PATH = (
    REFERENCE_DIRECTORY
    / "raw_architectural_spec.json"
)


def load_json(path):

    return json.loads(
        Path(path).read_text(
            encoding="utf-8-sig"
        )
    )


def save_json(data, path):

    Path(path).write_text(
        json.dumps(data, indent=4),
        encoding="utf-8",
    )


def evaluate_geometry(geometry, facing):

    return evaluate_floorplan_vastu(
        {
            "success": True,
            "geometry": geometry,
        },
        plot_facing=facing,
    )


def run_case(
    name,
    engine,
    prompt,
    specification,
    preferences,
):

    print("\n" + "=" * 70)
    print(name.upper())
    print("=" * 70)

    report = run_dynamic_pipeline(
        prompt=prompt,
        engine=engine,
        raw_spec=deepcopy(specification),
        vastu_preferences=preferences,
    )

    if not report["success"]:

        print(
            "Generation failed:",
            report.get("failure_stage"),
        )

        print(
            "Error:",
            report.get("error"),
        )

        return {
            "name": name,
            "success": False,
            "failure_stage": report.get(
                "failure_stage"
            ),
            "error": report.get("error"),
        }

    output_directory = Path(
        report["output_directory"]
    )

    if not output_directory.is_absolute():

        output_directory = (
            BACKEND / output_directory
        )

    stage_files = {
        "hybrid": "hybrid_geometry.json",
        "compact": "compact_geometry.json",
        "accessibility": (
            "accessibility_repaired_geometry.json"
        ),
        "final": "architectural_floorplan.json",
    }

    evaluations = {}

    for stage, filename in stage_files.items():

        data = load_json(
            output_directory / filename
        )

        evaluation = evaluate_geometry(
            data["geometry"],
            "south",
        )

        evaluations[stage] = evaluation

        save_json(
            evaluation,
            output_directory
            / f"vastu_{stage}_evaluation.json",
        )

    result = {
        "name": name,
        "success": True,
        "preferences": preferences,
        "output_directory": str(
            output_directory
        ),
        "architectural_evaluation": (
            report["evaluation"]
        ),
        "vastu_evaluations": evaluations,
    }

    save_json(
        result,
        output_directory
        / "vastu_integration_report.json",
    )

    return result


def main():

    print("=" * 70)
    print("HOUSEPLAN AI - VASTU INTEGRATION TEST")
    print("=" * 70)

    specification = load_json(
        SPECIFICATION_PATH
    )

    # Both cases use the same orientation.
    specification["plot"]["facing"] = "south"

    original_specification = deepcopy(
        specification
    )

    prompt_path = (
        REFERENCE_DIRECTORY
        / "user_prompt.txt"
    )

    prompt = prompt_path.read_text(
        encoding="utf-8"
    )

    engine = HouseTuneInferenceEngine()

    cases = [

        (
            "Standard generation",
            {
                "enabled": False,
            },
        ),

        (
            "Balanced Vastu generation",
            {
                "enabled": True,
                "plot_facing": "south",
                "mode": "balanced",
            },
        ),

    ]

    results = []

    for name, preferences in cases:

        result = run_case(
            name,
            engine,
            prompt,
            specification,
            preferences,
        )

        results.append(result)

    assert (
        specification == original_specification
    ), "Original specification was modified."

    print("\n" + "=" * 70)
    print("INTEGRATION TEST SUMMARY")
    print("=" * 70)

    for result in results:

        print("\nCase:", result["name"])
        print("Success:", result["success"])

        if not result["success"]:

            print(
                "Failure:",
                result.get("error"),
            )

            continue

        architecture = result[
            "architectural_evaluation"
        ]

        print(
            "Architectural checks:",
            architecture["checks_passed"],
            "/",
            architecture["total_checks"],
        )

        print(
            "Door accessibility:",
            architecture[
                "door_accessibility_percentage"
            ],
            "%",
        )

        for stage, evaluation in result[
            "vastu_evaluations"
        ].items():

            print(
                f"{stage.upper()} Vastu evaluation:"
            )

            print(
                json.dumps(
                    evaluation["summary"],
                    indent=4,
                )
            )

        print(
            "Output:",
            result["output_directory"],
        )

    summary_path = (
        BACKEND
        / "generated"
        / "vastu_pipeline_comparison_v1.json"
    )

    save_json(results, summary_path)

    print("\nComparison report:", summary_path)

    assert all(
        result["success"]
        for result in results
    ), "One or more generation cases failed."

    print("\nBoth generation cases completed.")


if __name__ == "__main__":

    main()

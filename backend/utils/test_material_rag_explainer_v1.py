
import argparse
import json

from copy import deepcopy
from pathlib import Path

from utils.material_rag_prompt_v1 import (
    build_material_rag_payload,
    build_material_rag_prompt,
)

from utils.material_rag_explainer_v1 import (
    MaterialRAGExplainer,
)


passed = 0
failed = 0


def check(name, condition):

    global passed, failed

    if condition:

        passed += 1

        print(f"[PASS] {name}")

    else:

        failed += 1

        print(f"[FAIL] {name}")


def material_snapshot(report):

    snapshot = deepcopy(
        report["recommendations"]
    )

    for item in snapshot:

        primary = item.get(
            "primary_recommendation"
        )

        if primary:

            for key in [

                "rag_explanation",

                "rag_explanation_method",

                "rag_claims_verified",

            ]:

                primary.pop(key, None)

    return snapshot


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--report",
        required=True,
    )

    parser.add_argument(
        "--live",
        action="store_true",
    )

    args = parser.parse_args()

    report_path = Path(args.report)

    report = json.loads(

        report_path.read_text(
            encoding="utf-8"
        )

    )

    original = deepcopy(report)

    print("=" * 60)
    print("MATERIAL RAG EXPLANATION TEST")
    print("=" * 60)

    # --------------------------------------------------------
    # 1. PROMPT VERIFICATION
    # --------------------------------------------------------

    payload = build_material_rag_payload(
        report
    )

    prompt = build_material_rag_prompt(
        report
    )

    applications = payload["applications"]

    check(
        "RAG payload generated",
        bool(applications),
    )

    check(
        "All 35 applications included",
        len(applications) == 35,
    )

    check(
        "Retrieved context included",
        all(
            item["retrieved_context"]
            for item in applications
        ),
    )

    check(
        "Material IDs preserved",
        all(
            item["material_id"]
            for item in applications
        ),
    )

    check(
        "Material limitations included",
        all(
            item["limitations"]
            for item in applications
        ),
    )

    check(
        "User preferences preserved",
        payload["preferences"]
        == report["preferences"],
    )

    check(
        "Prompt generated successfully",
        bool(prompt),
    )

    # --------------------------------------------------------
    # 2. MOCK GEMINI RESPONSE
    # --------------------------------------------------------

    def mock_success(prompt):

        explanations = []

        for item in applications:

            explanations.append({

                "requirement_id": item[
                    "requirement_id"
                ],

                "material_id": item[
                    "material_id"
                ],

                "explanation": (
                    f"{item['material_name']} "
                    "matches the selected catalogue "
                    "preferences. Its documented "
                    "limitations should be reviewed "
                    "before installation."
                ),

            })

        return {

            "success": True,

            "response_text": json.dumps({

                "explanations": explanations,

            }),

            "selected_model": "mock-gemini",

            "total_attempts": 1,

        }

    mock_engine = MaterialRAGExplainer(

        request_function=mock_success,

    )

    mock_report = mock_engine.enhance_report(
        report
    )

    check(
        "Mock RAG generation successful",
        mock_report["rag"]["status"]
        == "success",
    )

    check(
        "All 35 explanations generated",
        mock_report["rag"][
            "generated_explanations"
        ] == 35,
    )

    check(
        "Original report remains unchanged",
        report == original,
    )

    check(
        "Original recommendation data preserved",
        material_snapshot(mock_report)
        == material_snapshot(report),
    )

    check(
        "Grouped building explanations synchronized",
        all(

            item["primary_recommendation"].get(
                "rag_explanation"
            )

            for item in mock_report[
                "building_recommendations"
            ]

            if item["success"]

        ),
    )

    # --------------------------------------------------------
    # 3. OFFLINE FALLBACK
    # --------------------------------------------------------

    offline_engine = MaterialRAGExplainer(

        enable_gemini=False,

    )

    offline_report = (
        offline_engine.enhance_report(report)
    )

    check(
        "Offline fallback successful",
        offline_report["rag"]["status"]
        == "deterministic_fallback",
    )

    check(
        "Offline mode makes zero API calls",
        offline_report["rag"]["total_attempts"]
        == 0,
    )

    check(
        "Offline recommendations preserved",
        material_snapshot(offline_report)
        == material_snapshot(report),
    )

    # --------------------------------------------------------
    # 4. API FAILURE
    # --------------------------------------------------------

    def mock_failure(prompt):

        return {

            "success": False,

            "error": "rate_limit",

            "total_attempts": 1,

        }

    failure_engine = MaterialRAGExplainer(

        request_function=mock_failure,

    )

    failure_report = (
        failure_engine.enhance_report(report)
    )

    check(
        "API failure handled safely",
        failure_report["rag"]["status"]
        == "deterministic_fallback",
    )

    check(
        "Failure reason preserved",
        failure_report["rag"]["fallback_reason"]
        == "rate_limit",
    )

    # --------------------------------------------------------
    # 5. INVALID RESPONSE VERIFICATION
    # --------------------------------------------------------

    def mock_invalid_json(prompt):

        return {

            "success": True,

            "response_text": "Invalid JSON",

            "total_attempts": 1,

        }

    invalid_report = MaterialRAGExplainer(

        request_function=mock_invalid_json,

    ).enhance_report(report)

    check(
        "Invalid JSON handled safely",
        invalid_report["rag"]["status"]
        == "deterministic_fallback",
    )

    def mock_wrong_material(prompt):

        result = mock_success(prompt)

        data = json.loads(
            result["response_text"]
        )

        data["explanations"][0][
            "material_id"
        ] = "invented_material"

        result["response_text"] = (
            json.dumps(data)
        )

        return result

    wrong_material_report = (
        MaterialRAGExplainer(

            request_function=mock_wrong_material,

        ).enhance_report(report)
    )

    check(
        "Changed material ID rejected",
        wrong_material_report["rag"]["status"]
        == "deterministic_fallback",
    )

    def mock_incomplete(prompt):

        result = mock_success(prompt)

        data = json.loads(
            result["response_text"]
        )

        data["explanations"].pop()

        result["response_text"] = (
            json.dumps(data)
        )

        return result

    incomplete_report = MaterialRAGExplainer(

        request_function=mock_incomplete,

    ).enhance_report(report)

    check(
        "Incomplete response rejected",
        incomplete_report["rag"]["status"]
        == "deterministic_fallback",
    )

    def mock_duplicate(prompt):

        result = mock_success(prompt)

        data = json.loads(
            result["response_text"]
        )

        data["explanations"].append(

            data["explanations"][0]

        )

        result["response_text"] = (
            json.dumps(data)
        )

        return result

    duplicate_report = MaterialRAGExplainer(

        request_function=mock_duplicate,

    ).enhance_report(report)

    check(
        "Duplicate requirement rejected",
        duplicate_report["rag"]["status"]
        == "deterministic_fallback",
    )

    check(
        "Engineering verification not overstated",
        mock_report["rag"][
            "engineering_verified"
        ] is False,
    )

    # --------------------------------------------------------
    # 6. OPTIONAL LIVE GEMINI TEST
    # --------------------------------------------------------

    if args.live:

        print("\n" + "=" * 60)
        print("LIVE GEMINI RAG GENERATION")
        print("=" * 60)

        engine = MaterialRAGExplainer()

        final_report = engine.enhance_report(
            report
        )

        print(
            json.dumps(
                final_report["rag"],
                indent=2,
            )
        )

        check(
            "Live material selections preserved",
            material_snapshot(final_report)
            == material_snapshot(report),
        )

        check(
            "Live Gemini generation successful",
            final_report["rag"]["gemini_used"],
        )

        filename = "live_material_rag_report.json"

    else:

        final_report = mock_report

        filename = "mock_material_rag_report.json"

    # --------------------------------------------------------
    # 7. SAVE REPORT
    # --------------------------------------------------------

    output_path = (
        report_path.parent / filename
    )

    output_path.write_text(

        json.dumps(
            final_report,
            indent=4,
            ensure_ascii=False,
        ),

        encoding="utf-8",

    )

    # --------------------------------------------------------
    # 8. SAMPLE EXPLANATIONS
    # --------------------------------------------------------

    print("\nSAMPLE EXPLANATIONS")

    for item in final_report[
        "recommendations"
    ][:4]:

        primary = item[
            "primary_recommendation"
        ]

        if primary is None:
            continue

        print("\n", item["requirement_id"])

        print("Material:", primary["name"])

        print(

            "Explanation:",

            primary.get(

                "rag_explanation",

                primary["explanation"],

            ),

        )

    print("\nSaved:", output_path)

    print("\n" + "=" * 60)
    print("FINAL TEST SUMMARY")
    print("=" * 60)

    print("Passed:", passed)
    print("Failed:", failed)
    print("Total:", passed + failed)

    if failed:

        raise SystemExit(1)


if __name__ == "__main__":

    main()

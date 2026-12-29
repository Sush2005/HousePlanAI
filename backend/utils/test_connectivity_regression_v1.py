
"""
Complete Connectivity Regression Suite
======================================

Stage 4 - Milestone 6 - Step 6.10.7
"""

import json
import re
import sys
import subprocess

from pathlib import Path
from time import perf_counter


# ============================================================
# 1. REGRESSION CONFIGURATION
# ============================================================

BACKEND_DIRECTORY = Path(__file__).resolve().parents[1]

UTILS_DIRECTORY = BACKEND_DIRECTORY / "utils"

REPORT_DIRECTORY = BACKEND_DIRECTORY / "generated"

MODULE_TIMEOUT_SECONDS = 300


# ============================================================
# 2. REGRESSION GROUPS
# ============================================================

REGRESSION_GROUPS = {

    "Previous geometry and directional regression": [

        "test_directional_regression_v1",
    ],

    "Connectivity preparation": [

        "test_connectivity_preparation_v1",
    ],

    "Shared boundary geometry": [

        "test_shared_boundary_geometry_v1",
    ],

    "Reified contact constraints": [

        "test_reified_contact_constraints_v1",
    ],

    "Adjacency and direct access": [

        "test_adjacency_constraints_v1",

        "test_direct_access_constraints_v1",
    ],

    "Attachment constraints": [

        "test_attachment_constraints_v1",
    ],

    "Indoor-outdoor connectivity": [

        "test_spatial_connectivity_classification_v1",

        "test_perimeter_contact_verification_v1",

        "test_combined_spatial_connectivity_v1",
    ],

    "Independent connectivity verification": [

        "test_individual_connectivity_verification_v1",

        "test_mandatory_connectivity_verification_v1",

        "test_soft_connectivity_evaluation_v1",

        "test_connectivity_constraint_coverage_v1",

        "test_combined_connectivity_verification_v1",

        "test_independent_connectivity_verification_v1",
    ],

    "Model integration and safe execution": [

        "test_connectivity_model_builder_v1",

        "test_connectivity_model_statistics_v1",

        "test_connectivity_solver_execution_v1",

        "test_connectivity_structured_result_v1",

        "test_safe_connectivity_execution_v1",

        "test_connectivity_end_to_end_v1",
    ],

    "Diverse configurations and scalability": [

        "test_diverse_connectivity_configurations_v1",

        "test_directional_connectivity_combinations_v1",

        "test_impossible_connectivity_v1",

        "test_connectivity_scalability_v1",
    ],
}


# ============================================================
# 3. DISCOVER ADDITIONAL CONNECTIVITY TEST MODULES
# ============================================================

def discover_additional_modules():

    registered = {

        module

        for modules in REGRESSION_GROUPS.values()

        for module in modules
    }

    additional = []

    keywords = (

        "connectivity",

        "attachment",

        "garden",

        "outdoor",

        "shared_boundary",

        "reified_contact",

        "adjacency",

        "direct_access",

        "perimeter_contact",
    )

    for path in sorted(
        UTILS_DIRECTORY.glob("test_*_v1.py")
    ):

        name = path.stem

        if name == Path(__file__).stem:

            continue

        if name in registered:

            continue

        if "regression" in name:

            continue

        if any(
            keyword in name
            for keyword in keywords
        ):

            additional.append(name)

    return additional


# ============================================================
# 4. EXTRACT ASSERTION COUNTS
# ============================================================

def extract_test_count(output):

    matches = re.findall(

        r"Tests passed:\s*(\d+)",

        output,

        flags=re.IGNORECASE,
    )

    if matches:

        return int(matches[-1])

    matches = re.findall(

        r'"tests_passed"\s*:\s*(\d+)',

        output,
    )

    if matches:

        return int(matches[-1])

    return None


# ============================================================
# 5. EXECUTE INDIVIDUAL MODULE
# ============================================================

def execute_test_module(module):

    module_path = (

        UTILS_DIRECTORY / f"{module}.py"
    )

    if not module_path.exists():

        return {

            "module": module,

            "status": "MISSING",

            "success": False,

            "tests_passed": None,

            "duration_seconds": 0,

            "error": "Test module does not exist.",
        }

    start = perf_counter()

    try:

        completed = subprocess.run(

            [
                sys.executable,
                "-m",
                f"utils.{module}",
            ],

            cwd=str(BACKEND_DIRECTORY),

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="replace",

            timeout=MODULE_TIMEOUT_SECONDS,
        )

        duration = perf_counter() - start

        output = completed.stdout

        success = completed.returncode == 0

        return {

            "module": module,

            "status": (
                "PASS" if success else "FAIL"
            ),

            "success": success,

            "return_code": completed.returncode,

            "tests_passed": extract_test_count(output),

            "duration_seconds": round(duration, 6),

            "stdout": output,

            "stderr": completed.stderr,
        }

    except subprocess.TimeoutExpired:

        return {

            "module": module,

            "status": "TIMEOUT",

            "success": False,

            "tests_passed": None,

            "duration_seconds": round(
                perf_counter() - start, 6
            ),

            "error": (
                f"Module exceeded "
                f"{MODULE_TIMEOUT_SECONDS} seconds."
            ),
        }

    except Exception as error:

        return {

            "module": module,

            "status": "EXECUTION_ERROR",

            "success": False,

            "tests_passed": None,

            "duration_seconds": round(
                perf_counter() - start, 6
            ),

            "error": str(error),
        }


# ============================================================
# 6. EXECUTE REGRESSION GROUP
# ============================================================

def execute_regression_group(group_name, modules):

    print(f"\n--- {group_name} ---")

    module_reports = []

    for module in modules:

        print(
            f"Running {module} ...",
            flush=True,
        )

        report = execute_test_module(module)

        module_reports.append(report)

        print(

            f"{report['status']} | "

            f"Assertions: {report['tests_passed']} | "

            f"Time: {report['duration_seconds']:.3f}s",

            flush=True,
        )

        if not report["success"]:

            print(report.get("error", ""))

            print(
                report.get("stdout", "")[-3000:]
            )

            print(
                report.get("stderr", "")[-3000:]
            )

    passed_modules = sum(

        report["success"]

        for report in module_reports
    )

    return {

        "group": group_name,

        "success": (
            passed_modules == len(modules)
        ),

        "total_modules": len(modules),

        "passed_modules": passed_modules,

        "failed_modules": (
            len(modules) - passed_modules
        ),

        "duration_seconds": sum(

            report["duration_seconds"]

            for report in module_reports
        ),

        "modules": module_reports,
    }


# ============================================================
# 7. COMPLETE REGRESSION EXECUTION
# ============================================================

def main():

    print(
        "\n===== COMPLETE CONNECTIVITY REGRESSION ====="
    )

    start = perf_counter()

    groups = {

        name: list(modules)

        for name, modules in REGRESSION_GROUPS.items()
    }

    additional = discover_additional_modules()

    if additional:

        groups["Additional discovered tests"] = additional

    print("\nDiscovered additional modules:")

    print(json.dumps(additional, indent=4))

    group_reports = []

    for group_name, modules in groups.items():

        report = execute_regression_group(

            group_name,

            modules,
        )

        group_reports.append(report)

    # ========================================================
    # 8. AGGREGATE RESULTS
    # ========================================================

    all_modules = [

        module

        for group in group_reports

        for module in group["modules"]
    ]

    connectivity_modules = [

        module

        for module in all_modules

        if module["module"]
        != "test_directional_regression_v1"
    ]

    passed_groups = sum(

        group["success"]

        for group in group_reports
    )

    passed_modules = sum(

        module["success"]

        for module in all_modules
    )

    failed_modules = [

        module["module"]

        for module in all_modules

        if not module["success"]
    ]

    missing_modules = [

        module["module"]

        for module in all_modules

        if module["status"] == "MISSING"
    ]

    timed_out_modules = [

        module["module"]

        for module in all_modules

        if module["status"] == "TIMEOUT"
    ]

    connectivity_assertions = sum(

        module["tests_passed"] or 0

        for module in connectivity_modules

        if module["success"]
    )

    uncounted_modules = [

        module["module"]

        for module in connectivity_modules

        if module["success"]

        and module["tests_passed"] is None
    ]

    directional_regression_passed = any(

        module["module"]
        == "test_directional_regression_v1"

        and module["success"]

        for module in all_modules
    )

    success = (

        passed_groups == len(group_reports)

        and passed_modules == len(all_modules)

        and directional_regression_passed

        and not missing_modules

        and not timed_out_modules
    )

    # ========================================================
    # 9. GENERATE CONSOLIDATED REPORT
    # ========================================================

    summary = {

        "version": "1.0",

        "stage": "complete_connectivity_regression",

        "success": success,

        "total_groups": len(group_reports),

        "passed_groups": passed_groups,

        "total_direct_modules": len(all_modules),

        "passed_direct_modules": passed_modules,

        "connectivity_modules": len(
            connectivity_modules
        ),

        "connectivity_assertions_reported":
            connectivity_assertions,

        "directional_regression_passed":
            directional_regression_passed,

        "additional_discovered_modules":
            additional,

        "failed_modules": failed_modules,

        "missing_modules": missing_modules,

        "timed_out_modules": timed_out_modules,

        "uncounted_modules": uncounted_modules,

        "total_duration_seconds": round(

            perf_counter() - start,

            6,
        ),

        "doors_implemented": False,

        "circulation_verified": False,

        "advanced_spatial_constraints_implemented":
            False,

        "soft_optimization_implemented": False,

        "group_reports": group_reports,
    }

    REPORT_DIRECTORY.mkdir(

        parents=True,

        exist_ok=True,
    )

    report_path = (

        REPORT_DIRECTORY

        / "connectivity_regression_report_v1.json"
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

    # ========================================================
    # 10. PRINT COMPACT SUMMARY
    # ========================================================

    compact_summary = {

        key: value

        for key, value in summary.items()

        if key != "group_reports"
    }

    print("\n===== REGRESSION GROUP RESULTS =====")

    for group in group_reports:

        status = (
            "PASS" if group["success"] else "FAIL"
        )

        print(

            f"{group['group']}: "

            f"{group['passed_modules']}/"

            f"{group['total_modules']} - "

            f"{status}"
        )

    print("\n===== CONNECTIVITY REGRESSION SUMMARY =====")

    print(json.dumps(compact_summary, indent=4))

    print("\nReport saved to:", report_path)

    if not success:

        print("\nConnectivity regression failed.")

        raise SystemExit(1)

    print(
        "\nAll connectivity regression tests passed!"
    )


if __name__ == "__main__":

    main()

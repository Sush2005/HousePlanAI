
import sys
import subprocess
import time
import json

from pathlib import Path
from datetime import datetime, timezone


# ==========================================
# 1. Regression configuration
# ==========================================

REGRESSION_VERSION = "1.0"

BACKEND_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = BACKEND_DIR / "generated"

REPORT_PATH = (
    REPORT_DIR
    / "fundamental_regression_report_v1.json"
)

MODULE_TIMEOUT_SECONDS = 300


# ==========================================
# 2. Test module groups
# ==========================================

TEST_GROUPS = {

    "Milestone 1 - OR-Tools fundamentals": [

        "test_cp_sat_basics",
        "test_cp_sat_multiple_rooms",
        "test_cp_sat_dynamic_rooms",
    ],

    "Milestone 2 - Solver input preparation": [

        "test_solver_input_preparation_v1",
        "test_diverse_solver_inputs_v1",
    ],

    "Milestone 3 - Geometry variables": [

        "test_cp_sat_model_foundation_v1",
        "test_room_geometry_variables_v1",
        "test_derived_geometry_variables_v1",
        "test_room_interval_variables_v1",
        "test_geometry_model_integration_v1",
    ],

    "Milestone 4 - Boundaries and areas": [

        "test_plot_boundary_constraints_v1",
        "test_mandatory_area_constraints_v1",
    ],

    "Milestone 4 - Practical dimensions": [

        "test_practical_dimension_constraints_v1",
        "test_practical_dimension_verification_v1",
        "test_diverse_practical_dimensions_v1",
    ],

    "Milestone 4 - Global non-overlap": [

        "test_global_non_overlap_v1",
        "test_non_overlap_verification_v1",
        "test_spatial_feasibility_v1",
        "test_diverse_non_overlap_v1",
    ],

    "Milestone 4 - Spatial separation": [

        "test_spatial_zone_classification_v1",
        "test_building_footprint_variables_v1",
        "test_indoor_containment_constraints_v1",
        "test_outdoor_exclusion_constraints_v1",
        "test_spatial_separation_verification_v1",
        "test_diverse_spatial_separation_v1",
    ],

    "Milestone 4 - Fundamental integration": [

        "test_fundamental_model_builder_v1",
        "test_fundamental_geometry_verification_v1",
        "test_fundamental_solver_execution_v1",
        "test_safe_solver_execution_v1",
        "test_negative_geometry_v1",
        "test_valid_geometry_edge_cases_v1",
    ],
}


# ==========================================
# 3. Validate regression configuration
# ==========================================

def validate_regression_configuration():

    modules = [

        module

        for group_modules in TEST_GROUPS.values()

        for module in group_modules
    ]

    if len(modules) != len(set(modules)):

        raise ValueError(
            "Duplicate test modules detected."
        )

    return modules


# ==========================================
# 4. Execute an individual test module
# ==========================================

def execute_test_module(module_name):

    module_path = (
        BACKEND_DIR
        / "utils"
        / f"{module_name}.py"
    )

    start_time = time.perf_counter()

    result = {
        "module": module_name,
        "status": None,
        "success": False,
        "return_code": None,
        "execution_time_seconds": 0.0,
        "stdout": "",
        "stderr": "",
    }

    # Check whether the test file exists.

    if not module_path.is_file():

        result["status"] = "MISSING"

        result["stderr"] = (
            f"Test file not found: {module_path}"
        )

        return result

    # Execute in a separate Python process.

    try:

        process = subprocess.run(

            [
                sys.executable,
                "-m",
                f"utils.{module_name}",
            ],

            cwd=BACKEND_DIR,

            capture_output=True,

            text=True,

            encoding="utf-8",

            errors="replace",

            timeout=MODULE_TIMEOUT_SECONDS,

            check=False,
        )

        result["return_code"] = (
            process.returncode
        )

        result["stdout"] = process.stdout

        result["stderr"] = process.stderr

        result["success"] = (
            process.returncode == 0
        )

        result["status"] = (
            "PASS"
            if result["success"]
            else "FAIL"
        )

    except subprocess.TimeoutExpired as error:

        result["status"] = "TIMEOUT"

        result["stderr"] = (
            f"Module exceeded "
            f"{MODULE_TIMEOUT_SECONDS} seconds."
        )

        for key, value in (
            ("stdout", error.stdout),
            ("stderr", error.stderr),
        ):

            if isinstance(value, bytes):

                value = value.decode(
                    "utf-8",
                    errors="replace",
                )

            if value:

                result[key] += value

    except Exception as error:

        result["status"] = "ERROR"

        result["stderr"] = (
            f"{type(error).__name__}: {error}"
        )

    result["execution_time_seconds"] = (
        time.perf_counter() - start_time
    )

    return result


# ==========================================
# 5. Print individual test results
# ==========================================

def print_module_result(result):

    print(
        f"  {result['module']} | "
        f"{result['status']} | "
        f"{result['execution_time_seconds']:.3f}s"
    )

    if not result["success"]:

        print("\n  --- Failure details ---")

        if result["stdout"]:

            print(result["stdout"])

        if result["stderr"]:

            print(result["stderr"])

        print("  -----------------------\n")


# ==========================================
# 6. Generate group summary
# ==========================================

def create_group_summary(group_name, results):

    passed = sum(
        result["success"]
        for result in results
    )

    total = len(results)

    return {

        "group": group_name,

        "total_modules": total,

        "passed_modules": passed,

        "failed_modules": total - passed,

        "success": passed == total,

        "execution_time_seconds": sum(
            result["execution_time_seconds"]
            for result in results
        ),

        "results": results,
    }


# ==========================================
# 7. Execute complete regression suite
# ==========================================

def run_fundamental_regression():

    modules = (
        validate_regression_configuration()
    )

    print(
        "\n===== FUNDAMENTAL REGRESSION "
        "TEST SUITE ====="
    )

    print("Python interpreter:", sys.executable)

    print("Backend directory:", BACKEND_DIR)

    print("Total test groups:", len(TEST_GROUPS))

    print("Total test modules:", len(modules))

    start_time = time.perf_counter()

    group_summaries = []

    all_results = []

    for group_name, group_modules in (
        TEST_GROUPS.items()
    ):

        print(f"\n--- {group_name} ---")

        group_results = []

        for module_name in group_modules:

            result = execute_test_module(
                module_name
            )

            group_results.append(result)

            all_results.append(result)

            print_module_result(result)

        summary = create_group_summary(
            group_name,
            group_results,
        )

        group_summaries.append(summary)

        print(
            f"Group result: "
            f"{summary['passed_modules']}/"
            f"{summary['total_modules']} passed"
        )

    # Calculate overall statistics.

    total_modules = len(all_results)

    passed_modules = sum(
        result["success"]
        for result in all_results
    )

    failed_modules = [
        result["module"]

        for result in all_results

        if not result["success"]
    ]

    missing_modules = [
        result["module"]

        for result in all_results

        if result["status"] == "MISSING"
    ]

    timed_out_modules = [
        result["module"]

        for result in all_results

        if result["status"] == "TIMEOUT"
    ]

    passed_groups = sum(
        group["success"]
        for group in group_summaries
    )

    return {

        "version": REGRESSION_VERSION,

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "stage": "dynamic_spatial_constraint_solver",

        "milestone": "fundamental_geometry",

        "success": (
            passed_modules == total_modules
        ),

        "python_interpreter": sys.executable,

        "total_groups": len(group_summaries),

        "passed_groups": passed_groups,

        "total_modules": total_modules,

        "passed_modules": passed_modules,

        "failed_module_count": len(
            failed_modules
        ),

        "failed_modules": failed_modules,

        "missing_modules": missing_modules,

        "timed_out_modules": timed_out_modules,

        "pass_percentage": (
            100.0 * passed_modules / total_modules
            if total_modules
            else 0.0
        ),

        "total_execution_time_seconds": (
            time.perf_counter() - start_time
        ),

        "groups": group_summaries,
    }


# ==========================================
# 8. Save regression report
# ==========================================

def save_regression_report(report):

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with REPORT_PATH.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    return REPORT_PATH


# ==========================================
# 9. Print final regression summary
# ==========================================

def print_regression_summary(report):

    print(
        "\n===== FINAL REGRESSION SUMMARY ====="
    )

    for key in (

        "success",
        "total_groups",
        "passed_groups",
        "total_modules",
        "passed_modules",
        "failed_module_count",
        "failed_modules",
        "missing_modules",
        "timed_out_modules",
        "pass_percentage",
        "total_execution_time_seconds",

    ):

        value = report[key]

        if isinstance(value, float):

            value = round(value, 4)

        print(f"{key}: {value}")

    print("\n===== GROUP SUMMARY =====")

    for group in report["groups"]:

        print(
            f"{group['group']}: "
            f"{group['passed_modules']}/"
            f"{group['total_modules']}"
        )

    print("\nReport saved to:", REPORT_PATH)

    if report["success"]:

        print(
            "\nAll fundamental regression "
            "test modules passed!"
        )

        print(
            "Milestone 4 regression checks "
            "completed successfully."
        )

    else:

        print(
            "\nRegression testing detected "
            "one or more failures."
        )


# ==========================================
# 10. Main entry point
# ==========================================

def main():

    report = run_fundamental_regression()

    save_regression_report(report)

    print_regression_summary(report)

    return 0 if report["success"] else 1


if __name__ == "__main__":

    sys.exit(main())

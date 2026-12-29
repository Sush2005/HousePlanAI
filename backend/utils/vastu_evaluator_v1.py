
import json

from pathlib import Path

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
)

from utils.vastu_direction_mapper_v1 import (
    map_all_room_directions,
    normalize_plot_facing,
    validate_rectangle,
)

from utils.vastu_rule_engine_v1 import (
    evaluate_room_vastu,
    get_compliance_level,
)


EVALUATOR_VERSION = "1.0"


# ---------------------------------------------------------
# Load generated floor plan
# ---------------------------------------------------------

def load_vastu_floorplan(floorplan):

    if isinstance(floorplan, dict):

        data = floorplan

    else:

        path = Path(floorplan)

        if not path.is_file():

            raise FileNotFoundError(
                f"Floor plan not found: {path}"
            )

        with path.open(
            "r",
            encoding="utf-8-sig",
        ) as file:

            data = json.load(file)

    if data.get("success") is not True:

        raise ValueError(
            "A successful architectural floor plan "
            "is required."
        )

    geometry = data.get("geometry")

    if not isinstance(geometry, dict):

        raise ValueError(
            "Floor plan is missing geometry."
        )

    return data


# ---------------------------------------------------------
# Extract plot rectangle
# ---------------------------------------------------------

def extract_plot_reference(plot):

    if "geometry_inches" in plot:

        return validate_rectangle(
            plot["geometry_inches"]
        )

    if (
        "width_inches" in plot
        and "length_inches" in plot
    ):

        return validate_rectangle({

            "x": plot.get("x_inches", 0),

            "y": plot.get("y_inches", 0),

            "width": plot["width_inches"],

            "length": plot["length_inches"],

        })

    if (
        "width_ft" in plot
        and "length_ft" in plot
    ):

        return validate_rectangle({

            "x": 0,

            "y": 0,

            "width": plot["width_ft"] * 12,

            "length": plot["length_ft"] * 12,

        })

    if "geometry_feet" in plot:

        rect = plot["geometry_feet"]

        return validate_rectangle({

            "x": rect.get("x", 0) * 12,

            "y": rect.get("y", 0) * 12,

            "width": rect["width"] * 12,

            "length": rect["length"] * 12,

        })

    raise ValueError(
        "Unsupported plot geometry format. "
        f"Available fields: {list(plot.keys())}"
    )


# ---------------------------------------------------------
# Extract building footprint
# ---------------------------------------------------------


def extract_building_reference(building):

    if not isinstance(building, dict):

        raise ValueError(
            "Building footprint must be a dictionary."
        )

    # Format 1: Nested geometry in inches

    if "geometry_inches" in building:

        return validate_rectangle(
            building["geometry_inches"]
        )

    # Format 2: Existing HousePlan AI solver format

    if all(
        key in building
        for key in ["x", "y", "width", "length"]
    ):

        return validate_rectangle({

            "x": building["x"],

            "y": building["y"],

            "width": building["width"],

            "length": building["length"],

        })

    # Format 3: Explicit inch-based fields

    if all(
        key in building
        for key in [
            "x_inches",
            "y_inches",
            "width_inches",
            "length_inches",
        ]
    ):

        return validate_rectangle({

            "x": building["x_inches"],

            "y": building["y_inches"],

            "width": building["width_inches"],

            "length": building["length_inches"],

        })

    # Format 4: Nested geometry in feet

    if "geometry_feet" in building:

        rect = validate_rectangle(
            building["geometry_feet"]
        )

        return validate_rectangle({

            key: value * 12

            for key, value in rect.items()

        })

    # Format 5: Explicit feet-based fields

    if all(
        key in building
        for key in [
            "x_ft",
            "y_ft",
            "width_ft",
            "length_ft",
        ]
    ):

        return validate_rectangle({

            "x": building["x_ft"] * 12,

            "y": building["y_ft"] * 12,

            "width": building["width_ft"] * 12,

            "length": building["length_ft"] * 12,

        })

    raise ValueError(
        "Unsupported building footprint format. "
        f"Available fields: {list(building.keys())}"
    )



# ---------------------------------------------------------
# Resolve plot facing
# ---------------------------------------------------------

def resolve_plot_facing(
    plot,
    plot_facing=None,
):

    stored_facing = plot.get("facing")

    if isinstance(stored_facing, str):

        stored_facing = (
            stored_facing.strip().lower()
        )

    valid_facings = {
        "north", "east", "south", "west"
    }

    if plot_facing is not None:

        requested_facing = (
            normalize_plot_facing(plot_facing)
        )

        if (

            stored_facing in valid_facings

            and stored_facing != requested_facing

        ):

            raise ValueError(
                "Requested plot facing conflicts with "
                "the stored floor plan orientation."
            )

        return requested_facing

    if stored_facing not in valid_facings:

        raise ValueError(
            "Plot facing is unknown. "
            "Explicitly provide north, east, "
            "south or west."
        )

    return stored_facing


# ---------------------------------------------------------
# Aggregate room evaluations
# ---------------------------------------------------------

def aggregate_vastu_results(results):

    evaluated = [

        result

        for result in results

        if result["applicable"]

    ]

    skipped = [

        result

        for result in results

        if not result["applicable"]

    ]

    total_weight = sum(

        result["maximum_weighted_points"]

        for result in evaluated

    )

    obtained_weight = sum(

        result["weighted_points"]

        for result in evaluated

    )

    if total_weight > 0:

        overall_score = round(

            obtained_weight
            / total_weight
            * 100,

            2,

        )

        overall_score = max(
            0.0, min(100.0, overall_score)
        )

        level = get_compliance_level(
            overall_score
        )

    else:

        overall_score = None

        level = "not_evaluated"

    improvements = [

        result

        for result in evaluated

        if result["needs_improvement"]

    ]

    return {

        "overall_score": overall_score,

        "compliance_level": level,

        "obtained_weighted_points": round(
            obtained_weight, 4
        ),

        "maximum_weighted_points": total_weight,

        "total_rooms": len(results),

        "evaluated_rooms": len(evaluated),

        "unevaluated_rooms": len(skipped),

        "rooms_needing_improvement": (
            len(improvements)
        ),

        "rooms_without_improvement_flags": (
            len(evaluated) - len(improvements)
        ),

        "rooms_with_discouraged_coverage": sum(

            result["coverage_breakdown"][
                "discouraged"
            ] > 0

            for result in evaluated

        ),

        "evaluation_coverage_percentage": (

            round(
                len(evaluated) / len(results) * 100,
                2,
            )

            if results else 0.0

        ),

    }


# ---------------------------------------------------------
# Prioritize improvement suggestions
# ---------------------------------------------------------

def build_improvement_suggestions(results):

    improvements = []

    for result in results:

        if not result["applicable"]:
            continue

        if not result["needs_improvement"]:
            continue

        lost_points = (

            result["maximum_weighted_points"]

            - result["weighted_points"]

        )

        improvements.append({

            "room_id": result["room_id"],

            "room_type": result["room_type"],

            "current_direction": (
                result["dominant_direction"]
            ),

            "preferred_directions": (
                result["preferred_directions"]
            ),

            "score": result["score"],

            "potential_weighted_point_gain": round(
                lost_points, 4
            ),

            "suggestions": result["suggestions"],

            "requires_geometry_revalidation": True,

        })

    improvements.sort(

        key=lambda item: (

            -item["potential_weighted_point_gain"],

            item["room_id"],

        )

    )

    return improvements


# ---------------------------------------------------------
# Evaluate geometry directly
# ---------------------------------------------------------

def evaluate_vastu_geometry(
    rooms,
    plot_reference,
    building_reference,
    plot_facing,
    knowledge_base=None,
):

    if knowledge_base is None:

        knowledge_base = (
            load_vastu_knowledge_base()
        )

    mapping = map_all_room_directions(

        rooms=rooms,

        plot_reference=plot_reference,

        building_reference=building_reference,

        plot_facing=plot_facing,

    )

    results = [

        evaluate_room_vastu(
            room_mapping,
            knowledge_base,
        )

        for room_mapping in mapping["rooms"]

    ]

    summary = aggregate_vastu_results(
        results
    )

    improvements = (
        build_improvement_suggestions(results)
    )

    warnings = [

        "Vastu scores represent matching against "
        "configured traditional guidelines.",

        "Rule weights and compatibility factors "
        "are application-defined heuristics.",

        "Entrance placement and central open-space "
        "rules are not evaluated in this version.",

        "Improvement suggestions do not guarantee "
        "that a feasible revised layout exists.",

        "Structural safety, accessibility and "
        "building regulations take priority.",

    ]

    if not knowledge_base["sources_verified"]:

        warnings.append(
            "Knowledge base sources have not "
            "been independently verified."
        )

    if summary["unevaluated_rooms"] > 0:

        warnings.append(
            "Some rooms have no applicable Vastu "
            "rule and were excluded from scoring."
        )

    return {

        "version": EVALUATOR_VERSION,

        "success": (
            summary["evaluated_rooms"] > 0
        ),

        "status": (

            "success"

            if summary["evaluated_rooms"] > 0

            else "no_applicable_rules"

        ),

        "plot_facing": mapping["plot_facing"],

        "compass": mapping["compass"],

        "summary": summary,

        "room_evaluations": results,

        "improvement_suggestions": improvements,

        "direction_mapping": mapping,

        "evaluation_method": (
            "area_weighted_directional_rules"
        ),

        "reference_frames": {

            "indoor_rooms": "building_footprint",

            "outdoor_spaces": "plot_boundary",

        },

        "knowledge_base_version": (
            knowledge_base["version"]
        ),

        "traditional_guidelines": True,

        "scientifically_validated": False,

        "sources_verified": (
            knowledge_base["sources_verified"]
        ),

        "engineering_verified": False,

        "construction_ready": False,

        "entrance_evaluated": False,

        "central_space_evaluated": False,

        "warnings": warnings,

    }


# ---------------------------------------------------------
# Evaluate generated architectural floor plan
# ---------------------------------------------------------

def evaluate_floorplan_vastu(
    floorplan,
    plot_facing=None,
):

    data = load_vastu_floorplan(
        floorplan
    )

    geometry = data["geometry"]

    plot = geometry["plot"]

    building = geometry[
        "building_footprint"
    ]

    rooms = geometry["rooms"]

    if not rooms:

        raise ValueError(
            "Floor plan contains no rooms."
        )

    facing = resolve_plot_facing(

        plot,

        plot_facing,

    )

    report = evaluate_vastu_geometry(

        rooms=rooms,

        plot_reference=extract_plot_reference(
            plot
        ),

        building_reference=extract_building_reference(
            building
        ),

        plot_facing=facing,

    )

    report["house_type"] = geometry.get(
        "house_type",
        data.get("house_type"),
    )

    report["orientation_source"] = (

        "user_confirmed"

        if plot_facing is not None

        else "floorplan_metadata"

    )

    return report


# ---------------------------------------------------------
# Save evaluation report
# ---------------------------------------------------------

def save_vastu_report(
    report,
    output_path,
):

    path = Path(output_path)

    path.parent.mkdir(

        parents=True,

        exist_ok=True,

    )

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(

            report,

            file,

            indent=4,

            ensure_ascii=False,

            allow_nan=False,

        )

    return path

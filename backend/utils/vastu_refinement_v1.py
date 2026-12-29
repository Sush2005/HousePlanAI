
"""
HousePlan AI - Vastu-Aware Refinement V1

Optional directional optimization and independent
candidate evaluation during geometry refinement.
"""

from utils.vastu_evaluator_v1 import (
    evaluate_floorplan_vastu,
)

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_vastu_rule_by_id,
)


REFINEMENT_VERSION = "1.0"


# Experimental optimization preferences.
# These are not architectural standards.

VASTU_REFINEMENT_SETTINGS = {

    "flexible": {
        "gap_tradeoff_percentage": 1,
        "maximum_score_loss": 10.0,
    },

    "balanced": {
        "gap_tradeoff_percentage": 3,
        "maximum_score_loss": 3.0,
    },

    "strict": {
        "gap_tradeoff_percentage": 5,
        "maximum_score_loss": 0.0,
    },
}


# =========================================================
# 1. CHECK OPTIONAL ACTIVATION
# =========================================================

def is_vastu_enabled(context):

    return bool(
        context.get("vastu_initialized", False)
        and context.get(
            "vastu_preferences", {}
        ).get("enabled", False)
    )


def get_refinement_settings(context):

    if not is_vastu_enabled(context):
        return None

    mode = context["vastu_preferences"]["mode"]

    return VASTU_REFINEMENT_SETTINGS[mode].copy()


# =========================================================
# 2. REUSE EXISTING DIRECTIONAL PENALTIES
# =========================================================

def get_vastu_penalty_expression(context):

    if not is_vastu_enabled(context):

        return {
            "expression": 0,
            "maximum_penalty": 0,
            "room_count": 0,
        }

    knowledge_base = load_vastu_knowledge_base()

    terms = []

    maximum_penalty = 0

    for record in context["vastu_records"]:

        rule = get_vastu_rule_by_id(
            knowledge_base,
            record["rule_id"],
        )

        if rule is None:

            raise ValueError(
                "Unknown Vastu rule: "
                + record["rule_id"]
            )

        weight = rule["weight"]

        terms.append(
            record["penalty"] * weight
        )

        maximum_penalty += 10 * weight

    return {
        "expression": sum(terms),
        "maximum_penalty": maximum_penalty,
        "room_count": len(terms),
    }


# =========================================================
# 3. VASTU-AWARE GAP OBJECTIVE
# =========================================================

def build_vastu_gap_objective(
    context,
    gap_variable,
):

    # Preserve the original objective exactly
    # when Vastu is disabled.

    if not is_vastu_enabled(context):
        return gap_variable

    penalty = get_vastu_penalty_expression(
        context
    )

    maximum = penalty["maximum_penalty"]

    if maximum == 0:
        return gap_variable

    settings = get_refinement_settings(context)

    plot_area = context["plot"]["area"]

    tradeoff_area = max(
        1,
        plot_area
        * settings["gap_tradeoff_percentage"]
        // 100,
    )

    # Equivalent to:
    #
    # gap + tradeoff_area * normalized_penalty
    #
    # Integer scaling avoids floating-point
    # coefficients in the CP-SAT objective.

    return (
        gap_variable * maximum
        + penalty["expression"] * tradeoff_area
    )


# =========================================================
# 4. INDEPENDENT AREA-BASED EVALUATION
# =========================================================

def evaluate_refinement_geometry(
    context,
    geometry,
):

    if not is_vastu_enabled(context):
        return None

    preferences = context["vastu_preferences"]

    evaluation = evaluate_floorplan_vastu(
        {
            "success": True,
            "geometry": geometry,
        },
        plot_facing=preferences["plot_facing"],
    )

    if not evaluation["success"]:

        raise ValueError(
            "Vastu refinement evaluation failed."
        )

    return evaluation


def get_geometry_vastu_score(
    context,
    geometry,
):

    evaluation = evaluate_refinement_geometry(
        context,
        geometry,
    )

    if evaluation is None:
        return None

    return evaluation["summary"]["overall_score"]


# =========================================================
# 5. VERIFY STRICT CENTRE PLACEMENTS
# =========================================================

def verify_strict_vastu_geometry(
    context,
    evaluation,
):

    if not is_vastu_enabled(context):
        return True

    if context["vastu_preferences"]["mode"] != "strict":
        return True

    room_lookup = {

        room["room_id"]: room

        for room in evaluation["room_evaluations"]
    }

    for record in context["vastu_records"]:

        if not record["strict_applied"]:
            continue

        room = room_lookup.get(
            record["room_id"]
        )

        if room is None:
            return False

        if room["center_direction"] not in (
            record["preferred_directions"]
        ):
            return False

    return True


# =========================================================
# 6. COMPACTNESS CANDIDATE ACCEPTANCE
# =========================================================

def accept_compactness_candidate(
    context,
    original_geometry,
    candidate_geometry,
):

    if not is_vastu_enabled(context):
        return True

    original = evaluate_refinement_geometry(
        context,
        original_geometry,
    )

    candidate = evaluate_refinement_geometry(
        context,
        candidate_geometry,
    )

    if not verify_strict_vastu_geometry(
        context,
        candidate,
    ):
        return False

    original_score = original[
        "summary"
    ]["overall_score"]

    candidate_score = candidate[
        "summary"
    ]["overall_score"]

    settings = get_refinement_settings(context)

    minimum_score = (
        original_score
        - settings["maximum_score_loss"]
    )

    return candidate_score >= minimum_score - 1e-6


# =========================================================
# 7. ACCESSIBILITY CANDIDATE SELECTION
# =========================================================

def prefer_accessibility_candidate(
    context,
    current_geometry,
    candidate_geometry,
    current_quality,
    candidate_quality,
):

    if not is_vastu_enabled(context):

        return candidate_quality <= current_quality

    current = evaluate_refinement_geometry(
        context,
        current_geometry,
    )

    candidate = evaluate_refinement_geometry(
        context,
        candidate_geometry,
    )

    if not verify_strict_vastu_geometry(
        context,
        candidate,
    ):
        return False

    current_score = current[
        "summary"
    ]["overall_score"]

    candidate_score = candidate[
        "summary"
    ]["overall_score"]

    mode = context["vastu_preferences"]["mode"]

    if mode == "flexible":

        return (
            candidate_quality <= current_quality
            and candidate_score >= current_score - 10
        )

    # Balanced and strict modes prefer a better
    # independently evaluated Vastu score among
    # already verified accessible candidates.

    if candidate_score > current_score + 1e-6:
        return True

    if abs(candidate_score - current_score) <= 1e-6:

        return candidate_quality <= current_quality

    return False


# =========================================================
# 8. REFINEMENT REPORT
# =========================================================

def build_vastu_refinement_report(
    context,
    original_geometry,
    final_geometry,
):

    if not is_vastu_enabled(context):
        return None

    original_score = get_geometry_vastu_score(
        context,
        original_geometry,
    )

    final_evaluation = evaluate_refinement_geometry(
        context,
        final_geometry,
    )

    final_score = final_evaluation[
        "summary"
    ]["overall_score"]

    return {
        "version": REFINEMENT_VERSION,

        "enabled": True,

        "mode": context[
            "vastu_preferences"
        ]["mode"],

        "original_score": original_score,

        "final_score": final_score,

        "score_change": round(
            final_score - original_score,
            2,
        ),

        "strict_constraints_verified": (
            verify_strict_vastu_geometry(
                context,
                final_evaluation,
            )
        ),

        "settings": get_refinement_settings(
            context
        ),

        "traditional_guidelines": True,

        "scientifically_validated": False,

        "engineering_verified": False,
    }


from copy import deepcopy
import traceback
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from utils.material_rag_prompt_v1 import (
    RAG_SYSTEM_INSTRUCTION,
    build_material_rag_payload,
    build_material_rag_prompt,
)


RAG_VERSION = "1.0"

RAG_TIMEOUT_MS = 60000

RAG_MAX_OUTPUT_TOKENS = 8192


# ============================================================
# 1. STRUCTURED RESPONSE SCHEMA
# ============================================================

class MaterialExplanation(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    requirement_id: str = Field(
        min_length=1,
        max_length=150,
    )

    material_id: str = Field(
        min_length=1,
        max_length=150,
    )

    explanation: str = Field(
        min_length=20,
        max_length=800,
    )


class MaterialRAGResponse(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    explanations: list[MaterialExplanation]


# ============================================================
# 2. GEMINI REQUEST
# ============================================================


def request_material_rag_response(prompt):

    from google.genai import types

    from utils.gemini_house_parser_v2 import (
        get_gemini_config,
        create_gemini_client,
    )

    from utils.gemini_reliability_v2 import (
        execute_request_with_fallback,
    )

    # 1. Load Gemini configuration

    config = get_gemini_config()

    config["timeout_ms"] = RAG_TIMEOUT_MS

    # 2. Configure structured response

    generation_config = types.GenerateContentConfig(

        system_instruction=RAG_SYSTEM_INSTRUCTION,

        response_mime_type="application/json",

        response_json_schema=(
            MaterialRAGResponse.model_json_schema()
        ),

        max_output_tokens=RAG_MAX_OUTPUT_TOKENS,

        automatic_function_calling=(
            types.AutomaticFunctionCallingConfig(
                disable=True
            )
        ),
    )

    # 3. Execute individual model request

    def execute_model_request(model):

        print("\n[GEMINI REQUEST DEBUG]")
        print("Model:", model)
        print("Prompt characters:", len(prompt))
        print("Timeout:", RAG_TIMEOUT_MS)

        client = None

        try:

            client = create_gemini_client(config)

            response = client.models.generate_content(

                model=model,

                contents=prompt,

                config=generation_config,

            )

            print("Gemini response received successfully.")

            return response

        except Exception as error:

            print("\n[ORIGINAL GEMINI EXCEPTION]")

            print(
                "Exception type:",
                type(error).__name__,
            )

            print(
                "Status code:",
                getattr(error, "code", None),
            )

            message = str(error)

            api_key = config.get("api_key")

            if api_key:
                message = message.replace(
                    api_key,
                    "[REDACTED]",
                )

            print("Exception message:", message)

            raise

        finally:

            if client is not None:

                try:
                    client.close()

                except Exception as error:

                    print(
                        "Client cleanup error:",
                        type(error).__name__,
                    )

    # 4. Execute using reliability module

    result = execute_request_with_fallback(

        request_function=execute_model_request,

        primary_model=config["model"],

        max_total_attempts=1,

    )

    # 5. Handle API failure

    if not result["success"]:

        error = result.get("error") or {}

        print("\n[GEMINI RAG ERROR DETAILS]")

        print(
            "Error category:",
            error.get("category"),
        )

        print(
            "Status code:",
            error.get("error_code"),
        )

        print(
            "Error message:",
            error.get("message"),
        )

        return {

            "success": False,

            "error": error.get(
                "category",
                "gemini_request_failed",
            ),

            "total_attempts": result[
                "total_attempts"
            ],

        }

    # 6. Extract Gemini response

    response_text = result["response"].text

    if not response_text:

        return {

            "success": False,

            "error": "empty_response",

            "total_attempts": result[
                "total_attempts"
            ],

        }

    # 7. Return successful result

    return {

        "success": True,

        "response_text": response_text,

        "selected_model": result[
            "selected_model"
        ],

        "total_attempts": result[
            "total_attempts"
        ],

    }


# ============================================================
# 3. VALIDATE RESPONSE AGAINST ORIGINAL REPORT
# ============================================================

def validate_material_rag_response(
    raw_response,
    payload,
):

    response = (
        MaterialRAGResponse.model_validate_json(
            raw_response
        )
    )

    expected = {

        item["requirement_id"]: item["material_id"]

        for item in payload["applications"]

    }

    validated = {}

    for item in response.explanations:

        requirement_id = item.requirement_id

        if requirement_id not in expected:

            raise ValueError(
                "Unknown requirement ID."
            )

        if requirement_id in validated:

            raise ValueError(
                "Duplicate requirement ID."
            )

        if item.material_id != expected[
            requirement_id
        ]:

            raise ValueError(
                "Material ID mismatch."
            )

        validated[requirement_id] = (
            item.explanation
        )

    if set(validated) != set(expected):

        raise ValueError(
            "Incomplete explanation response."
        )

    return validated


# ============================================================
# 4. RAG EXPLANATION ENGINE
# ============================================================

class MaterialRAGExplainer:

    def __init__(
        self,
        enable_gemini=True,
        request_function=None,
    ):

        self.enable_gemini = enable_gemini

        self.request_function = (
            request_function
            or request_material_rag_response
        )

    # --------------------------------------------------------
    # 5. FALLBACK RESPONSE
    # --------------------------------------------------------

    @staticmethod
    def fallback(
        report,
        reason,
        total_attempts=None,
    ):

        report["rag"] = {

            "version": RAG_VERSION,

            "status": "deterministic_fallback",

            "gemini_used": False,

            "generated_explanations": 0,

            "total_attempts": total_attempts,

            "fallback_reason": reason,

            "engineering_verified": False,

        }

        return report

    # --------------------------------------------------------
    # 6. ENHANCE RECOMMENDATION REPORT
    # --------------------------------------------------------

    def enhance_report(self, report):

        enhanced = deepcopy(report)

        if not self.enable_gemini:

            return self.fallback(
                enhanced,
                "gemini_disabled",
                total_attempts=0,
            )

        payload = build_material_rag_payload(
            enhanced
        )

        if not payload["applications"]:

            return self.fallback(
                enhanced,
                "no_retrieved_context",
                total_attempts=0,
            )

        prompt = build_material_rag_prompt(
            enhanced
        )

        total_attempts = None

        try:

            result = self.request_function(
                prompt
            )

            total_attempts = result.get(
                "total_attempts"
            )

            if not result["success"]:

                return self.fallback(

                    enhanced,

                    result.get(
                        "error",
                        "request_failed",
                    ),

                    total_attempts,

                )

            explanations = (
                validate_material_rag_response(

                    result["response_text"],

                    payload,

                )
            )

        except Exception as error:


            return self.fallback(
                enhanced,
                type(error).__name__,
                total_attempts,
            )

        # ----------------------------------------------------
        # 7. ADD EXPLANATIONS WITHOUT MODIFYING SELECTIONS
        # ----------------------------------------------------

        for item in enhanced["recommendations"]:

            requirement_id = item[
                "requirement_id"
            ]

            if requirement_id not in explanations:

                continue

            primary = item[
                "primary_recommendation"
            ]

            primary["rag_explanation"] = (
                explanations[requirement_id]
            )

            primary["rag_explanation_method"] = (
                "gemini_grounded_generation"
            )

            primary["rag_claims_verified"] = False

        # Synchronize grouped recommendation views.

        recommendations = enhanced[
            "recommendations"
        ]

        enhanced["building_recommendations"] = [

            item for item in recommendations

            if item["scope"] == "building"

        ]

        enhanced["room_recommendations"] = [

            item for item in recommendations

            if item["scope"] == "room"

        ]

        enhanced["door_recommendations"] = [

            item for item in recommendations

            if item["scope"] == "door"

        ]

        enhanced["unresolved_requirements"] = [

            item for item in recommendations

            if not item["success"]

        ]

        enhanced["rag"] = {

            "version": RAG_VERSION,

            "status": "success",

            "gemini_used": True,

            "selected_model": result.get(
                "selected_model"
            ),

            "generated_explanations": len(
                explanations
            ),

            "total_attempts": total_attempts,

            "fallback_reason": None,

            "engineering_verified": False,

            "factual_claims_verified": False,

        }

        enhanced["warnings"].append(

            "AI-generated explanations are based "
            "on preliminary catalogue knowledge "
            "and require independent verification."

        )

        return enhanced

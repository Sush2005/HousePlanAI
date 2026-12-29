
from pathlib import Path
from threading import Lock
from uuid import uuid4
import json
import traceback

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

from utils.housetune_inference_v1 import (
    HouseTuneInferenceEngine,
)

from pydantic import Field

from typing import Literal

from utils.vastu_schema_v1 import (
    VastuPreferences,
)

from utils.test_dynamic_houseplan_pipeline_v2 import (
    run_dynamic_pipeline,
)

from utils.material_schema_v1 import (
    MaterialPreferences,
)

from utils.hybrid_material_recommender_v1 import (
    HybridMaterialRecommender,
    save_material_recommendation_report,
)

from utils.material_rag_explainer_v1 import (
    MaterialRAGExplainer,
)

app = FastAPI(
    title="HousePlan AI API",
    version="2.2",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Reuse the model across requests.
engine = HouseTuneInferenceEngine()

# Prevent simultaneous generation using the shared model.
generation_lock = Lock()

# Reusable material recommendation engine.
material_engine = HybridMaterialRecommender(
    enable_semantic_retrieval=True,
)

# Offline rule-based recommendation engine.
offline_material_engine = HybridMaterialRecommender(
    enable_semantic_retrieval=False,
)

# Protect shared material recommendation state.
material_lock = Lock()

# Local session storage.
pending_reviews = {}
generated_plans = {}
generated_vastu_reports = {}

# ---------------------------------------------------------
# Request models
# ---------------------------------------------------------

class HousePlanRequest(BaseModel):

    prompt: str

    force_offline: bool = False

    vastu_preferences: VastuPreferences = Field(
        default_factory=VastuPreferences
    )


class ApprovalRequest(BaseModel):
    review_id: str
    approved: bool

class MaterialRecommendationRequest(BaseModel):

    plan_id: str

    preferences: MaterialPreferences

    enable_gemini: bool = False

    force_offline: bool = False
# ---------------------------------------------------------
# Health check
# ---------------------------------------------------------


@app.get("/")
def root():

    return {
        "status": "HousePlan AI backend is running",
        "version": "2.2",
        "pipeline": "Dynamic Hybrid Architecture",
        "offline_parser_available": True,
        "material_recommendation_available": True,
        "semantic_material_retrieval_available": True,
        "offline_material_recommendation_available": True,
        "gemini_material_explanations_optional": True,

        # NEW: Vastu features
        "vastu_planning_available": True,
        "vastu_analysis_available": True,
        "vastu_direction_grid_optional": True,
    }


# ---------------------------------------------------------
# JSON helper
# ---------------------------------------------------------

def read_json(path):

    return json.loads(
        Path(path).read_text(encoding="utf-8")
    )


def build_vastu_response(report, plan_id):

    vastu = report.get("vastu") or {}

    if not vastu.get("enabled"):

        return {
            "enabled": False,
            "available": False,
            "status": "DISABLED",
        }

    if not vastu.get("success"):

        return {
            "enabled": True,
            "available": False,
            "status": vastu.get(
                "status",
                "ANALYSIS_FAILED",
            ),
            "preferences": vastu.get(
                "preferences",
                {},
            ),
            "message": (
                "Vastu analysis is currently unavailable."
            ),
        }

    files = {}

    for name, file_path in vastu["files"].items():

        path = Path(file_path)

        if not path.is_absolute():

            path = BASE_DIR / path

        if not path.is_file():

            return {
                "enabled": True,
                "available": False,
                "status": "FILES_NOT_FOUND",
            }

        files[name] = path

    vastu_report = vastu["report"]

    generated_vastu_reports[plan_id] = {
        "files": files,
        "report": vastu_report,
    }

    return {
        "enabled": True,
        "available": True,
        "status": "SUCCESS",

        "preferences": vastu["preferences"],

        "overall_score": vastu["overall_score"],

        "plot_facing": vastu["plot_facing"],

        "summary": vastu_report["summary"],

        "room_evaluations": vastu_report[
            "room_evaluations"
        ],

        "improvement_suggestions": vastu_report.get(
            "improvement_suggestions",
            [],
        ),

        "compass": vastu_report.get("compass"),

        "warnings": vastu_report.get(
            "warnings",
            [],
        ),

        "image_url": (
            f"/api/vastu-image/{plan_id}/clean"
        ),

        "grid_image_url": (
            f"/api/vastu-image/{plan_id}/grid"
        ),

        "report_url": (
            f"/api/vastu-report/{plan_id}"
        ),

        "default_view": "clean",

        "direction_grid_optional": True,

        "traditional_guidelines": True,

        "scientifically_validated": False,

        "engineering_verified": False,

        "construction_ready": False,
    }

# ---------------------------------------------------------
# Build frontend response
# ---------------------------------------------------------

def build_generation_response(report, router=None):

    if not report.get("success"):

        parser_response = (
            report.get("parser_response") or {}
        )

        questions = parser_response.get("questions") or []

        unsupported = (
            parser_response.get(
                "unsupported_requirements"
            ) or []
        )

        message = (
            report.get("error")
            or parser_response.get("message")
            or "Unable to generate a verified house plan."
        )

        if questions:
            message += "\n" + "\n".join(questions)

        if unsupported:
            message += "\n" + "\n".join(unsupported)

        return {
            "success": False,
            "status": report.get("status"),
            "message": message,
            "questions": questions,
            "failure_stage": report.get("failure_stage"),
        }

    output_directory = Path(
        report["output_directory"]
    )

    specification = read_json(
        output_directory / "raw_architectural_spec.json"
    )

    evaluation = report["evaluation"]

    image_path = Path(report["files"]["png"])

    if not image_path.is_absolute():
        image_path = BASE_DIR / image_path

    if not image_path.is_file():
        raise RuntimeError(
            "Generated floor plan image was not found."
        )

    plan_id = uuid4().hex

    generated_plans[plan_id] = image_path
    vastu_response = build_vastu_response(
        report,
        plan_id,
    )

    plot = specification["plot"]

    room_labels = {
        "LivingRoom": "Living Room",
        "MasterRoom": "Master Bedroom",
        "CommonRoom": "Bedroom",
        "Kitchen": "Kitchen",
        "Bathroom": "Bathroom",
        "DiningRoom": "Dining Room",
        "PoojaRoom": "Pooja Room",
        "Garden": "Garden",
        "Parking": "Parking",
        "Storage": "Storage Room",
    }

    rooms = []

    for room in specification["rooms"]:

        label = room_labels.get(
            room["type"],
            room["type"],
        )

        if (
            room["type"] == "Bathroom"
            and room.get("attached_to")
        ):
            label = "Attached Bathroom"

        elif room["type"] == "Bathroom":
            label = "Common Bathroom"

        rooms.append(label)

    
    router = router or report.get("router") or {}

    return {
        "success": True,
        "status": "SUCCESS",
        "message": "House plan generated successfully.",
        "plan_id": plan_id,
        "image_url": f"/api/generated-plan/{plan_id}",

        # NEW: Vastu analysis response
        "vastu": vastu_response,

        "parser_used": router.get(
            "parser_used",
            report.get("parser_used"),
        ),


        "fallback_used": router.get(
            "fallback_used",
            False,
        ),

        "execution_seconds": report.get(
            "total_execution_seconds"
        ),

        "plan_details": {
             "plan_id": plan_id,
             "vastu": vastu_response,
            "plot_size": (
                f"{plot['width']} x "
                f"{plot['length']} "
                f"{plot.get('unit', 'ft')}"
            ),

            "house_type": specification.get(
                "house_type",
                "Custom",
            ),

            "rooms": rooms,

            "room_count": len(rooms),

            "specification": specification,

            "area_summary": evaluation.get(
                "area_summary"
            ),

            "door_accessibility": evaluation.get(
                "door_accessibility_percentage"
            ),

            "checks_passed": evaluation.get(
                "checks_passed"
            ),

            "total_checks": evaluation.get(
                "total_checks"
            ),

            "warnings": evaluation.get(
                "warnings",
                [],
            ),

            "construction_ready": False,
        },
    }


# ---------------------------------------------------------
# Generate house plan
# ---------------------------------------------------------

@app.post("/api/generate-plan")
def generate_plan(request: HousePlanRequest):

    prompt = request.prompt.strip()

    if not prompt:

        raise HTTPException(
            status_code=400,
            detail="Please enter your house requirements.",
        )

    try:

        with generation_lock:

            report = run_dynamic_pipeline(
                prompt=prompt,
                engine=engine,
                force_offline=request.force_offline,
                timeout_seconds=25,
                review_callback=None,
                vastu_preferences=(
                    request.vastu_preferences.model_dump()
                ),
            )

            # Offline parser requires user approval.
            if report["status"] == "review_required":

                output_directory = Path(
                    report["output_directory"]
                )

                specification = read_json(
                    output_directory
                    / "raw_architectural_spec.json"
                )

                review_id = uuid4().hex

                pending_reviews[review_id] = {
                    "prompt": prompt,
                    "specification": specification,
                    "router": report.get("router"),
                    "vastu_preferences": (
                        request.vastu_preferences.model_dump()
                    ),
                    "architectural_preferences": (
                        report.get(
                            "architectural_preferences"
                        )
                    ),
                }

                return {
                    "success": False,
                    "status": "review_required",
                    "review_id": review_id,
                    "message": (
                        "Please review the extracted "
                        "house requirements."
                    ),
                    "specification": specification,
                    "parser_response": report.get(
                        "parser_response"
                    ),
                    "architectural_preferences": (
                        report.get(
                            "architectural_preferences"
                        )
                    ),
                    "router": report.get("router"),
                }

            return build_generation_response(report)

    except Exception:

        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=(
                "House plan generation encountered an "
                "internal error. Check the backend terminal."
            ),
        )


# ---------------------------------------------------------
# Approve offline specification
# ---------------------------------------------------------

@app.post("/api/approve-plan")
def approve_plan(request: ApprovalRequest):

    try:

        with generation_lock:

            pending = pending_reviews.pop(
                request.review_id,
                None,
            )

            if pending is None:

                raise HTTPException(
                    status_code=404,
                    detail=(
                        "Specification review was not found. "
                        "Please generate again."
                    ),
                )

            if not request.approved:

                return {
                    "success": False,
                    "status": "review_rejected",
                    "message": (
                        "Specification rejected. "
                        "You can edit your requirements."
                    ),
                }

            # Reuse the approved specification.
            # No additional Gemini request is required.
            report = run_dynamic_pipeline(
                    prompt=pending["prompt"],
                    engine=engine,
                    raw_spec=pending["specification"],
                    vastu_preferences=pending.get(
                        "vastu_preferences"
                    ),
                )

            return build_generation_response(
                report,
                router=pending["router"],
            )

    except HTTPException:
        raise

    except Exception:

        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail="Unable to generate the approved plan.",
        )


# ---------------------------------------------------------
# Return generated image
# ---------------------------------------------------------

@app.get("/api/generated-plan/{plan_id}")
def generated_plan(plan_id: str):

    image_path = generated_plans.get(plan_id)

    if image_path is None or not image_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Generated house plan was not found.",
        )

    return FileResponse(
        path=str(image_path),
        media_type="image/png",
        headers={
            "Cache-Control": "no-store"
        },
    )


# ---------------------------------------------------------
# Material recommendation endpoint
# ---------------------------------------------------------

@app.post("/api/recommend-materials")
def recommend_materials(
    request: MaterialRecommendationRequest,
):

    try:

        plan_id = request.plan_id.strip()

        if not plan_id:

            raise HTTPException(
                status_code=400,
                detail="A valid plan ID is required.",
            )

        # -------------------------------------------------
        # 1. Retrieve the generated plan
        # -------------------------------------------------

        image_path = generated_plans.get(plan_id)

        if image_path is None:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Generated house plan was not found. "
                    "Please generate a house plan first."
                ),
            )

        # The architectural JSON is stored alongside
        # the generated architectural floor plan image.

        floorplan_path = (
            Path(image_path).parent
            / "architectural_floorplan.json"
        )

        if not floorplan_path.is_file():

            raise HTTPException(
                status_code=404,
                detail=(
                    "Architectural floor plan data "
                    "was not found."
                ),
            )

        # -------------------------------------------------
        # 2. Validate and prepare preferences
        # -------------------------------------------------

        preferences = request.preferences.model_dump()

        selected_engine = (
            offline_material_engine
            if request.force_offline
            else material_engine
        )

        # Offline mode must not make Gemini requests.

        use_gemini = (
            request.enable_gemini
            and not request.force_offline
        )

        # -------------------------------------------------
        # 3. Generate material recommendations
        # -------------------------------------------------

        with material_lock:

            report = selected_engine.recommend_house(

                floorplan=floorplan_path,

                preferences=preferences,

                top_k=3,

            )

        # -------------------------------------------------
        # 4. Optional RAG explanation enhancement
        # -------------------------------------------------

        rag_explainer = MaterialRAGExplainer(
            enable_gemini=use_gemini,
        )

        report = rag_explainer.enhance_report(
            report
        )

        # -------------------------------------------------
        # 5. Save recommendation report
        # -------------------------------------------------

        recommendation_id = uuid4().hex

        material_output_directory = (
            floorplan_path.parent
            / "material_recommendations"
        )

        material_output_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path = (
            material_output_directory
            / f"api_report_{recommendation_id}.json"
        )

        save_material_recommendation_report(
            report,
            report_path,
        )

        # -------------------------------------------------
        # 6. Prepare frontend response
        # -------------------------------------------------

        status = report.get("status")

        if status == "success":

            message = (
                "Material recommendations generated "
                "successfully."
            )

        elif status == "partial_success":

            message = (
                "Material recommendations generated. "
                "Some requirements have no compatible "
                "material in the current catalogue."
            )

        else:

            message = (
                "No compatible materials were found "
                "for the selected preferences."
            )

        return {

            "success": report.get(
                "success",
                False,
            ),

            "status": status,

            "message": message,

            "plan_id": plan_id,

            "recommendation_id": recommendation_id,

            "house_type": report.get(
                "house_type"
            ),

            "preferences": report.get(
                "preferences"
            ),

            "summary": report.get(
                "summary"
            ),

            "building_recommendations": report.get(
                "building_recommendations",
                [],
            ),

            "room_recommendations": report.get(
                "room_recommendations",
                [],
            ),

            "door_recommendations": report.get(
                "door_recommendations",
                [],
            ),

            "unresolved_requirements": report.get(
                "unresolved_requirements",
                [],
            ),

            "rag": report.get(
                "rag",
                {},
            ),

            "warnings": report.get(
                "warnings",
                [],
            ),

            "offline_mode": request.force_offline,

            "external_api_required": False,

            "engineering_verified": False,

            "construction_ready": False,

        }

    except HTTPException:

        raise

    except Exception:

        traceback.print_exc()

        raise HTTPException(

            status_code=500,

            detail=(
                "Material recommendation encountered "
                "an internal error. "
                "Check the backend terminal."
            ),

        )


# ---------------------------------------------------------
# Vastu visualization endpoint
# ---------------------------------------------------------

@app.get("/api/vastu-image/{plan_id}/{view}")
def get_vastu_image(
    plan_id: str,
    view: Literal["clean", "grid"],
):

    stored = generated_vastu_reports.get(
        plan_id
    )

    if stored is None:

        raise HTTPException(
            status_code=404,
            detail="Vastu analysis was not found.",
        )

    file_key = (
        "png"
        if view == "clean"
        else "grid_png"
    )

    image_path = stored["files"].get(
        file_key
    )

    if (
        image_path is None
        or not image_path.is_file()
    ):

        raise HTTPException(
            status_code=404,
            detail="Vastu visualization was not found.",
        )

    return FileResponse(
        path=str(image_path),
        media_type="image/png",
        headers={
            "Cache-Control": "no-store"
        },
    )


# ---------------------------------------------------------
# Vastu evaluation report endpoint
# ---------------------------------------------------------

@app.get("/api/vastu-report/{plan_id}")
def get_vastu_report(plan_id: str):

    stored = generated_vastu_reports.get(
        plan_id
    )

    if stored is None:

        raise HTTPException(
            status_code=404,
            detail="Vastu evaluation was not found.",
        )

    return stored["report"]
    


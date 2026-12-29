from pathlib import Path
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from generate_house_plan import generate_house_plan


from pathlib import Path
import traceback

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

# Load backend/.env
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

from generate_house_plan import generate_house_plan
app = FastAPI(
    title="HousePlan AI API",
    version="1.0"
)



# ---------------------------------------------------------
# Allow React frontend to communicate with FastAPI
# ---------------------------------------------------------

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


# ---------------------------------------------------------
# Request model
# ---------------------------------------------------------

class HousePlanRequest(BaseModel):
    prompt: str


# ---------------------------------------------------------
# Health check
# ---------------------------------------------------------

@app.get("/")
def root():
    return {
        "status": "HousePlan AI backend is running"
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
            detail="Please enter your house requirements."
        )

    try:

        image_path = generate_house_plan(prompt)

        return {
            "success": True,
            "message": "House plan generated successfully.",
            "image_url": "/api/generated-plan"
        }

    except Exception as exc:

        traceback.print_exc()

        raise HTTPException(
            status_code=500,
            detail=str(exc)
        )


# ---------------------------------------------------------
# Return generated image
# ---------------------------------------------------------

@app.get("/api/generated-plan")
def generated_plan():

    image_path = (
        Path(__file__).resolve().parent
        / "generated"
        / "entrance_aware_partition_v1_preview.png"
    )

    if not image_path.exists():

        raise HTTPException(
            status_code=404,
            detail="Generated house plan was not found."
        )

    return FileResponse(
        path=str(image_path),
        media_type="image/png",
        filename="house_plan.png"
    )
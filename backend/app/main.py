# main.py — creates the FastAPI app, includes each feature's router, and
# turns each feature's domain exceptions into the right HTTP response.
# Also serves the frontend/ folder, so the whole app runs from one address.

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.catalog.controller import router as catalog_router
from app.catalog.service import DuplicateSkillNameError, InvalidSkillNameError, SkillNotFoundError

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(title="Workforce Planner API")
app.include_router(catalog_router)


@app.get("/health")
def health_check():
    """Simple check that the server is up."""
    return {"status": "ok"}


@app.exception_handler(DuplicateSkillNameError)
def handle_duplicate_skill_name(request: Request, exc: DuplicateSkillNameError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "DUPLICATE_NAME",
            "message": f"A skill named {exc.name} already exists. Edit the existing skill instead.",
        },
    )


@app.exception_handler(SkillNotFoundError)
def handle_skill_not_found(request: Request, exc: SkillNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"error": "NOT_FOUND", "message": f"No skill with id {exc.skill_id}."},
    )


@app.exception_handler(InvalidSkillNameError)
def handle_invalid_skill_name(request: Request, exc: InvalidSkillNameError):
    return JSONResponse(
        status_code=422,
        content={"error": "INVALID_NAME", "message": str(exc)},
    )


# Mounted last, after /health and /api/..., so those keep matching first.
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

# main.py — creates the FastAPI app, includes each feature's router, and
# turns each feature's domain exceptions into the right HTTP response.
# Also serves the frontend/ folder, so the whole app runs from one address.

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.catalog.controller import router as catalog_router
from app.catalog.service import DuplicateSkillNameError, InvalidSkillNameError, SkillNotFoundError
from app.myskills.controller import router as myskills_router
from app.myskills.service import (
    AlreadyOnProfileError,
    CannotCancelError,
    PersonNotFoundError,
    PersonSkillNotFoundError,
)
from app.team.controller import router as team_router
from app.team.service import AlreadyApprovedError, InvalidStatusChangeError, NotDirectReportError

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(title="Workforce Planner API")
app.include_router(catalog_router)
app.include_router(myskills_router)
app.include_router(team_router)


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


@app.exception_handler(PersonNotFoundError)
def handle_person_not_found(request: Request, exc: PersonNotFoundError):
    return JSONResponse(
        status_code=404,
        content={"error": "NOT_FOUND", "message": f"No person with id {exc.person_id}."},
    )


@app.exception_handler(PersonSkillNotFoundError)
def handle_person_skill_not_found(request: Request, exc: PersonSkillNotFoundError):
    return JSONResponse(
        status_code=404,
        content={
            "error": "NOT_FOUND",
            "message": f"Person {exc.person_id} has no request for skill {exc.skill_id}.",
        },
    )


@app.exception_handler(AlreadyOnProfileError)
def handle_already_on_profile(request: Request, exc: AlreadyOnProfileError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "ALREADY_ON_PROFILE",
            "message": f"Skill {exc.skill_id} is already on this person's profile.",
        },
    )


@app.exception_handler(CannotCancelError)
def handle_cannot_cancel(request: Request, exc: CannotCancelError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "CANNOT_CANCEL",
            "message": f"The request for skill {exc.skill_id} cannot be cancelled.",
        },
    )


@app.exception_handler(NotDirectReportError)
def handle_not_direct_report(request: Request, exc: NotDirectReportError):
    return JSONResponse(
        status_code=403,
        content={
            "error": "NOT_DIRECT_REPORT",
            "message": f"Person {exc.person_id} is not a direct report of manager {exc.manager_id}.",
        },
    )


@app.exception_handler(AlreadyApprovedError)
def handle_already_approved(request: Request, exc: AlreadyApprovedError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "ALREADY_APPROVED",
            "message": f"Skill {exc.skill_id} is already approved for this person.",
        },
    )


@app.exception_handler(InvalidStatusChangeError)
def handle_invalid_status_change(request: Request, exc: InvalidStatusChangeError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "INVALID_CHANGE",
            "message": f"That status change is not allowed for skill {exc.skill_id}.",
        },
    )


# Mounted last, after /health and /api/..., so those keep matching first.
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

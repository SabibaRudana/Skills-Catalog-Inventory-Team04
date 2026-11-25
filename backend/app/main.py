# main.py — creates the FastAPI app, includes each feature's router, and
# turns each feature's domain exceptions into the right HTTP response.
# Also serves the frontend/ folder, so the whole app runs from one address.

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.catalog.controller import router as catalog_router
from app.catalog.service import DuplicateSkillNameError, InvalidSkillNameError, SkillNotFoundError
from app.dataops.controller import router as dataops_router
from app.dataops.service import InvalidExportStatusError, MissingColumnError, UnsupportedFileError
from app.myskills.controller import router as myskills_router
from app.orgview.controller import router as orgview_router
from app.team.controller import router as team_router
from app.team.service import (
    AlreadyApprovedError,
    InvalidProficiencyError,
    InvalidStatusChangeError,
    NotDirectReportError,
    RequestPendingError,
    SkillRetiredError,
)
from app.myskills.service import (
    AlreadyOnProfileError,
    CannotCancelError,
    PersonNotFoundError,
    PersonSkillNotFoundError,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(title="Workforce Planner API")
app.include_router(catalog_router)
app.include_router(myskills_router)
app.include_router(dataops_router)
app.include_router(team_router)
app.include_router(orgview_router)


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


@app.exception_handler(UnsupportedFileError)
def handle_unsupported_file(request: Request, exc: UnsupportedFileError):
    return JSONResponse(
        status_code=422,
        content={"error": "UNSUPPORTED_FILE", "message": str(exc)},
    )


@app.exception_handler(MissingColumnError)
def handle_missing_column(request: Request, exc: MissingColumnError):
    return JSONResponse(
        status_code=422,
        content={"error": "MISSING_COLUMN", "message": str(exc)},
    )


@app.exception_handler(InvalidExportStatusError)
def handle_invalid_export_status(request: Request, exc: InvalidExportStatusError):
    return JSONResponse(
        status_code=422,
        content={"error": "INVALID_STATUS", "message": str(exc)},
    )


# --- Resource Manager ---


@app.exception_handler(NotDirectReportError)
def handle_not_direct_report(request: Request, exc: NotDirectReportError):
    return JSONResponse(
        status_code=403,
        content={"error": "NOT_DIRECT_REPORT", "message": "This person is not on your team."},
    )


@app.exception_handler(AlreadyApprovedError)
def handle_already_approved(request: Request, exc: AlreadyApprovedError):
    return JSONResponse(
        status_code=409,
        content={"error": "ALREADY_APPROVED", "message": "This person already has that skill approved."},
    )


@app.exception_handler(RequestPendingError)
def handle_request_pending(request: Request, exc: RequestPendingError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "REQUEST_PENDING",
            "message": "This person already requested that skill. Review it in Pending requests.",
        },
    )


@app.exception_handler(InvalidStatusChangeError)
def handle_invalid_status_change(request: Request, exc: InvalidStatusChangeError):
    return JSONResponse(
        status_code=409,
        content={"error": "INVALID_CHANGE", "message": "That change is not allowed for this skill right now."},
    )


@app.exception_handler(SkillRetiredError)
def handle_skill_retired(request: Request, exc: SkillRetiredError):
    return JSONResponse(
        status_code=409,
        content={
            "error": "SKILL_RETIRED",
            "message": "This skill is canceled in the catalog, so it cannot be approved. Reject the request instead.",
        },
    )


@app.exception_handler(InvalidProficiencyError)
def handle_invalid_proficiency(request: Request, exc: InvalidProficiencyError):
    return JSONResponse(
        status_code=422,
        content={"error": "INVALID_PROFICIENCY", "message": str(exc)},
    )


# Mounted last, after /health and /api/..., so those keep matching first.
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

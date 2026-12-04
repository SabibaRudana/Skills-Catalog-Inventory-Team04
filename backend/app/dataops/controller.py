# controller.py — the API routes for the Business Operations import and
# export page. No business rules live here; every rule is in
# DataOpsService, and the exceptions it raises are turned into HTTP
# responses by the handlers registered in main.py.

from typing import Optional

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dataops.dao import PostgresDataOpsDAO
from app.dataops.schemas import ImportResultResponse
from app.dataops.service import DataOpsService
from app.storage import archive_file

router = APIRouter(prefix="/api", tags=["dataops"])


def get_dataops_service(db: Session = Depends(get_db)) -> DataOpsService:
    return DataOpsService(PostgresDataOpsDAO(db))


@router.post("/imports/skills", response_model=ImportResultResponse)
async def import_skills(
    file: UploadFile = File(...), service: DataOpsService = Depends(get_dataops_service)
):
    file_bytes = await file.read()
    result = service.import_skills(file.filename, file_bytes)
    archive_file("imports/skills", file.filename, file_bytes, file.content_type)
    return result


@router.post("/imports/resource-skills", response_model=ImportResultResponse)
async def import_resource_skills(
    file: UploadFile = File(...), service: DataOpsService = Depends(get_dataops_service)
):
    file_bytes = await file.read()
    result = service.import_resource_skills(file.filename, file_bytes)
    archive_file("imports/resource-skills", file.filename, file_bytes, file.content_type)
    return result


@router.get("/exports/skills-catalog")
def export_skills_catalog(
    status: Optional[str] = None, service: DataOpsService = Depends(get_dataops_service)
):
    csv_text = service.export_catalog(status)
    archive_file("exports/skills-catalog", "skills-catalog.csv", csv_text.encode("utf-8"), "text/csv")
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="skills-catalog.csv"'},
    )


@router.get("/exports/skills-inventory")
def export_skills_inventory(
    status: Optional[str] = None, service: DataOpsService = Depends(get_dataops_service)
):
    csv_text = service.export_inventory(status)
    archive_file("exports/skills-inventory", "skills-inventory.csv", csv_text.encode("utf-8"), "text/csv")
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="skills-inventory.csv"'},
    )

# controller.py — API routes for the Organizational Leader pages. No
# business rules live here; they are all in OrgViewService, and its
# exceptions are turned into HTTP responses by the handlers already
# registered in main.py (reused from the catalog and myskills features).

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.orgview.dao import PostgresOrgViewDAO
from app.orgview.schemas import OrgPeopleResponse, OrgSkillsResponse
from app.orgview.service import OrgViewService

router = APIRouter(prefix="/api/leaders/{person_id}", tags=["orgview"])


def get_orgview_service(db: Session = Depends(get_db)) -> OrgViewService:
    return OrgViewService(PostgresOrgViewDAO(db))


@router.get("/skills", response_model=OrgSkillsResponse)
def get_org_skills(person_id: int, service: OrgViewService = Depends(get_orgview_service)):
    return service.list_org_skills(person_id)


@router.get("/skills/{skill_id}/people", response_model=OrgPeopleResponse)
def get_people_with_skill(
    person_id: int, skill_id: int, service: OrgViewService = Depends(get_orgview_service)
):
    return service.list_people_with_skill(person_id, skill_id)

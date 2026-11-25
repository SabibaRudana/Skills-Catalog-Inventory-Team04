# controller.py — the API routes for My Skills and Browse Skills. No
# business rules live here; every rule is in MySkillsService, and the
# exceptions it raises are turned into HTTP responses by the handlers
# registered in main.py.

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.catalog.dao import PostgresSkillDAO, SkillDAO
from app.catalog.models import SkillType
from app.database import get_db
from app.myskills.dao import PostgresPersonSkillDAO
from app.myskills.schemas import (
    BrowseSkillResponse,
    MySkillResponse,
    PersonResponse,
    RequestSkillRequest,
)
from app.myskills.service import MySkillsService

router = APIRouter(prefix="/api", tags=["myskills"])


def get_skill_dao(db: Session = Depends(get_db)) -> SkillDAO:
    return PostgresSkillDAO(db)


def get_myskills_service(db: Session = Depends(get_db)) -> MySkillsService:
    return MySkillsService(PostgresSkillDAO(db), PostgresPersonSkillDAO(db))


def _to_my_skill_response(skill_id: int, status: str, skill_dao: SkillDAO) -> MySkillResponse:
    skill = skill_dao.find_by_id(skill_id)
    return MySkillResponse(
        skillId=skill.skill_id, skillName=skill.skill_name, skillType=skill.skill_type, status=status
    )


@router.get("/people", response_model=list[PersonResponse])
def get_people(service: MySkillsService = Depends(get_myskills_service)):
    people = sorted(service.list_people(), key=lambda p: p.person_name.lower())
    manager_ids = {p.manager_person_id for p in people if getattr(p, "manager_person_id", None)}
    return [
        PersonResponse(
            personId=p.person_id, personName=p.person_name, isAdmin=bool(p.is_admin),
            isManager=p.person_id in manager_ids,
        )
        for p in people
    ]


@router.get("/people/{person_id}/skills", response_model=list[MySkillResponse])
def get_my_skills(person_id: int, service: MySkillsService = Depends(get_myskills_service)):
    return service.list_my_skills(person_id)


@router.get("/browse-skills", response_model=list[BrowseSkillResponse])
def browse_skills(
    personId: int,
    search: Optional[str] = None,
    skillType: Optional[SkillType] = None,
    service: MySkillsService = Depends(get_myskills_service),
):
    skill_type_value = skillType.value if skillType else None
    return service.browse(personId, search, skill_type_value)


@router.post("/people/{person_id}/skills", response_model=MySkillResponse, status_code=201)
def request_skill(
    person_id: int,
    body: RequestSkillRequest,
    service: MySkillsService = Depends(get_myskills_service),
    skill_dao: SkillDAO = Depends(get_skill_dao),
):
    row = service.request_skill(person_id, body.skillId)
    return _to_my_skill_response(row.skill_id, row.status, skill_dao)


@router.put("/people/{person_id}/skills/{skill_id}/cancel", response_model=MySkillResponse)
def cancel_request(
    person_id: int,
    skill_id: int,
    service: MySkillsService = Depends(get_myskills_service),
    skill_dao: SkillDAO = Depends(get_skill_dao),
):
    row = service.cancel_request(person_id, skill_id)
    return _to_my_skill_response(row.skill_id, row.status, skill_dao)

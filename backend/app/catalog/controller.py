# controller.py — the API routes for the skills catalog. No business rules
# live here; every rule is in CatalogService, and exceptions it raises are
# turned into HTTP responses by the handlers registered in main.py.

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.catalog.dao import PostgresSkillDAO
from app.catalog.models import Skill, SkillType
from app.catalog.schemas import (
    CatalogGroupResponse,
    SkillCreateRequest,
    SkillResponse,
    SkillUpdateRequest,
)
from app.catalog.service import CatalogService
from app.database import get_db

router = APIRouter(prefix="/api", tags=["catalog"])


def get_catalog_service(db: Session = Depends(get_db)) -> CatalogService:
    return CatalogService(PostgresSkillDAO(db))


def _to_skill_response(skill: Skill, service: CatalogService) -> SkillResponse:
    return SkillResponse(
        skillId=skill.skill_id,
        skillName=skill.skill_name,
        skillType=skill.skill_type,
        status=skill.status,
        resourceCount=service.count_resources(skill.skill_id),
    )


@router.get("/skills", response_model=list[CatalogGroupResponse])
def get_catalog(service: CatalogService = Depends(get_catalog_service)):
    return service.list_skills_by_type()


@router.get("/skill-types", response_model=list[str])
def get_skill_types():
    return [skill_type.value for skill_type in SkillType]


@router.get("/skills/{skill_id}", response_model=SkillResponse)
def get_skill(skill_id: int, service: CatalogService = Depends(get_catalog_service)):
    skill = service.get_skill(skill_id)
    return _to_skill_response(skill, service)


@router.post("/skills", response_model=SkillResponse, status_code=201)
def create_skill(body: SkillCreateRequest, service: CatalogService = Depends(get_catalog_service)):
    skill = service.add_skill(body.skillName, body.skillType.value)
    return _to_skill_response(skill, service)


@router.put("/skills/{skill_id}", response_model=SkillResponse)
def update_skill(
    skill_id: int, body: SkillUpdateRequest, service: CatalogService = Depends(get_catalog_service)
):
    skill = service.update_skill(skill_id, body.skillName, body.skillType.value, body.status.value)
    return _to_skill_response(skill, service)

# controller.py — the API routes for the Resource Manager's team pages.
# No business rules live here; every rule is in TeamService, and the
# exceptions it raises are turned into HTTP responses by the handlers
# registered in main.py.

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.team.dao import PostgresTeamDAO, TeamDAO
from app.team.schemas import (
    AddSkillRequest,
    AssignableSkillResponse,
    ChangeStatusRequest,
    MemberSkillEntryResponse,
    MemberSkillsResponse,
    PendingRequestResponse,
    TeamMemberResponse,
)
from app.team.service import TeamService

router = APIRouter(prefix="/api", tags=["team"])


def get_team_dao(db: Session = Depends(get_db)) -> TeamDAO:
    return PostgresTeamDAO(db)


def get_team_service(db: Session = Depends(get_db)) -> TeamService:
    return TeamService(PostgresTeamDAO(db))


def _to_skill_entry_response(skill_id: int, status: str, team_dao: TeamDAO) -> MemberSkillEntryResponse:
    skill = team_dao.find_skill(skill_id)
    return MemberSkillEntryResponse(
        skillId=skill.skill_id, skillName=skill.skill_name, skillType=skill.skill_type, status=status
    )


@router.get("/managers/{manager_id}/team", response_model=list[TeamMemberResponse])
def get_team(
    manager_id: int, search: Optional[str] = None, service: TeamService = Depends(get_team_service)
):
    return service.list_team(manager_id, search)


@router.get("/managers/{manager_id}/team/{person_id}/skills", response_model=MemberSkillsResponse)
def get_member_skills(
    manager_id: int, person_id: int, service: TeamService = Depends(get_team_service)
):
    return service.get_member_skills(manager_id, person_id)


@router.get(
    "/managers/{manager_id}/team/{person_id}/assignable-skills",
    response_model=list[AssignableSkillResponse],
)
def get_assignable_skills(
    manager_id: int, person_id: int, service: TeamService = Depends(get_team_service)
):
    return service.list_assignable_skills(manager_id, person_id)


@router.post(
    "/managers/{manager_id}/team/{person_id}/skills",
    response_model=MemberSkillEntryResponse,
    status_code=201,
)
def add_skill(
    manager_id: int,
    person_id: int,
    body: AddSkillRequest,
    service: TeamService = Depends(get_team_service),
    team_dao: TeamDAO = Depends(get_team_dao),
):
    row = service.add_skill(manager_id, person_id, body.skillId)
    return _to_skill_entry_response(row.skill_id, row.status, team_dao)


@router.put(
    "/managers/{manager_id}/team/{person_id}/skills/{skill_id}",
    response_model=MemberSkillEntryResponse,
)
def change_status(
    manager_id: int,
    person_id: int,
    skill_id: int,
    body: ChangeStatusRequest,
    service: TeamService = Depends(get_team_service),
    team_dao: TeamDAO = Depends(get_team_dao),
):
    row = service.change_status(manager_id, person_id, skill_id, body.status.value)
    return _to_skill_entry_response(row.skill_id, row.status, team_dao)


@router.get("/managers/{manager_id}/pending-requests", response_model=list[PendingRequestResponse])
def get_pending_requests(manager_id: int, service: TeamService = Depends(get_team_service)):
    return service.list_pending(manager_id)

# controller.py — API routes for the Resource Manager pages. No business
# rules live here; they are all in TeamService, and its exceptions are
# turned into HTTP responses by the handlers in main.py.

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.team.dao import PostgresTeamDAO
from app.team.schemas import (
    AddSkillRequest,
    AssignableSkillResponse,
    BulkDecisionRequest,
    BulkDecisionResponse,
    ChangeProficiencyRequest,
    ChangeStatusRequest,
    FindBySkillResponse,
    MemberSkillEntryResponse,
    MemberSkillsResponse,
    PendingRequestResponse,
    TeamMemberResponse,
)
from app.team.service import TeamService

router = APIRouter(prefix="/api/managers/{manager_id}", tags=["team"])


def get_team_service(db: Session = Depends(get_db)) -> TeamService:
    return TeamService(PostgresTeamDAO(db))


@router.get("/team", response_model=list[TeamMemberResponse])
def get_team(manager_id: int, search: Optional[str] = None, service: TeamService = Depends(get_team_service)):
    return service.list_team(manager_id, search)


@router.get("/team/{person_id}/skills", response_model=MemberSkillsResponse)
def get_member_skills(manager_id: int, person_id: int, service: TeamService = Depends(get_team_service)):
    return service.get_member_skills(manager_id, person_id)


@router.get("/team/{person_id}/assignable-skills", response_model=list[AssignableSkillResponse])
def get_assignable_skills(manager_id: int, person_id: int, service: TeamService = Depends(get_team_service)):
    return service.list_assignable_skills(manager_id, person_id)


@router.post("/team/{person_id}/skills", response_model=MemberSkillEntryResponse, status_code=201)
def add_skill(manager_id: int, person_id: int, body: AddSkillRequest,
              service: TeamService = Depends(get_team_service)):
    return service.add_skill(manager_id, person_id, body.skillId, body.proficiency)


@router.put("/team/{person_id}/skills/{skill_id}", response_model=MemberSkillEntryResponse)
def change_status(manager_id: int, person_id: int, skill_id: int, body: ChangeStatusRequest,
                  service: TeamService = Depends(get_team_service)):
    return service.change_status(manager_id, person_id, skill_id, body.status, body.note)


@router.put("/team/{person_id}/skills/{skill_id}/proficiency", response_model=MemberSkillEntryResponse)
def change_proficiency(manager_id: int, person_id: int, skill_id: int, body: ChangeProficiencyRequest,
                       service: TeamService = Depends(get_team_service)):
    return service.change_proficiency(manager_id, person_id, skill_id, body.proficiency)


@router.get("/pending-requests", response_model=list[PendingRequestResponse])
def get_pending_requests(manager_id: int, service: TeamService = Depends(get_team_service)):
    return service.list_pending(manager_id)


@router.post("/pending-requests/decisions", response_model=BulkDecisionResponse)
def decide_many(manager_id: int, body: BulkDecisionRequest, service: TeamService = Depends(get_team_service)):
    keys = [(r.personId, r.skillId) for r in body.requests]
    return service.decide_many(manager_id, keys, body.status, body.note)


@router.get("/find-by-skill", response_model=FindBySkillResponse)
def find_by_skill(manager_id: int, skillId: int, service: TeamService = Depends(get_team_service)):
    return service.find_by_skill(manager_id, skillId)

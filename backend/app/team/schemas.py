# schemas.py — the request and response shapes for the Resource Manager API.

from pydantic import BaseModel

from app.catalog.models import SkillStatus


class TeamMemberResponse(BaseModel):
    personId: int
    personName: str
    approvedCount: int
    pendingCount: int


class MemberSkillEntryResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    status: str


class MemberSkillsResponse(BaseModel):
    personName: str
    skills: list[MemberSkillEntryResponse]


class AssignableSkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str


class PendingRequestResponse(BaseModel):
    personId: int
    personName: str
    skillId: int
    skillName: str
    skillType: str


class AddSkillRequest(BaseModel):
    skillId: int


class ChangeStatusRequest(BaseModel):
    status: SkillStatus

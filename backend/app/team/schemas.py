# schemas.py — request and response shapes for the Resource Manager API.

from typing import Literal, Optional

from pydantic import BaseModel, Field


class LevelResponse(BaseModel):
    rank: int
    name: str


class TeamMemberResponse(BaseModel):
    personId: int
    personName: str
    department: Optional[str] = None
    approvedCount: int
    pendingCount: int


class MemberSkillEntryResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    skillStatus: str
    status: str
    proficiency: Optional[int] = None
    proficiencyName: Optional[str] = None
    levels: list[LevelResponse]
    requestedDate: Optional[str] = None
    employeeNote: Optional[str] = None
    reviewedDate: Optional[str] = None
    reviewerName: Optional[str] = None
    reviewNote: Optional[str] = None


class MemberSkillsResponse(BaseModel):
    personId: int
    personName: str
    department: Optional[str] = None
    skills: list[MemberSkillEntryResponse]


class AssignableSkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    levels: list[LevelResponse]


class PendingRequestResponse(MemberSkillEntryResponse):
    personId: int
    personName: str


class FoundPersonResponse(BaseModel):
    personId: int
    personName: str
    proficiency: Optional[int] = None
    proficiencyName: Optional[str] = None


class FindBySkillResponse(BaseModel):
    skillId: int
    skillName: str
    people: list[FoundPersonResponse]


class AddSkillRequest(BaseModel):
    skillId: int
    proficiency: int = 1


class ChangeStatusRequest(BaseModel):
    status: Literal["Approved", "Canceled"]
    note: Optional[str] = Field(default=None, max_length=500)


class ChangeProficiencyRequest(BaseModel):
    proficiency: int


class RequestKey(BaseModel):
    personId: int
    skillId: int


class BulkDecisionRequest(BaseModel):
    requests: list[RequestKey] = Field(min_length=1)
    status: Literal["Approved", "Canceled"]
    note: Optional[str] = Field(default=None, max_length=500)


class BulkFailure(RequestKey):
    reason: str


class BulkDecisionResponse(BaseModel):
    done: list[RequestKey]
    failed: list[BulkFailure]

# schemas.py — the request and response shapes for the My Skills and
# Browse Skills API.

from typing import Optional

from pydantic import BaseModel


class PersonResponse(BaseModel):
    personId: int
    personName: str
    isAdmin: bool
    isManager: bool = False


class MySkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    status: str


class BrowseSkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    myStatus: Optional[str] = None


class RequestSkillRequest(BaseModel):
    skillId: int

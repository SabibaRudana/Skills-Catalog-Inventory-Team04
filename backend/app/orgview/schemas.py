# schemas.py — response shapes for the Organizational Leader API.

from typing import Optional

from pydantic import BaseModel


class OrgSkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    peopleCount: int


class OrgSkillsResponse(BaseModel):
    organizationName: Optional[str] = None
    peopleCount: int
    skills: list[OrgSkillResponse]


class OrgPersonResponse(BaseModel):
    personId: int
    personName: str
    managerName: Optional[str] = None


class OrgPeopleResponse(BaseModel):
    organizationName: Optional[str] = None
    skillName: str
    skillType: str
    peopleCount: int
    people: list[OrgPersonResponse]

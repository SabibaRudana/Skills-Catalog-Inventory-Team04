# schemas.py — the request and response shapes for the catalog API.

from pydantic import BaseModel, Field

from app.catalog.models import SkillStatus, SkillType


class SkillCreateRequest(BaseModel):
    skillName: str = Field(min_length=1, max_length=100)
    skillType: SkillType


class SkillUpdateRequest(BaseModel):
    skillName: str = Field(min_length=1, max_length=100)
    skillType: SkillType
    status: SkillStatus


class SkillResponse(BaseModel):
    skillId: int
    skillName: str
    skillType: str
    status: str
    resourceCount: int


class CatalogEntryResponse(BaseModel):
    skillId: int
    skillName: str
    status: str
    resourceCount: int


class CatalogGroupResponse(BaseModel):
    skillType: str
    skills: list[CatalogEntryResponse]

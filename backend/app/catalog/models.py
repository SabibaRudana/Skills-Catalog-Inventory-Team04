# models.py — the catalog feature's data model: Skill and PersonSkill, and their enums.

import enum

from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class SkillStatus(str, enum.Enum):
    APPROVED = "Approved"
    CANCELED = "Canceled"


class SkillType(str, enum.Enum):
    KNOWLEDGE = "Knowledge"
    EXPERIENCE = "Experience"
    TECHNOLOGY = "Technology"
    OTHER = "Other"


class PersonSkillStatus(str, enum.Enum):
    REQUESTED = "Requested"
    APPROVED = "Approved"
    CANCELED = "Canceled"


class Skill(Base):
    __tablename__ = "skill"

    skill_id = Column(Integer, primary_key=True)
    skill_name = Column(String(100), unique=True, nullable=False)
    status = Column(String(20), nullable=False, default=SkillStatus.APPROVED.value)
    skill_type = Column(String(20), nullable=False)

    person_skills = relationship("PersonSkill", back_populates="skill")


class PersonSkill(Base):
    __tablename__ = "person_skill"

    person_id = Column(Integer, ForeignKey("person.person_id"), primary_key=True)
    skill_id = Column(Integer, ForeignKey("skill.skill_id"), primary_key=True)
    status = Column(String(20), nullable=False)

    skill = relationship("Skill", back_populates="person_skills")

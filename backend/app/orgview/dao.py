# dao.py — talks to storage for an organization's people, approved skills
# and approved person_skill rows. OrgViewService only ever calls these
# methods, never SQL directly.

from abc import ABC, abstractmethod
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.catalog.models import PersonSkill, PersonSkillStatus, Skill, SkillStatus
from app.myskills.models import Person


class OrgViewDAO(ABC):
    """What OrgViewService needs from storage. PostgresOrgViewDAO and
    InMemoryOrgViewDAO both implement this the same way."""

    @abstractmethod
    def find_person(self, person_id: int) -> Optional[Person]:
        ...

    @abstractmethod
    def organization_name(self, organization_id: Optional[int]) -> Optional[str]:
        ...

    @abstractmethod
    def list_people_in_organization(self, organization_id: Optional[int]) -> list[Person]:
        ...

    @abstractmethod
    def list_approved_skills(self) -> list[Skill]:
        ...

    @abstractmethod
    def find_skill(self, skill_id: int) -> Optional[Skill]:
        ...

    @abstractmethod
    def list_approved_person_skills_in_organization(self, organization_id: Optional[int]) -> list[PersonSkill]:
        """Approved person_skill rows for people in the organization only."""
        ...


class InMemoryOrgViewDAO(OrgViewDAO):
    """Keeps people, organizations, skills and person_skill rows in plain
    lists instead of a database. Used by the unit tests for OrgViewService."""

    def __init__(self):
        self._people: list[Person] = []
        self._organizations: dict[int, str] = {}
        self._skills: list[Skill] = []
        self._next_skill_id = 1
        # Each item is (person_id, skill_id, status).
        self._person_skills: list[tuple[int, int, str]] = []

    def find_person(self, person_id: int) -> Optional[Person]:
        return next((p for p in self._people if p.person_id == person_id), None)

    def organization_name(self, organization_id: Optional[int]) -> Optional[str]:
        return self._organizations.get(organization_id)

    def list_people_in_organization(self, organization_id: Optional[int]) -> list[Person]:
        return [p for p in self._people if p.organization_id == organization_id]

    def list_approved_skills(self) -> list[Skill]:
        return [s for s in self._skills if s.status == SkillStatus.APPROVED.value]

    def find_skill(self, skill_id: int) -> Optional[Skill]:
        return next((s for s in self._skills if s.skill_id == skill_id), None)

    def list_approved_person_skills_in_organization(self, organization_id: Optional[int]) -> list[PersonSkill]:
        org_person_ids = {p.person_id for p in self.list_people_in_organization(organization_id)}
        return [
            PersonSkill(person_id=person_id, skill_id=skill_id, status=status)
            for (person_id, skill_id, status) in self._person_skills
            if person_id in org_person_ids and status == PersonSkillStatus.APPROVED.value
        ]

    def add_person(
        self, person_id: int, person_name: str, organization_id: Optional[int] = None,
        manager_person_id: Optional[int] = None,
    ) -> None:
        """Test helper: adds a person, optionally with an organization and manager."""
        self._people.append(Person(
            person_id=person_id, person_name=person_name,
            organization_id=organization_id, manager_person_id=manager_person_id,
        ))

    def add_organization(self, organization_id: int, name: str) -> None:
        """Test helper: adds an organization name."""
        self._organizations[organization_id] = name

    def add_skill(self, name: str, skill_type: str, status: str = SkillStatus.APPROVED.value) -> Skill:
        """Test helper: adds a catalog skill and returns it."""
        skill = Skill(skill_id=self._next_skill_id, skill_name=name, skill_type=skill_type, status=status)
        self._next_skill_id += 1
        self._skills.append(skill)
        return skill

    def add_person_skill(self, person_id: int, skill_id: int, status: str) -> None:
        """Test helper: adds a person_skill row."""
        self._person_skills.append((person_id, skill_id, status))


class PostgresOrgViewDAO(OrgViewDAO):
    """Talks to the real person, organization, skill and person_skill
    tables through SQLAlchemy."""

    def __init__(self, db: Session):
        self._db = db

    def find_person(self, person_id: int) -> Optional[Person]:
        return self._db.get(Person, person_id)

    def organization_name(self, organization_id: Optional[int]) -> Optional[str]:
        if organization_id is None:
            return None
        return self._db.execute(
            text("SELECT organization_name FROM organization WHERE organization_id = :id"),
            {"id": organization_id},
        ).scalar()

    def list_people_in_organization(self, organization_id: Optional[int]) -> list[Person]:
        return self._db.query(Person).filter(Person.organization_id == organization_id).all()

    def list_approved_skills(self) -> list[Skill]:
        return self._db.query(Skill).filter(Skill.status == SkillStatus.APPROVED.value).all()

    def find_skill(self, skill_id: int) -> Optional[Skill]:
        return self._db.get(Skill, skill_id)

    def list_approved_person_skills_in_organization(self, organization_id: Optional[int]) -> list[PersonSkill]:
        return (
            self._db.query(PersonSkill)
            .join(Person, Person.person_id == PersonSkill.person_id)
            .filter(
                Person.organization_id == organization_id,
                PersonSkill.status == PersonSkillStatus.APPROVED.value,
            )
            .all()
        )

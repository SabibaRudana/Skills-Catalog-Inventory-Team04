# dao.py — talks to storage for a manager's team: their direct reports,
# the catalog's approved skills, and person_skill rows. TeamService only
# ever calls these methods, never SQL directly.

from abc import ABC, abstractmethod
from typing import Optional

from sqlalchemy.orm import Session

from app.catalog.models import PersonSkill, Skill, SkillStatus
from app.myskills.models import Person


class TeamDAO(ABC):
    """What TeamService needs from storage. PostgresTeamDAO and
    InMemoryTeamDAO both implement this the same way."""

    @abstractmethod
    def find_person(self, person_id: int) -> Optional[Person]:
        ...

    @abstractmethod
    def list_direct_reports(self, manager_id: int) -> list[Person]:
        ...

    @abstractmethod
    def find_skill(self, skill_id: int) -> Optional[Skill]:
        ...

    @abstractmethod
    def list_approved_skills(self) -> list[Skill]:
        ...

    @abstractmethod
    def find_person_skill(self, person_id: int, skill_id: int) -> Optional[PersonSkill]:
        ...

    @abstractmethod
    def list_person_skills(self, person_id: int) -> list[PersonSkill]:
        ...

    @abstractmethod
    def save_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        ...

    @abstractmethod
    def update_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        ...


class InMemoryTeamDAO(TeamDAO):
    """Keeps people, skills and person_skill rows in plain lists instead of
    a database. Used by the unit tests for TeamService."""

    def __init__(self):
        self._people: list[Person] = []
        self._skills: list[Skill] = []
        self._next_skill_id = 1
        self._person_skills: list[PersonSkill] = []

    def find_person(self, person_id: int) -> Optional[Person]:
        return next((p for p in self._people if p.person_id == person_id), None)

    def list_direct_reports(self, manager_id: int) -> list[Person]:
        return [p for p in self._people if p.manager_person_id == manager_id]

    def find_skill(self, skill_id: int) -> Optional[Skill]:
        return next((s for s in self._skills if s.skill_id == skill_id), None)

    def list_approved_skills(self) -> list[Skill]:
        return [s for s in self._skills if s.status == SkillStatus.APPROVED.value]

    def find_person_skill(self, person_id: int, skill_id: int) -> Optional[PersonSkill]:
        return next(
            (
                ps
                for ps in self._person_skills
                if ps.person_id == person_id and ps.skill_id == skill_id
            ),
            None,
        )

    def list_person_skills(self, person_id: int) -> list[PersonSkill]:
        return [ps for ps in self._person_skills if ps.person_id == person_id]

    def save_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        self._person_skills.append(person_skill)
        return person_skill

    def update_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        # The object passed in is already the one stored in
        # self._person_skills (find_person_skill returns the same
        # instance), so there is nothing extra to do here.
        return person_skill

    def add_person(self, person_id: int, person_name: str, manager_person_id: Optional[int] = None) -> None:
        """Test helper: adds a person, optionally with a manager."""
        self._people.append(
            Person(person_id=person_id, person_name=person_name, manager_person_id=manager_person_id)
        )

    def add_skill(self, name: str, skill_type: str, status: str = SkillStatus.APPROVED.value) -> Skill:
        """Test helper: adds a catalog skill and returns it."""
        skill = Skill(skill_id=self._next_skill_id, skill_name=name, skill_type=skill_type, status=status)
        self._next_skill_id += 1
        self._skills.append(skill)
        return skill


class PostgresTeamDAO(TeamDAO):
    """Talks to the real person, skill and person_skill tables through SQLAlchemy."""

    def __init__(self, db: Session):
        self._db = db

    def find_person(self, person_id: int) -> Optional[Person]:
        return self._db.get(Person, person_id)

    def list_direct_reports(self, manager_id: int) -> list[Person]:
        return self._db.query(Person).filter(Person.manager_person_id == manager_id).all()

    def find_skill(self, skill_id: int) -> Optional[Skill]:
        return self._db.get(Skill, skill_id)

    def list_approved_skills(self) -> list[Skill]:
        return self._db.query(Skill).filter(Skill.status == SkillStatus.APPROVED.value).all()

    def find_person_skill(self, person_id: int, skill_id: int) -> Optional[PersonSkill]:
        return self._db.get(PersonSkill, (person_id, skill_id))

    def list_person_skills(self, person_id: int) -> list[PersonSkill]:
        return self._db.query(PersonSkill).filter(PersonSkill.person_id == person_id).all()

    def save_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        self._db.add(person_skill)
        self._db.commit()
        self._db.refresh(person_skill)
        return person_skill

    def update_person_skill(self, person_skill: PersonSkill) -> PersonSkill:
        self._db.commit()
        self._db.refresh(person_skill)
        return person_skill

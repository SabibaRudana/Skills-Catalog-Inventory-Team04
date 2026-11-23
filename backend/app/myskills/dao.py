# dao.py — talks to storage for people and their person_skill rows.
# MySkillsService only ever calls these methods, never SQL directly.
# Skill lookups go through the existing SkillDAO instead (reused as-is).

from abc import ABC, abstractmethod
from typing import Optional

from sqlalchemy.orm import Session

from app.catalog.models import PersonSkill
from app.myskills.models import Person


class PersonSkillDAO(ABC):
    """What MySkillsService needs from storage for people and their
    person_skill rows. PostgresPersonSkillDAO and InMemoryPersonSkillDAO
    both implement this the same way."""

    @abstractmethod
    def find_person(self, person_id: int) -> Optional[Person]:
        ...

    @abstractmethod
    def list_people(self) -> list[Person]:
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


class InMemoryPersonSkillDAO(PersonSkillDAO):
    """Keeps people and person_skill rows in plain lists instead of a
    database. Used by the unit tests for MySkillsService."""

    def __init__(self):
        self._people: list[Person] = []
        self._person_skills: list[PersonSkill] = []

    def find_person(self, person_id: int) -> Optional[Person]:
        return next((p for p in self._people if p.person_id == person_id), None)

    def list_people(self) -> list[Person]:
        return list(self._people)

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

    def add_person(self, person_id: int, person_name: str, is_admin: int = 0) -> None:
        """Test helper: adds a person so the service has someone to look up."""
        self._people.append(
            Person(person_id=person_id, person_name=person_name, is_admin=is_admin)
        )


class PostgresPersonSkillDAO(PersonSkillDAO):
    """Talks to the real person and person_skill tables through SQLAlchemy."""

    def __init__(self, db: Session):
        self._db = db

    def find_person(self, person_id: int) -> Optional[Person]:
        return self._db.get(Person, person_id)

    def list_people(self) -> list[Person]:
        return self._db.query(Person).order_by(Person.person_id).all()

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

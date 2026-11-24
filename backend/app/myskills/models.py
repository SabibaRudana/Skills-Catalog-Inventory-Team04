# models.py — the one model this feature adds: Person. Skill and
# PersonSkill already exist in app.catalog.models and are reused as-is.
#
# Shares the catalog feature's Base (same metadata), so this maps the
# existing "person" table without touching any catalog file.

from sqlalchemy import Column, ForeignKey, Integer, SmallInteger, String

from app.catalog.models import Base


class Person(Base):
    __tablename__ = "person"

    person_id = Column(Integer, primary_key=True)
    person_name = Column(String(200), nullable=False)
    is_admin = Column(SmallInteger, nullable=False, default=0)
    manager_person_id = Column(Integer, ForeignKey("person.person_id"), nullable=True)
    organization_id = Column(Integer, nullable=True)

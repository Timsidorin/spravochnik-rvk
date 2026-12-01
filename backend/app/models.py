import json
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, LargeBinary
from sqlalchemy.orm import deferred, relationship

from .database import Base


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, index=True)
    dn = Column(String, unique=True, index=True, nullable=False)
    parent_id = Column(
        Integer,
        ForeignKey("departments.id", ondelete="SET NULL"),
        nullable=True,
    )
    head_login = Column(String, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0)

    parent = relationship("Department", remote_side=[id], backref="children")
    employees = relationship(
        "Employee",
        back_populates="department",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Department {self.name}>"


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True)
    login = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    display_name = Column(String)
    email = Column(String)
    title = Column(String)

    department_id = Column(
        Integer,
        ForeignKey("departments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    manager_dn = Column(String)
    manager_login = Column(String)

    phone = Column(String)
    mobile = Column(String)
    ip_phone = Column(String)
    other_phone = Column(String)
    sip_line = Column(String)
    # Поля телефонов через запятую, которые админ правил вручную — импорт из AD их не трогает
    manual_phone_fields = Column(String, nullable=True)
    office = Column(String)
    city = Column(String)
    notes = Column(String)
    # JSON-список прямых подчинённых из AD directReports: [{"login","full_name","phone"}]
    subordinates_json = Column("subordinates", String)

    photo = deferred(Column(LargeBinary))
    dn = Column(String, unique=True, index=True)
    synced_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    department = relationship("Department", back_populates="employees")

    @property
    def manual(self) -> bool:
        """True для сотрудников, добавленных вручную (не из AD)."""
        return self.dn is None

    @property
    def subordinates(self) -> list[dict]:
        if not self.subordinates_json:
            return []
        try:
            return json.loads(self.subordinates_json)
        except (ValueError, TypeError):
            return []

    def __repr__(self) -> str:
        return f"<Employee {self.login}>"


class Admin(Base):
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True)
    login = Column(String, unique=True, index=True, nullable=False)
    added_by = Column(String, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class QuickContact(Base):
    __tablename__ = "quick_contacts"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)
"""Сборка EmployeeShort с подстановкой имени руководителя."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Employee
from .schemas import EmployeeShort


async def to_shorts(
    db: AsyncSession,
    emps: list[Employee],
    dept_names: dict[int, str] | None = None,
) -> list[EmployeeShort]:
    logins = {e.manager_login for e in emps if e.manager_login}
    names: dict[str, str] = {}
    if logins:
        rows = await db.execute(
            select(Employee.login, Employee.full_name).where(
                Employee.login.in_(logins)
            )
        )
        names = dict(rows.all())

    out = []
    for e in emps:
        item = EmployeeShort.model_validate(e)
        if dept_names is not None:
            item.department_name = dept_names.get(e.department_id)
        item.manager_name = names.get(e.manager_login or "")
        out.append(item)
    return out

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_optional_user, is_admin
from ..database import get_db
from ..employee_out import to_shorts
from ..models import Department, Employee
from ..schemas import EmployeeDepartmentInfo, EmployeeShort

router = APIRouter(prefix="/api/employees", tags=["employees"])


async def _find(db: AsyncSession, login: str) -> Employee | None:
    return (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()


@router.get("/{login}", response_model=EmployeeShort)
async def get_employee(
    login: str,
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_optional_user),
):
    emp = await _find(db, login)
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    item = (await to_shorts(db, [emp]))[0]
    if not user or not await is_admin(db, user["sub"]):
        item.notes = None
    return item


@router.get("/{login}/department", response_model=EmployeeDepartmentInfo)
async def get_employee_department(login: str, db: AsyncSession = Depends(get_db)):
    emp = await _find(db, login)
    dept = await db.get(Department, emp.department_id) if emp and emp.department_id else None
    if not dept:
        return EmployeeDepartmentInfo()
    return EmployeeDepartmentInfo(department_id=dept.id, name=dept.name)


@router.get("/{login}/photo")
async def get_employee_photo(login: str, db: AsyncSession = Depends(get_db)):
    photo = (
        await db.execute(select(Employee.photo).where(Employee.login == login))
    ).scalar_one_or_none()
    if not photo:
        raise HTTPException(status_code=404, detail="Фото не найдено")
    return Response(
        content=photo,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=300"},
    )

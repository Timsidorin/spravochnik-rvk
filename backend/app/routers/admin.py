import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..ad_import import MANUAL_DN_PREFIX, import_from_ad
from ..ad_write import set_photo, set_telephone
from ..config import normalize_login
from ..photos import prepare_photo
from ..auth import require_admin
from ..database import get_db
from ..models import Department, Employee
from ..phones import AD_PHONE_ATTRS, dump_manual_fields, manual_fields, normalize_phone
from ..schemas import (
    DepartmentFlat,
    DepartmentIn,
    DepartmentOrder,
    DepartmentUpdate,
    DirectoryAdmin,
    EmployeeIn,
    EmployeeShort,
    EmployeeUpdate,
    ImportResult,
    PhoneUpdate,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _dept_flat(d: Department) -> DepartmentFlat:
    return DepartmentFlat(
        id=d.id,
        name=d.name,
        parent_id=d.parent_id,
        manual=(d.dn or "").startswith(MANUAL_DN_PREFIX),
    )


def _is_manual_dept(d: Department) -> bool:
    return (d.dn or "").startswith(MANUAL_DN_PREFIX)


def _is_manual_emp(e: Employee) -> bool:
    return e.dn is None


async def _get_dept(db: AsyncSession, dept_id: int) -> Department:
    dept = await db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Отдел не найден")
    return dept


@router.get("/directory", response_model=DirectoryAdmin)
async def directory(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    """Плоский список отделов и ручных сотрудников для админ-форм."""
    depts = (
        await db.execute(select(Department).order_by(Department.name))
    ).scalars().all()
    emps = (
        await db.execute(
            select(Employee)
            .where(Employee.dn.is_(None))
            .order_by(Employee.full_name)
        )
    ).scalars().all()
    dept_names = {d.id: d.name for d in depts}
    out = []
    for e in emps:
        item = EmployeeShort.model_validate(e)
        item.department_name = dept_names.get(e.department_id)
        out.append(item)
    return DirectoryAdmin(
        departments=[_dept_flat(d) for d in depts],
        employees=out,
    )


@router.post("/departments", response_model=DepartmentFlat, status_code=201)
async def create_department(
    payload: DepartmentIn,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    if payload.parent_id is not None:
        await _get_dept(db, payload.parent_id)
    dept = Department(
        name=payload.name,
        dn=f"{MANUAL_DN_PREFIX}{uuid.uuid4().hex}",
        parent_id=payload.parent_id,
    )
    db.add(dept)
    await db.commit()
    await db.refresh(dept)
    log.info("Ручной отдел создан (%s): %s", user.get("sub"), dept.name)
    return _dept_flat(dept)


@router.put("/departments/{dept_id}", response_model=DepartmentFlat)
async def update_department(
    dept_id: int,
    payload: DepartmentUpdate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    dept = await _get_dept(db, dept_id)
    if not _is_manual_dept(dept):
        raise HTTPException(status_code=409, detail="Отдел синхронизируется из AD")

    fields = payload.model_fields_set
    if "name" in fields and payload.name:
        dept.name = payload.name
    if "parent_id" in fields:
        parent_id = payload.parent_id
        if parent_id is not None:
            if parent_id == dept.id:
                raise HTTPException(status_code=409, detail="Отдел не может быть родителем самого себя")
            parent = await _get_dept(db, parent_id)
            # Проверка на цикл: поднимаемся по цепочке родителей
            cursor = parent
            while cursor is not None:
                if cursor.id == dept.id:
                    raise HTTPException(status_code=409, detail="Нельзя переместить отдел внутрь самого себя")
                cursor = await db.get(Department, cursor.parent_id) if cursor.parent_id else None
        dept.parent_id = parent_id

    await db.commit()
    await db.refresh(dept)
    log.info("Ручной отдел обновлён (%s): id=%s", user.get("sub"), dept_id)
    return _dept_flat(dept)


@router.delete("/departments/{dept_id}", status_code=204)
async def delete_department(
    dept_id: int,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    dept = await _get_dept(db, dept_id)
    if not _is_manual_dept(dept):
        raise HTTPException(status_code=409, detail="Отдел синхронизируется из AD")
    # Сотрудников не удаляем — снимаем привязку к отделу
    await db.execute(
        update(Employee)
        .where(Employee.department_id == dept.id)
        .values(department_id=None)
    )
    await db.delete(dept)
    await db.commit()
    log.info("Ручной отдел удалён (%s): %s", user.get("sub"), dept.name)
    return Response(status_code=204)


def _apply_employee_fields(emp: Employee, data: dict) -> None:
    for field in AD_PHONE_ATTRS:
        if field in data:
            setattr(emp, field, normalize_phone(data.pop(field)))
    for field, value in data.items():
        setattr(emp, field, value)
    emp.manual_phone_fields = dump_manual_fields(manual_fields(emp))


@router.post("/employees", response_model=EmployeeShort, status_code=201)
async def create_employee(
    payload: EmployeeIn,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    login = normalize_login(payload.login)
    exists = await db.scalar(
        select(Employee.id).where(func.lower(Employee.login) == login)
    )
    if exists:
        raise HTTPException(status_code=409, detail=f"Сотрудник {login} уже есть в справочнике")
    if payload.department_id is not None:
        await _get_dept(db, payload.department_id)

    data = payload.model_dump(exclude={"login"})
    emp = Employee(login=login, dn=None)
    _apply_employee_fields(emp, data)
    db.add(emp)
    await db.commit()
    await db.refresh(emp)
    log.info("Ручной сотрудник создан (%s): %s", user.get("sub"), login)
    return EmployeeShort.model_validate(emp)


@router.put("/employees/{login}", response_model=EmployeeShort)
async def update_employee(
    login: str,
    payload: EmployeeUpdate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    emp = (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if not _is_manual_emp(emp):
        raise HTTPException(status_code=409, detail="Сотрудник синхронизируется из AD")

    data = payload.model_dump(exclude_unset=True)
    if "department_id" in data and data["department_id"] is not None:
        await _get_dept(db, data["department_id"])
    _apply_employee_fields(emp, data)
    await db.commit()
    await db.refresh(emp)
    log.info("Ручной сотрудник обновлён (%s): %s", user.get("sub"), login)
    return EmployeeShort.model_validate(emp)


@router.delete("/employees/{login}", status_code=204)
async def delete_employee(
    login: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    emp = (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if not _is_manual_emp(emp):
        raise HTTPException(status_code=409, detail="Сотрудник синхронизируется из AD")
    await db.delete(emp)
    await db.commit()
    log.info("Ручной сотрудник удалён (%s): %s", user.get("sub"), login)
    return Response(status_code=204)


@router.post("/import", response_model=ImportResult)
async def trigger_import(
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    try:
        result = await import_from_ad(db)
    except Exception:
        await db.rollback()
        log.exception("Ошибка импорта из AD (запустил %s)", user.get("sub"))
        raise HTTPException(
            status_code=500,
            detail="Ошибка импорта из AD, подробности в журнале сервера",
        )

    log.info("Импорт из AD выполнен (%s): %s", user.get("sub"), result)
    return ImportResult(**result)


@router.put("/departments/order")
async def reorder_departments(
    payload: DepartmentOrder,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    depts = (
        await db.execute(select(Department).where(Department.id.in_(payload.ids)))
    ).scalars().all()
    if len(depts) != len(set(payload.ids)):
        raise HTTPException(status_code=404, detail="Отдел не найден")
    if any(d.parent_id != payload.parent_id for d in depts):
        raise HTTPException(
            status_code=409,
            detail="Отделы должны быть на одном уровне иерархии",
        )

    order = {dept_id: i for i, dept_id in enumerate(payload.ids)}
    for d in depts:
        d.sort_order = order[d.id]

    await db.commit()
    log.info("Порядок отделов обновлён (%s): parent=%s ids=%s", user.get("sub"), payload.parent_id, payload.ids)
    return {"ok": True}


@router.put("/employees/{login}/phones", response_model=EmployeeShort)
async def update_phones(
    login: str,
    payload: PhoneUpdate,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    emp = (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    data = payload.model_dump(exclude_unset=True)

    # Рабочий номер сразу пишем в AD; локально ничего не меняем, если запись не удалась.
    # У ручных сотрудников (без привязки к AD) номер хранится только локально.
    if "phone" in data and emp.dn:
        try:
            await asyncio.to_thread(
                set_telephone, emp.dn, (data["phone"] or "").strip() or None
            )
        except Exception:
            log.exception("Не удалось записать номер %s в AD (%s)", login, user.get("sub"))
            raise HTTPException(
                status_code=502,
                detail="Не удалось записать номер в AD, проверьте права учётной записи и логи сервера",
            )

    emp.manual_phone_fields = dump_manual_fields(
        manual_fields(emp) | (set(data) - ({"phone"} if emp.dn else set()))
    )
    for field, value in data.items():
        setattr(emp, field, normalize_phone(value))

    await db.commit()
    log.info("Телефоны %s обновлены (%s): %s", login, user.get("sub"), data)
    return EmployeeShort.model_validate(emp)


@router.put("/employees/{login}/photo", response_model=EmployeeShort)
async def upload_photo(
    login: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    emp = (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    raw = await request.body()
    try:
        photo = prepare_photo(raw)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # У ручных сотрудников фото хранится только локально
    if emp.dn:
        try:
            await asyncio.to_thread(set_photo, emp.dn, photo)
        except Exception:
            log.exception("Не удалось записать фото %s в AD (%s)", login, user.get("sub"))
            raise HTTPException(
                status_code=502,
                detail="Не удалось записать фото в AD, проверьте права учётной записи",
            )

    emp.photo = photo
    await db.commit()
    log.info("Фото %s обновлено (%s)", login, user.get("sub"))
    return EmployeeShort.model_validate(emp)


@router.delete("/employees/{login}/photo", status_code=204)
async def delete_photo(
    login: str,
    db: AsyncSession = Depends(get_db),
    user: dict = Depends(require_admin),
):
    emp = (
        await db.execute(select(Employee).where(Employee.login == login))
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    if emp.dn:
        try:
            await asyncio.to_thread(set_photo, emp.dn, None)
        except Exception:
            log.exception("Не удалось удалить фото %s из AD (%s)", login, user.get("sub"))
            raise HTTPException(status_code=502, detail="Не удалось удалить фото из AD")

    emp.photo = None
    await db.commit()
    log.info("Фото %s удалено (%s)", login, user.get("sub"))
    return Response(status_code=204)

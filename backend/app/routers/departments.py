from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import get_optional_user, is_admin
from ..database import get_db
from ..models import Department, Employee
from ..schemas import DepartmentNode, DepartmentDetail, EmployeeShort, SearchResult

router = APIRouter(prefix="/api/departments", tags=["departments"])

PINNED_DEPARTMENT = "администрация"


def _is_manual_dept(d: Department) -> bool:
    return (d.dn or "").startswith("manual:")


async def _employee_counts(db: AsyncSession) -> dict[int, int]:
    rows = await db.execute(
        select(Employee.department_id, func.count(Employee.id))
        .where(Employee.department_id.isnot(None))
        .group_by(Employee.department_id)
    )
    return dict(rows.all())


@router.get("/tree", response_model=list[DepartmentNode])
async def get_tree(db: AsyncSession = Depends(get_db)):
    depts = list(
        (
            await db.execute(
                select(Department).order_by(
                    Department.sort_order, func.lower(Department.name)
                )
            )
        ).scalars().all()
    )
    # «Администрация» всегда первая в своём уровне дерева
    depts.sort(
        key=lambda d: (
            d.name.strip().lower() != PINNED_DEPARTMENT,
            d.sort_order,
            d.name.lower(),
        )
    )
    counts = await _employee_counts(db)

    nodes: dict[int, dict] = {}
    for d in depts:
        nodes[d.id] = {
            "id": d.id,
            "name": d.name,
            "parent_id": d.parent_id,
            "head_login": d.head_login,
            "employees_count": counts.get(d.id, 0),
            "manual": _is_manual_dept(d),
            "children": [],
        }

    roots: list[dict] = []
    for node in nodes.values():
        if node["parent_id"] and node["parent_id"] in nodes:
            nodes[node["parent_id"]]["children"].append(node)
        else:
            roots.append(node)

    return roots


_EN_RU_LAYOUT = str.maketrans(
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.`",
    "йцукенгшщзхъфывапролджэячсмитьбюё",
)
_RU_EN_LAYOUT = str.maketrans(
    "йцукенгшщзхъфывапролджэячсмитьбюё",
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.`",
)


def _search_variants(needle: str) -> list[str]:
    variants = {needle}
    if needle.isascii():
        variants.add(needle.translate(_EN_RU_LAYOUT))
    else:
        variants.add(needle.translate(_RU_EN_LAYOUT))
    return list(variants)


@router.get("/search", response_model=SearchResult)
async def search(
    q: str = Query(max_length=100),
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_optional_user),
):
    needle = q.strip().lower()
    if not needle:
        return SearchResult()
    needles = _search_variants(needle)

    def match(column):
        return or_(
            *(func.lower(column).contains(n, autoescape=True) for n in needles)
        )

    searchable = (
        Employee.full_name,
        Employee.login,
        Employee.email,
        Employee.phone,
        Employee.mobile,
        Employee.ip_phone,
        Employee.other_phone,
        Employee.title,
    )
    employees = (
        await db.execute(
            select(Employee)
            .where(or_(*(match(c) for c in searchable)))
            .order_by(Employee.full_name)
            .limit(50)
        )
    ).scalars().all()

    departments = (
        await db.execute(
            select(Department)
            .where(match(Department.name))
            .order_by(Department.name)
            .limit(20)
        )
    ).scalars().all()

    dept_counts = await _employee_counts(db)
    dept_names = dict(
        (await db.execute(select(Department.id, Department.name))).all()
    )

    can_see_notes = user is not None and await is_admin(db, user["sub"])
    out = []
    for e in employees:
        item = EmployeeShort.model_validate(e)
        item.department_name = dept_names.get(e.department_id)
        if not can_see_notes:
            item.notes = None
        out.append(item)

    return SearchResult(
        employees=out,
        departments=[
            DepartmentNode(
                id=d.id,
                name=d.name,
                head_login=d.head_login,
                employees_count=dept_counts.get(d.id, 0),
                manual=_is_manual_dept(d),
            )
            for d in departments
        ],
    )


@router.get("/{dept_id}", response_model=DepartmentDetail)
async def get_department(
    dept_id: int,
    db: AsyncSession = Depends(get_db),
    user: dict | None = Depends(get_optional_user),
):
    dept = await db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Отдел не найден")

    all_emps = (
        await db.execute(
            select(Employee)
            .where(Employee.department_id == dept.id)
            .order_by(Employee.full_name)
        )
    ).scalars().all()

    can_see_notes = user is not None and await is_admin(db, user["sub"])

    def to_short(e: Employee) -> EmployeeShort:
        item = EmployeeShort.model_validate(e)
        if not can_see_notes:
            item.notes = None
        return item

    head = next((e for e in all_emps if e.login == dept.head_login), None)
    others = [e for e in all_emps if e is not head]

    return DepartmentDetail(
        id=dept.id,
        name=dept.name,
        parent_id=dept.parent_id,
        head_login=dept.head_login,
        manual=_is_manual_dept(dept),
        head=to_short(head) if head else None,
        employees=[to_short(e) for e in others],
    )
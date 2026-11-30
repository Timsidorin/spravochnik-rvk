import os, asyncio, tempfile

os.environ.setdefault("AD_SERVER", "ldaps://x")
os.environ.setdefault("AD_USER", "x")
os.environ.setdefault("AD_PASSWORD", "x")
os.environ.setdefault("AD_SEARCH_BASE", "x")
os.environ.setdefault("JWT_SECRET", "x" * 40)

fd, path = tempfile.mkstemp(suffix=".db")
os.close(fd)
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{path}"

from httpx import AsyncClient, ASGITransport
from app.main import app, _add_missing_columns
from app.database import AsyncSessionLocal, Base, engine
from app.models import Employee, Department, Admin
from app.auth import create_token


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_missing_columns)
    async with AsyncSessionLocal() as s:
        s.add(Department(id=1, name="IT", dn="OU=IT,DC=x"))
        s.add(Employee(login="ivanov", full_name="Иванов", department_id=1, notes="KOMS-235"))
        s.add(Admin(login="petrov", added_by="t.sidorin"))
        await s.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/api/departments/1")
        print("guest dept:", r.json()["employees"][0].get("notes"))

        t_admin = create_token("petrov")
        h = {"Authorization": f"Bearer {t_admin}"}
        r = await c.get("/api/departments/1", headers=h)
        print("db-admin dept:", r.json()["employees"][0].get("notes"))
        r = await c.get("/api/employees/ivanov", headers=h)
        print("db-admin emp:", r.json().get("notes"))
        r = await c.get("/api/departments/search?q=иванов", headers=h)
        print("db-admin search:", r.json()["employees"][0].get("notes"))

        t_user = create_token("sidorov")
        r = await c.get("/api/departments/1", headers={"Authorization": f"Bearer {t_user}"})
        print("plain user dept:", r.json()["employees"][0].get("notes"))

    os.unlink(path)


asyncio.run(main())

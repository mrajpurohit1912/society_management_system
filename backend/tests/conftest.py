import os

os.environ.setdefault("EMAIL_PROVIDER", "console")
os.environ.setdefault("OTEL_ENABLED", "false")

import pytest
from app.core.database import Base, get_db_session
from app.main import app
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:")
engine_kwargs: dict = {"echo": False}
if TEST_DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # asyncpg connections are bound to the event loop that created them;
    # NullPool prevents reusing connections across per-test / TestClient loops.
    engine_kwargs["poolclass"] = pool.NullPool

test_engine = create_async_engine(TEST_DATABASE_URL, **engine_kwargs)

TestSessionLocal = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest.fixture(autouse=True)
async def setup_test_database():
    app.dependency_overrides[get_db_session] = override_get_db_session
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides[get_db_session] = override_get_db_session


async def override_get_db_session():
    async with TestSessionLocal() as session:
        yield session


@pytest.fixture
async def db_session():
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db_session] = override_get_db_session

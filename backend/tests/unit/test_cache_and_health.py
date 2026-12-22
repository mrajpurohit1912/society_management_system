import hashlib
import hmac
import time
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.core.cache import RedisService
from app.core.database import get_db_session
from app.core.providers.cache.adapters.memory import InMemoryCacheProvider
from app.core.providers.cache.adapters.redis import RedisCacheProvider
from app.core.providers.cache.factory import CacheProviderFactory
from app.core.providers.email.adapters.sendgrid import SendGridEmailProvider
from app.main import app
from app.payments.gateways.razorpay import RazorpayGateway
from app.societies.schemas import (
    FloorCreate,
    FloorUpdate,
    SocietyUpdate,
    UnitCreate,
    UnitUpdate,
)
from app.societies.services.floor_service import FloorService
from app.societies.services.society_service import SocietyService
from app.societies.services.unit_service import UnitService
from fastapi import HTTPException
from fastapi.testclient import TestClient


def test_root_and_health_endpoints():
    client = TestClient(app)

    root_res = client.get("/")
    assert root_res.status_code == 200
    assert "running" in root_res.json()["message"].lower()

    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock(return_value=None)
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_cm

    with patch("app.main.engine", mock_engine):
        health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json() == {"status": "ok"}
    mock_conn.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_in_memory_cache_provider_lifecycle():
    cache = InMemoryCacheProvider()

    assert await cache.verify_otp("+919999999999", "123456") is False

    await cache.set_otp("+919999999999", "123456", ttl_seconds=60)
    assert await cache.verify_otp("+919999999999", "123456") is True
    assert await cache.verify_otp("+919999999999", "000000") is False

    await cache.invalidate_otp("+919999999999")
    assert await cache.verify_otp("+919999999999", "123456") is False

    await cache.set_otp("+918888888888", "654321", ttl_seconds=1)
    cache._store["otp:+918888888888"] = ("654321", time.time() - 5)
    assert await cache.verify_otp("+918888888888", "654321") is False


@pytest.mark.asyncio
async def test_redis_cache_provider_lifecycle():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=["123456", "999999", None])

    with patch(
        "app.core.providers.cache.adapters.redis.redis.from_url",
        return_value=mock_client,
    ):
        provider = RedisCacheProvider("redis://localhost:6379/0")

    await provider.set_otp("+919999999999", "123456", ttl_seconds=120)
    mock_client.setex.assert_awaited_once_with("otp:+919999999999", 120, "123456")

    assert await provider.verify_otp("+919999999999", "123456") is True
    assert await provider.verify_otp("+919999999999", "123456") is False
    assert await provider.verify_otp("+919999999999", "123456") is False

    await provider.invalidate_otp("+919999999999")
    mock_client.delete.assert_awaited_once_with("otp:+919999999999")


@pytest.mark.asyncio
async def test_cache_provider_factory_and_service():
    original_instance = CacheProviderFactory._instance
    try:
        CacheProviderFactory._instance = None
        provider = CacheProviderFactory.get_provider("memory")
        assert isinstance(provider, InMemoryCacheProvider)
        assert CacheProviderFactory.get_provider("redis") is provider

        CacheProviderFactory._instance = None
        with patch(
            "app.core.providers.cache.factory.RedisCacheProvider",
            side_effect=RuntimeError("redis down"),
        ):
            fallback = CacheProviderFactory.get_provider("redis")
            assert isinstance(fallback, InMemoryCacheProvider)

        CacheProviderFactory._instance = None
        mock_redis = MagicMock(spec=RedisCacheProvider)
        with patch(
            "app.core.providers.cache.factory.RedisCacheProvider",
            return_value=mock_redis,
        ):
            assert CacheProviderFactory.get_provider("redis") is mock_redis

        CacheProviderFactory._instance = None
        service = RedisService()
        await service.set_otp("+917777777777", "111222", ttl_seconds=60)
        assert await service.verify_otp("+917777777777", "111222") is True
        await service.invalidate_otp("+917777777777")
        assert await service.verify_otp("+917777777777", "111222") is False
    finally:
        CacheProviderFactory._instance = original_instance


@pytest.mark.asyncio
async def test_razorpay_gateway_fallback_and_signature():
    with (
        patch("app.payments.gateways.razorpay.settings.RAZORPAY_KEY_ID", None),
        patch("app.payments.gateways.razorpay.settings.RAZORPAY_KEY_SECRET", None),
    ):
        gateway = RazorpayGateway()
        assert gateway.is_configured is False

        order = await gateway.create_order(500.0, receipt="rcpt-1")
        assert order["amount"] == 500.0

        refund = await gateway.process_refund("pay_123", amount=250.0)
        assert refund["status"] == "processed"

        assert await gateway.verify_signature("ord_1", "pay_1", "sig") is True

    with (
        patch("app.payments.gateways.razorpay.settings.RAZORPAY_KEY_ID", "rzp_test_1"),
        patch(
            "app.payments.gateways.razorpay.settings.RAZORPAY_KEY_SECRET", "test_secret"
        ),
    ):
        configured = RazorpayGateway()
        assert configured.is_configured is True

        expected_sig = hmac.new(
            b"test_secret", b"ord_1|pay_1", hashlib.sha256
        ).hexdigest()
        assert await configured.verify_signature("ord_1", "pay_1", expected_sig) is True
        assert await configured.verify_signature("ord_1", "pay_1", "bad_sig") is False

        order = await configured.create_order(100.0, receipt="rcpt-2")
        assert order["amount"] == 100.0
        with pytest.raises(ValueError, match="Razorpay refund failed"):
            await configured.process_refund("pay_2", amount=50.0)


@pytest.mark.asyncio
async def test_society_service_update_society():
    mock_db = AsyncMock()
    mock_repo = AsyncMock()
    soc_id = uuid.uuid4()
    society = MagicMock(id=soc_id, name="Old Name", city="Mumbai")
    mock_repo.get_society.return_value = society

    service = SocietyService(mock_db)
    service.repo = mock_repo

    updated = await service.update_society(soc_id, SocietyUpdate(name="New Name"))
    assert updated.name == "New Name"
    assert updated.city == "Mumbai"


def test_sendgrid_email_provider_methods():
    provider = SendGridEmailProvider(
        "sg_key", "no-reply@example.com", "https://app.test"
    )
    assert provider.send_email("u@example.com", "Hi", "<p>Hi</p>") is True
    assert (
        provider.send_resident_verification_email("u@example.com", "A", "tok") is True
    )
    assert (
        provider.send_admin_activation_email("u@example.com", "A", "Soc", "tok") is True
    )
    assert (
        provider.send_membership_approval_email("u@example.com", "A", "Soc", "101")
        is True
    )
    assert (
        provider.send_membership_rejection_email("u@example.com", "A", "Soc", "dup")
        is True
    )
    assert provider.send_society_lead_confirmation("u@example.com", "A", "Org") is True


@pytest.mark.asyncio
async def test_get_db_session_yield_and_rollback():
    mock_session = AsyncMock()
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    with patch("app.core.database.AsyncSessionLocal", return_value=mock_cm):
        gen = get_db_session()
        session = await gen.__anext__()
        assert session is mock_session
        with pytest.raises(StopAsyncIteration):
            await gen.__anext__()
        mock_session.close.assert_awaited_once()

    mock_session.reset_mock()
    with patch("app.core.database.AsyncSessionLocal", return_value=mock_cm):
        gen = get_db_session()
        await gen.__anext__()
        with pytest.raises(RuntimeError, match="boom"):
            await gen.athrow(RuntimeError("boom"))
        mock_session.rollback.assert_awaited_once()
        mock_session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_payment_repository_collection_summary(db_session):
    from app.payments.repository import PaymentRepository

    repo = PaymentRepository(db_session)
    summary = await repo.get_collection_summary(uuid.uuid4())
    assert summary == {
        "total_invoiced": 0.0,
        "total_collected": 0.0,
        "total_pending": 0.0,
        "pending_approval_count": 0,
    }


@pytest.mark.asyncio
async def test_unit_and_floor_service_crud_and_guards():
    mock_db = AsyncMock()
    mock_repo = AsyncMock()
    building_id = uuid.uuid4()
    other_building_id = uuid.uuid4()
    floor_id = uuid.uuid4()
    other_floor_id = uuid.uuid4()
    unit_id = uuid.uuid4()

    floor_svc = FloorService(mock_db)
    floor_svc.repo = mock_repo

    mock_repo.get_building.return_value = None
    with pytest.raises(HTTPException, match="Parent building not found"):
        await floor_svc.create_floor(building_id, FloorCreate(floor_number=1))

    mock_repo.get_floor.return_value = None
    with pytest.raises(HTTPException, match="Floor not found"):
        await floor_svc.get_floor(floor_id)

    mock_repo.list_floors.return_value = []
    assert await floor_svc.list_floors(building_id) == []

    floor_obj = MagicMock(id=floor_id, building_id=building_id, floor_number=1)
    mock_repo.get_floor.return_value = floor_obj
    updated_floor = await floor_svc.update_floor(
        building_id, floor_id, FloorUpdate(floor_name="First")
    )
    assert updated_floor.floor_name == "First"
    with pytest.raises(HTTPException, match="does not belong"):
        await floor_svc.update_floor(other_building_id, floor_id, FloorUpdate())
    with pytest.raises(HTTPException, match="does not belong"):
        await floor_svc.delete_floor(other_building_id, floor_id)
    await floor_svc.delete_floor(building_id, floor_id)
    mock_repo.delete_floor.assert_awaited_once_with(floor_obj)

    unit_svc = UnitService(mock_db)
    unit_svc.repo = mock_repo

    mock_repo.get_floor.return_value = None
    with pytest.raises(HTTPException, match="Parent floor not found"):
        await unit_svc.create_unit(floor_id, UnitCreate(unit_number="101"))

    mock_repo.get_floor.return_value = floor_obj
    mock_repo.get_unit_by_number.return_value = MagicMock()
    with pytest.raises(HTTPException, match="already exists"):
        await unit_svc.create_unit(floor_id, UnitCreate(unit_number="101"))

    mock_repo.get_unit.return_value = None
    with pytest.raises(HTTPException, match="Unit not found"):
        await unit_svc.get_unit(unit_id)

    mock_repo.list_units.return_value = []
    assert await unit_svc.list_units(floor_id) == []

    unit_obj = MagicMock(id=unit_id, floor_id=floor_id, unit_number="101")
    mock_repo.get_unit.return_value = unit_obj
    updated_unit = await unit_svc.update_unit(
        floor_id, unit_id, UnitUpdate(unit_number="102")
    )
    assert updated_unit.unit_number == "102"
    with pytest.raises(HTTPException, match="does not belong"):
        await unit_svc.update_unit(other_floor_id, unit_id, UnitUpdate())
    with pytest.raises(HTTPException, match="does not belong"):
        await unit_svc.delete_unit(other_floor_id, unit_id)
    await unit_svc.delete_unit(floor_id, unit_id)
    mock_repo.delete_unit.assert_awaited_once_with(unit_obj)

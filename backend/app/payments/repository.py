import uuid
from typing import Any

from app.authentication.models import UserModel
from app.payments.models import (
    InvoiceStatus,
    MaintenanceInvoiceModel,
    PaymentModel,
    PaymentReceiptModel,
    PaymentStatus,
)
from app.societies.models import (
    FloorModel,
    UnitModel,
    UnitResidentModel,
    UserSocietyRoleModel,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class PaymentRepository:
    """
    Data Access Layer (Repository Pattern) for Payments & Maintenance Billing.
    Encapsulates all database operations using SQLAlchemy 2.0 Async Session.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    def _eager_load_invoice_options(self):
        return [
            selectinload(MaintenanceInvoiceModel.society),
            selectinload(MaintenanceInvoiceModel.unit)
            .selectinload(UnitModel.floor)
            .selectinload(FloorModel.building),
            selectinload(MaintenanceInvoiceModel.unit)
            .selectinload(UnitModel.residents)
            .selectinload(UnitResidentModel.user)
            .selectinload(UserModel.credentials),
            selectinload(MaintenanceInvoiceModel.payments),
        ]

    # ---------------------------------------------------------
    # Invoices
    # ---------------------------------------------------------

    async def create_invoice(
        self, invoice: MaintenanceInvoiceModel
    ) -> MaintenanceInvoiceModel:
        self.db.add(invoice)
        await self.db.flush()
        return invoice

    async def bulk_create_invoices(
        self, invoices: list[MaintenanceInvoiceModel]
    ) -> list[MaintenanceInvoiceModel]:
        self.db.add_all(invoices)
        await self.db.flush()
        return invoices

    async def get_invoice_by_id(
        self, invoice_id: uuid.UUID
    ) -> MaintenanceInvoiceModel | None:
        stmt = (
            select(MaintenanceInvoiceModel)
            .where(MaintenanceInvoiceModel.id == invoice_id)
            .options(*self._eager_load_invoice_options())
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_invoice_by_unit_and_period(
        self, unit_id: uuid.UUID, billing_period: str
    ) -> MaintenanceInvoiceModel | None:
        stmt = select(MaintenanceInvoiceModel).where(
            MaintenanceInvoiceModel.unit_id == unit_id,
            MaintenanceInvoiceModel.billing_period == billing_period,
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_invoices_by_society(
        self,
        society_id: uuid.UUID,
        unit_id: uuid.UUID | None = None,
        status: str | None = None,
        billing_period: str | None = None,
    ) -> list[MaintenanceInvoiceModel]:
        stmt = (
            select(MaintenanceInvoiceModel)
            .where(MaintenanceInvoiceModel.society_id == society_id)
            .options(*self._eager_load_invoice_options())
            .order_by(MaintenanceInvoiceModel.created_at.desc())
        )
        if unit_id:
            stmt = stmt.where(MaintenanceInvoiceModel.unit_id == unit_id)
        if status:
            stmt = stmt.where(MaintenanceInvoiceModel.status == status)
        if billing_period:
            stmt = stmt.where(MaintenanceInvoiceModel.billing_period == billing_period)

        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def list_invoices_by_unit(
        self, unit_id: uuid.UUID
    ) -> list[MaintenanceInvoiceModel]:
        stmt = (
            select(MaintenanceInvoiceModel)
            .where(MaintenanceInvoiceModel.unit_id == unit_id)
            .options(*self._eager_load_invoice_options())
            .order_by(MaintenanceInvoiceModel.created_at.desc())
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def get_unit_residents_map(
        self, society_id: uuid.UUID
    ) -> dict[uuid.UUID, dict[str, Any]]:
        """Maps unit_id to user info from UserSocietyRoleModel for units in society."""
        query = (
            select(UserSocietyRoleModel)
            .options(
                selectinload(UserSocietyRoleModel.user).selectinload(
                    UserModel.credentials
                )
            )
            .where(
                UserSocietyRoleModel.society_id == society_id,
                UserSocietyRoleModel.unit_id.is_not(None),
            )
        )
        res = await self.db.execute(query)
        mapping: dict[uuid.UUID, dict[str, Any]] = {}
        for role in res.scalars().all():
            if role.unit_id and role.unit_id not in mapping and role.user:
                email = None
                phone = None
                if role.user.credentials:
                    for c in role.user.credentials:
                        if not email and (
                            c.provider in ("email", "google") or "@" in c.identifier
                        ):
                            email = c.identifier
                        elif not phone and (
                            c.provider == "phone"
                            or c.identifier.replace("+", "").replace(" ", "").isdigit()
                        ):
                            phone = c.identifier
                mapping[role.unit_id] = {
                    "resident_name": f"{role.user.first_name} {role.user.last_name}".strip(),
                    "resident_email": email,
                    "resident_phone": phone,
                    "residency_type": role.role,
                }
        return mapping

    async def update_invoice(
        self, invoice: MaintenanceInvoiceModel
    ) -> MaintenanceInvoiceModel:
        await self.db.flush()
        return invoice

    # ---------------------------------------------------------
    # Payments
    # ---------------------------------------------------------

    async def create_payment(self, payment: PaymentModel) -> PaymentModel:
        self.db.add(payment)
        await self.db.flush()
        return payment

    async def get_payment_by_id(self, payment_id: uuid.UUID) -> PaymentModel | None:
        stmt = (
            select(PaymentModel)
            .where(PaymentModel.id == payment_id)
            .options(
                selectinload(PaymentModel.invoice),
                selectinload(PaymentModel.receipt),
                selectinload(PaymentModel.user).selectinload(UserModel.credentials),
            )
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_payments_by_society(
        self, society_id: uuid.UUID, status: str | None = None
    ) -> list[PaymentModel]:
        stmt = (
            select(PaymentModel)
            .where(PaymentModel.society_id == society_id)
            .order_by(PaymentModel.created_at.desc())
        )
        if status:
            stmt = stmt.where(PaymentModel.status == status)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def list_payments_by_unit(self, unit_id: uuid.UUID) -> list[PaymentModel]:
        stmt = (
            select(PaymentModel)
            .where(PaymentModel.unit_id == unit_id)
            .order_by(PaymentModel.created_at.desc())
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def list_pending_approvals(self, society_id: uuid.UUID) -> list[PaymentModel]:
        stmt = (
            select(PaymentModel)
            .where(
                PaymentModel.society_id == society_id,
                PaymentModel.status == PaymentStatus.PENDING_APPROVAL.value,
            )
            .options(
                selectinload(PaymentModel.user).selectinload(UserModel.credentials),
                selectinload(PaymentModel.invoice)
                .selectinload(MaintenanceInvoiceModel.unit)
                .selectinload(UnitModel.floor)
                .selectinload(FloorModel.building),
            )
            .order_by(PaymentModel.created_at.asc())
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def update_payment(self, payment: PaymentModel) -> PaymentModel:
        await self.db.flush()
        return payment

    # ---------------------------------------------------------
    # Receipts
    # ---------------------------------------------------------

    async def create_receipt(self, receipt: PaymentReceiptModel) -> PaymentReceiptModel:
        self.db.add(receipt)
        await self.db.flush()
        return receipt

    async def get_receipt_by_payment_id(
        self, payment_id: uuid.UUID
    ) -> PaymentReceiptModel | None:
        stmt = select(PaymentReceiptModel).where(
            PaymentReceiptModel.payment_id == payment_id
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_receipt_by_number(
        self, receipt_number: str
    ) -> PaymentReceiptModel | None:
        stmt = select(PaymentReceiptModel).where(
            PaymentReceiptModel.receipt_number == receipt_number
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    # ---------------------------------------------------------
    # Collection Summary / Analytics
    # ---------------------------------------------------------

    async def get_collection_summary(self, society_id: uuid.UUID) -> dict[str, Any]:
        # Sum of all invoiced amounts
        invoiced_stmt = select(
            func.coalesce(func.sum(MaintenanceInvoiceModel.amount), 0.0)
        ).where(MaintenanceInvoiceModel.society_id == society_id)
        total_invoiced = await self.db.scalar(invoiced_stmt) or 0.0

        # Sum of completed payments
        collected_stmt = select(
            func.coalesce(func.sum(PaymentModel.amount), 0.0)
        ).where(
            PaymentModel.society_id == society_id,
            PaymentModel.status == PaymentStatus.COMPLETED.value,
        )
        total_collected = await self.db.scalar(collected_stmt) or 0.0

        # Pending approval count
        pending_approval_stmt = select(func.count(PaymentModel.id)).where(
            PaymentModel.society_id == society_id,
            PaymentModel.status == PaymentStatus.PENDING_APPROVAL.value,
        )
        pending_approval_count = await self.db.scalar(pending_approval_stmt) or 0

        # Pending invoice amount
        pending_stmt = select(
            func.coalesce(func.sum(MaintenanceInvoiceModel.amount), 0.0)
        ).where(
            MaintenanceInvoiceModel.society_id == society_id,
            MaintenanceInvoiceModel.status == InvoiceStatus.PENDING.value,
        )
        total_pending = await self.db.scalar(pending_stmt) or 0.0

        return {
            "total_invoiced": float(total_invoiced),
            "total_collected": float(total_collected),
            "total_pending": float(total_pending),
            "pending_approval_count": int(pending_approval_count),
        }

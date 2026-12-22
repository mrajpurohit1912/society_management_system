import uuid
from datetime import datetime
from typing import Any

import structlog
from app.payments.gateways import ManualOfflineGateway, get_payment_gateway
from app.payments.models import (
    InvoiceStatus,
    PaymentModel,
    PaymentReceiptModel,
    PaymentStatus,
)
from app.payments.schemas import (
    InitiateOnlinePaymentRequest,
    PaymentResponse,
    ReviewOfflinePaymentRequest,
    SubmitOfflinePaymentRequest,
    VerifyOnlinePaymentRequest,
)
from app.payments.services.base import BasePaymentService
from fastapi import HTTPException, status

logger = structlog.get_logger(__name__)


class TransactionService(BasePaymentService):
    """
    Domain service orchestrating checkout, gateway adapters, offline submissions,
    treasurer approvals, and receipt generation.
    """

    async def initiate_online_payment(
        self,
        user_id: uuid.UUID,
        society_id: uuid.UUID,
        payload: InitiateOnlinePaymentRequest,
    ) -> dict[str, Any]:
        invoice = await self.payment_repo.get_invoice_by_id(payload.invoice_id)
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found.",
            )

        if invoice.status == InvoiceStatus.PAID.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This invoice has already been fully paid.",
            )

        amount = payload.amount if payload.amount is not None else invoice.amount

        # Instantiate gateway adapter via factory
        gateway = get_payment_gateway(payload.payment_method)
        receipt_tag = f"INV-{invoice.id.hex[:8].upper()}"
        order_res = await gateway.create_order(
            amount=amount,
            currency="INR",
            receipt=receipt_tag,
            notes={"invoice_id": str(invoice.id), "society_id": str(society_id)},
        )

        payment = PaymentModel(
            society_id=society_id,
            invoice_id=invoice.id,
            unit_id=invoice.unit_id,
            user_id=user_id,
            amount=amount,
            payment_method=payload.payment_method,
            status=PaymentStatus.INITIATED.value,
            gateway_order_id=order_res["order_id"],
        )
        saved = await self.payment_repo.create_payment(payment)

        logger.info(
            "payments.online_payment_initiated",
            payment_id=str(saved.id),
            order_id=order_res["order_id"],
            amount=amount,
        )

        return {
            "payment_id": saved.id,
            "gateway_order_id": order_res["order_id"],
            "amount": amount,
            "currency": "INR",
            "status": saved.status,
            "provider": order_res.get("provider", "mock"),
        }

    async def verify_online_payment(
        self, user_id: uuid.UUID, payload: VerifyOnlinePaymentRequest
    ) -> dict[str, Any]:
        payment = await self.payment_repo.get_payment_by_id(payload.payment_id)
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found.",
            )

        if payment.status == PaymentStatus.COMPLETED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment has already been confirmed and processed.",
            )

        gateway = get_payment_gateway(payment.payment_method)
        is_valid = await gateway.verify_signature(
            order_id=payload.gateway_order_id,
            payment_id=payload.gateway_payment_id,
            signature=payload.gateway_signature,
        )

        if not is_valid:
            payment.status = PaymentStatus.FAILED.value
            await self.payment_repo.update_payment(payment)
            logger.warning(
                "payments.online_verification_failed",
                payment_id=str(payment.id),
                order_id=payload.gateway_order_id,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment verification failed: Invalid cryptographic signature.",
            )

        # Mark payment as COMPLETED
        payment.status = PaymentStatus.COMPLETED.value
        payment.gateway_payment_id = payload.gateway_payment_id
        payment.transaction_reference = payload.gateway_payment_id
        await self.payment_repo.update_payment(payment)

        # Mark invoice as PAID
        invoice = payment.invoice
        if not invoice and payment.invoice_id:
            invoice = await self.payment_repo.get_invoice_by_id(payment.invoice_id)

        if invoice:
            invoice.status = InvoiceStatus.PAID.value
            await self.payment_repo.update_invoice(invoice)

        # Generate official receipt
        receipt = await self._generate_receipt(payment, user_id=user_id)

        logger.info(
            "payments.online_payment_verified_and_completed",
            payment_id=str(payment.id),
            receipt_number=receipt.receipt_number,
        )

        return {
            "success": True,
            "message": "Payment verified and receipt generated successfully.",
            "payment": payment,
            "receipt": receipt,
        }

    async def submit_offline_payment(
        self,
        user_id: uuid.UUID,
        society_id: uuid.UUID,
        payload: SubmitOfflinePaymentRequest,
    ) -> PaymentModel:
        invoice = await self.payment_repo.get_invoice_by_id(payload.invoice_id)
        if not invoice:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invoice not found.",
            )

        if invoice.status == InvoiceStatus.PAID.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This invoice has already been settled.",
            )

        if not ManualOfflineGateway.validate_reference(
            payload.payment_method, payload.transaction_reference
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid transaction reference (UTR or Cheque Number must be at least 4 characters).",
            )

        payment = PaymentModel(
            society_id=society_id,
            invoice_id=invoice.id,
            unit_id=invoice.unit_id,
            user_id=user_id,
            amount=payload.amount,
            payment_method=payload.payment_method,
            status=PaymentStatus.PENDING_APPROVAL.value,
            transaction_reference=payload.transaction_reference,
            description=payload.description,
        )
        saved = await self.payment_repo.create_payment(payment)

        logger.info(
            "payments.offline_payment_submitted",
            payment_id=str(saved.id),
            ref=payload.transaction_reference,
            method=payload.payment_method,
        )
        return saved

    async def review_offline_payment(
        self,
        admin_id: uuid.UUID,
        payment_id: uuid.UUID,
        payload: ReviewOfflinePaymentRequest,
    ) -> PaymentModel:
        payment = await self.payment_repo.get_payment_by_id(payment_id)
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment record not found.",
            )

        if payment.status != PaymentStatus.PENDING_APPROVAL.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment status is '{payment.status}'; only 'pending_approval' payments can be reviewed.",
            )

        if not payload.approved:
            payment.status = PaymentStatus.REJECTED.value
            payment.approved_by = admin_id
            payment.rejection_reason = (
                payload.rejection_reason or "Rejected by Society Admin"
            )
            updated = await self.payment_repo.update_payment(payment)
            logger.info(
                "payments.offline_payment_rejected",
                payment_id=str(payment_id),
                admin_id=str(admin_id),
            )
            return updated

        # Approve Payment
        payment.status = PaymentStatus.COMPLETED.value
        payment.approved_by = admin_id
        updated = await self.payment_repo.update_payment(payment)

        # Mark associated invoice as PAID
        invoice = payment.invoice
        if not invoice and payment.invoice_id:
            invoice = await self.payment_repo.get_invoice_by_id(payment.invoice_id)

        if invoice:
            invoice.status = InvoiceStatus.PAID.value
            await self.payment_repo.update_invoice(invoice)

        # Issue formal receipt
        await self._generate_receipt(payment, user_id=payment.user_id)

        logger.info(
            "payments.offline_payment_approved",
            payment_id=str(payment_id),
            admin_id=str(admin_id),
        )
        return updated

    async def get_payment_receipt(self, payment_id: uuid.UUID) -> PaymentReceiptModel:
        receipt = await self.payment_repo.get_receipt_by_payment_id(payment_id)
        if not receipt:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Receipt not found for this payment.",
            )
        return receipt

    def _format_payment(self, payment: PaymentModel) -> PaymentResponse:
        user_name = None
        user_email = None
        user_phone = None
        if hasattr(payment, "user") and payment.user:
            user_name = f"{payment.user.first_name} {payment.user.last_name}".strip()
            if hasattr(payment.user, "credentials") and payment.user.credentials:
                for c in payment.user.credentials:
                    if not user_email and (
                        c.provider in ("email", "google") or "@" in c.identifier
                    ):
                        user_email = c.identifier
                    elif not user_phone and (
                        c.provider == "phone"
                        or (
                            "@" not in c.identifier
                            and c.identifier.replace("+", "").replace(" ", "").isdigit()
                        )
                    ):
                        user_phone = c.identifier
                if not user_email and not user_phone and payment.user.credentials:
                    first_c = payment.user.credentials[0].identifier
                    if "@" in first_c:
                        user_email = first_c
                    else:
                        user_phone = first_c

        unit_number = None
        building_name = None
        invoice_title = None

        if hasattr(payment, "invoice") and payment.invoice:
            invoice_title = payment.invoice.title
            inv_unit = getattr(payment.invoice, "unit", None)
            if inv_unit:
                unit_number = inv_unit.unit_number
                if (
                    hasattr(inv_unit, "floor")
                    and inv_unit.floor
                    and hasattr(inv_unit.floor, "building")
                    and inv_unit.floor.building
                ):
                    building_name = inv_unit.floor.building.name

        return PaymentResponse(
            id=payment.id,
            society_id=payment.society_id,
            invoice_id=payment.invoice_id,
            unit_id=payment.unit_id,
            user_id=payment.user_id,
            amount=payment.amount,
            payment_method=payment.payment_method,
            status=payment.status,
            transaction_reference=payment.transaction_reference,
            description=payment.description,
            approved_by=payment.approved_by,
            rejection_reason=payment.rejection_reason,
            created_at=payment.created_at,
            user_name=user_name,
            user_email=user_email,
            user_phone=user_phone,
            unit_number=unit_number,
            building_name=building_name,
            invoice_title=invoice_title,
        )

    async def list_pending_offline_payments(
        self, society_id: uuid.UUID
    ) -> list[PaymentResponse]:
        payments = await self.payment_repo.list_pending_approvals(society_id)
        return [self._format_payment(p) for p in payments]

    async def get_society_collection_summary(
        self, society_id: uuid.UUID
    ) -> dict[str, Any]:
        return await self.payment_repo.get_collection_summary(society_id)

    # ---------------------------------------------------------
    # Helper: Receipt Generator
    # ---------------------------------------------------------

    async def _generate_receipt(
        self, payment: PaymentModel, user_id: uuid.UUID
    ) -> PaymentReceiptModel:
        # Prevent duplicate receipts
        existing = await self.payment_repo.get_receipt_by_payment_id(payment.id)
        if existing:
            return existing

        user = await self.user_repo.get_user_by_id(user_id)
        unit = (
            await self.society_repo.get_unit(payment.unit_id)
            if payment.unit_id
            else None
        )
        society = await self.society_repo.get_society(payment.society_id)

        issued_to = f"{user.first_name} {user.last_name}" if user else "Resident"
        unit_str = f"Unit {unit.unit_number}" if unit else "N/A"
        society_name = society.name if society else "Society"

        receipt_number = (
            f"REC-{datetime.now().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"
        )

        receipt = PaymentReceiptModel(
            payment_id=payment.id,
            receipt_number=receipt_number,
            invoice_id=payment.invoice_id,
            amount_paid=payment.amount,
            issued_to_name=issued_to,
            unit_number=unit_str,
            society_name=society_name,
        )
        return await self.payment_repo.create_receipt(receipt)

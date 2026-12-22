from app.authentication.repository import UserRepository
from app.payments.repository import PaymentRepository
from app.societies.repository import SocietyRepository
from sqlalchemy.ext.asyncio import AsyncSession


class BasePaymentService:
    """
    Base service providing dependency-injected repositories to payments domain services.
    """

    def __init__(
        self,
        db: AsyncSession,
        payment_repo: PaymentRepository | None = None,
        society_repo: SocietyRepository | None = None,
        user_repo: UserRepository | None = None,
    ):
        self.db = db
        self.payment_repo = payment_repo or PaymentRepository(db)
        self.society_repo = society_repo or SocietyRepository(db)
        self.user_repo = user_repo or UserRepository(db)

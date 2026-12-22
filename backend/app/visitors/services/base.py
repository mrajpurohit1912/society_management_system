from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication.repository import UserRepository
from app.societies.repository import SocietyRepository
from app.visitors.repository import VisitorRepository


class BaseVisitorService:
    """
    Base service providing dependency-injected repositories to visitor management services.
    """

    def __init__(
        self,
        db: AsyncSession,
        visitor_repo: VisitorRepository | None = None,
        society_repo: SocietyRepository | None = None,
        user_repo: UserRepository | None = None,
    ):
        self.db = db
        self.visitor_repo = visitor_repo or VisitorRepository(db)
        self.society_repo = society_repo or SocietyRepository(db)
        self.user_repo = user_repo or UserRepository(db)

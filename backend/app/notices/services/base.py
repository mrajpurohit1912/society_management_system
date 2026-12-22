from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication.repository import UserRepository
from app.notices.repository import NoticeRepository
from app.societies.repository import SocietyRepository


class BaseNoticeService:
    """
    Base service injecting repositories for the notices & communications domain.
    """

    def __init__(
        self,
        db: AsyncSession,
        notice_repo: NoticeRepository | None = None,
        society_repo: SocietyRepository | None = None,
        user_repo: UserRepository | None = None,
    ):
        self.db = db
        self.notice_repo = notice_repo or NoticeRepository(db)
        self.society_repo = society_repo or SocietyRepository(db)
        self.user_repo = user_repo or UserRepository(db)

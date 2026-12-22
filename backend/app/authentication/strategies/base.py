from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession

from app.authentication.models import UserModel


class SignupStrategy[T](ABC):
    """
    Abstract Base Class for all Authentication / Signup strategies.
    Defines the contract for validating and registering users.
    """

    @abstractmethod
    async def signup(self, db: AsyncSession, payload: T) -> UserModel:
        """
        Execute validation and database updates for a specific signup provider.
        """
        pass


class SigninStrategy[T](ABC):
    """
    Abstract Base Class for all Authentication / Signin strategies.
    Defines the contract for validating and authenticating users.
    """

    @abstractmethod
    async def signin(self, db: AsyncSession, payload: T) -> UserModel:
        """
        Execute validation and database updates for a specific signin provider.
        """
        pass

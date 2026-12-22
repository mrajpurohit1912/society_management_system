import structlog
from app.core.config import settings
from app.core.providers.cache.adapters.memory import InMemoryCacheProvider
from app.core.providers.cache.adapters.redis import RedisCacheProvider
from app.core.providers.cache.base import AbstractCacheProvider

logger = structlog.get_logger(__name__)


class CacheProviderFactory:
    """
    Factory & Registry for Cache Strategy Adapters.
    """

    _providers: dict[str, type[AbstractCacheProvider]] = {
        "redis": RedisCacheProvider,
        "memory": InMemoryCacheProvider,
    }
    _instance: AbstractCacheProvider | None = None

    @classmethod
    def get_provider(cls, provider_name: str | None = None) -> AbstractCacheProvider:
        if cls._instance:
            return cls._instance

        target = (
            provider_name or getattr(settings, "CACHE_PROVIDER", "memory")
        ).lower()

        if target == "redis":
            try:
                cls._instance = RedisCacheProvider(settings.REDIS_URL)
            except Exception as e:
                logger.warning(
                    "cache_factory.redis_fallback", error=str(e), fallback="memory"
                )
                cls._instance = InMemoryCacheProvider()
        else:
            cls._instance = InMemoryCacheProvider()

        return cls._instance

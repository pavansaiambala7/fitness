"""Application settings, loaded from environment variables prefixed with FITNESS_."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FITNESS_", env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql://fitness:fitness123@postgres:5432/fitness_db"

    # Keycloak / JWT
    keycloak_jwks_url: str = "http://keycloak:8080/realms/fitness-oauth2/protocol/openid-connect/certs"
    keycloak_issuer: str = "http://localhost:8181/realms/fitness-oauth2"
    keycloak_audience: str = "account"
    jwks_cache_ttl_seconds: int = 300
    admin_role: str = "admin"

    # RabbitMQ
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    rabbitmq_exchange: str = "fitness.events"
    rabbitmq_routing_key: str = "activity.created"
    rabbitmq_queue: str = "activity.queue"
    rabbitmq_dlx: str = "fitness.events.dlx"
    rabbitmq_dlq: str = "activity.dlq"
    outbox_poll_interval_seconds: float = 2.0

    # Activity validation
    # Elite athletes peak around 20 kcal/min; anything above this is treated as a typo.
    max_calories_per_minute: float = 25.0
    # Allow a little clock skew between the browser and the server.
    future_start_tolerance_minutes: int = 5

    # Coaching regeneration: at most this many old recommendations are regenerated
    # automatically when the profile changes (newest first).
    max_profile_regenerations: int = 20

    # LLM
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-3.5-flash-lite"

    # RAG
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    knowledge_base_path: str = "./knowledge"

    # HTTP
    cors_origins: list[str] = ["http://localhost:5173"]
    port: int = 8080


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

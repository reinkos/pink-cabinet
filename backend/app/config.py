import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./local.db"))
    hash_scheme: str = field(default_factory=lambda: os.getenv("HASH_SCHEME", "argon2id"))
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "local-test-only-key-not-for-deployment"))
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    time_cost: int = field(default_factory=lambda: int(os.getenv("ARGON2_TIME_COST", "2")))
    memory_cost: int = field(default_factory=lambda: int(os.getenv("ARGON2_MEMORY_COST", "19456")))
    parallelism: int = field(default_factory=lambda: int(os.getenv("ARGON2_PARALLELISM", "1")))


settings = Settings()
if settings.hash_scheme.lower() != "argon2id":
    raise ValueError("HASH_SCHEME must be argon2id")

import re
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from itsdangerous import URLSafeTimedSerializer, BadData
from app.config import settings

hasher = PasswordHasher(time_cost=settings.time_cost, memory_cost=settings.memory_cost,
                        parallelism=settings.parallelism, type=Type.ID)
signer = URLSafeTimedSerializer(settings.secret_key, salt="lab4-access-v1")


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def validate_password(password: str) -> None:
    if not (8 <= len(password) <= 128 and re.search(r"[A-Z]", password)
            and re.search(r"[a-z]", password) and re.search(r"[0-9]", password)
            and any(not ch.isalnum() and not ch.isspace() for ch in password)):
        raise ValueError("Пароль: 8–128 символов, заглавная и строчная латинские буквы, цифра и специальный символ")


def issue_token(user_id: int, token_version: int) -> str:
    return signer.dumps({"sub": user_id, "ver": token_version})


def token_identity(token: str) -> tuple[int, int] | None:
    try:
        payload = signer.loads(token, max_age=3600)
        user_id, version = payload["sub"], payload["ver"]
        return (user_id, version) if type(user_id) is int and type(version) is int else None
    except (BadData, KeyError, TypeError):
        return None

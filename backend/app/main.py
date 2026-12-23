import json
import logging
import re
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, SecretStr, field_validator, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Resource, can_read, LEVELS
from app.security import hasher, verify_password, issue_token, token_identity, validate_password
from app.avatars import normalize_avatar

logger = logging.getLogger("lab4")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(handler)
logger.propagate = False


def log_event(level: int, event: str, **fields):
    logger.log(level, json.dumps({"level": logging.getLevelName(level), "event": event, **fields}, ensure_ascii=False))


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login: str
    password: SecretStr


class Registration(Credentials):
    @field_validator("login")
    @classmethod
    def check_login(cls, value):
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,32}", value):
            raise ValueError("Логин: 3–32 символа, латиница, цифры, точка, дефис или подчёркивание")
        return value

    @field_validator("password")
    @classmethod
    def check_password(cls, value):
        validate_password(value.get_secret_value())
        return value


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str
    avatar: str | None = None

    @field_validator("display_name")
    @classmethod
    def check_name(cls, value):
        value = value.strip()
        if not 1 <= len(value) <= 48 or any(ord(c) < 32 for c in value):
            raise ValueError("Ник: 1–48 символов")
        return value

    @field_validator("avatar")
    @classmethod
    def check_avatar(cls, value):
        return normalize_avatar(value)


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    old_password: SecretStr
    new_password: SecretStr

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value):
        validate_password(value.get_secret_value())
        return value


app = FastAPI(title="Pink Cabinet — MAC")


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


DB = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Не возвращаем input/context из Pydantic: там может быть исходный пароль.
    log_event(logging.ERROR, "validation_failed", path=request.url.path)
    details = []
    for err in exc.errors():
        field = str(err["loc"][-1]) if err["loc"] else "body"
        if field not in ("login", "password", "old_password", "new_password", "display_name", "avatar"):
            field = "body"
        message = {
            "login": "Логин: 3–32 символа, латиница, цифры, точка, дефис или подчёркивание.",
            "password": "Пароль: 8–128 символов, заглавная и строчная латинские буквы, цифра и специальный символ.",
            "old_password": "Введите текущий пароль.",
            "new_password": "Новый пароль: 8–128 символов, заглавная и строчная латинские буквы, цифра и специальный символ.",
            "display_name": "Ник: 1–48 символов.",
            "avatar": "Изображение PNG, JPEG или WebP до 2 МБ, не более 16 мегапикселей.",
            "body": "Некорректный формат запроса.",
        }[field]
        details.append({"field": field, "message": message})
    return JSONResponse(status_code=422, content={"detail": details})


@app.get("/api/health")
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post("/api/register", status_code=201)
def register(data: Registration, db: DB):
    if db.scalar(select(User.id).where(User.login == data.login)) is not None:
        log_event(logging.ERROR, "duplicate_login", login=data.login)
        raise HTTPException(409, "Логин уже занят")
    user = User(login=data.login, password_hash=hasher.hash(data.password.get_secret_value()), clearance="public")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        log_event(logging.ERROR, "duplicate_login", login=data.login)
        raise HTTPException(409, "Логин уже занят")
    log_event(logging.INFO, "user_registered", user_id=user.id, login=user.login)
    return {"message": "Пользователь создан", "id": user.id, "login": user.login, "clearance": user.clearance}


@app.post("/api/login")
def login(data: Credentials, db: DB):
    user = db.scalar(select(User).where(User.login == data.login))
    if user is None or not verify_password(user.password_hash, data.password.get_secret_value()):
        log_event(logging.ERROR, "login_failed")
        raise HTTPException(401, "Неверный логин или пароль")
    log_event(logging.INFO, "login_success", user_id=user.id)
    return {"access_token": issue_token(user.id, user.token_version), "token_type": "bearer"}


def optional_user(request: Request, db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User | None:
    # Anonymous access is allowed only when no auth header was sent.
    if credentials is None:
        if request.headers.get("Authorization") is not None:
            raise HTTPException(401, "Недействительная авторизация")
        return None
    identity = token_identity(credentials.credentials)
    user = db.get(User, identity[0]) if identity else None
    if user is None or user.token_version != identity[1]:
        raise HTTPException(401, "Войдите в систему")
    return user


OptionalUser = Annotated[User | None, Depends(optional_user)]


def current_user(user: OptionalUser) -> User:
    if user is None:
        raise HTTPException(401, "Войдите в систему")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@app.get("/api/me")
def me(user: CurrentUser):
    return profile(user)


def profile(user: User):
    return {"id": user.id, "login": user.login, "clearance": user.clearance,
            "display_name": user.display_name or user.login, "avatar": user.avatar,
            "created_at": user.created_at.isoformat()}


@app.patch("/api/me")
def update_profile(data: ProfileUpdate, user: CurrentUser, db: DB):
    user.display_name = data.display_name
    user.avatar = data.avatar
    db.commit()
    log_event(logging.INFO, "profile_updated", user_id=user.id)
    return profile(user)


@app.post("/api/me/password")
def update_password(data: PasswordChange, user: CurrentUser, db: DB):
    # Lock the row so concurrent password changes cannot reuse the old password.
    latest = db.scalar(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True))
    if latest is None or not verify_password(latest.password_hash, data.old_password.get_secret_value()):
        log_event(logging.ERROR, "password_change_denied", user_id=user.id)
        raise HTTPException(403, "Текущий пароль неверен")
    latest.password_hash = hasher.hash(data.new_password.get_secret_value())
    latest.token_version += 1
    db.commit()
    log_event(logging.INFO, "password_changed", user_id=user.id)
    return {"message": "Пароль изменён. Войдите повторно."}


@app.get("/api/resources")
def get_resources(db: DB, user: OptionalUser):
    clearance = user.clearance if user else "public"
    resources = db.scalars(select(Resource).order_by(Resource.id)).all()
    return [{"id": r.id, "title": r.title, "classification": r.classification,
             "allowed": True} for r in resources if can_read(clearance, r.classification)]


@app.get("/api/resources/{resource_id}")
def get_resource(resource_id: int, db: DB, user: OptionalUser):
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(404, "Ресурс не найден")
    clearance = user.clearance if user else "public"
    allowed = can_read(clearance, resource.classification)
    log_event(logging.INFO if allowed else logging.ERROR, "access_allowed" if allowed else "access_denied",
              user_id=user.id if user else None, resource_id=resource.id)
    if not allowed:
        raise HTTPException(403, "Доступ запрещён: недостаточный уровень допуска")
    response = {"id": resource.id, "title": resource.title,
                "classification": resource.classification, "content": resource.content}
    if resource.classification == "confidential":
        # Fixed classification: a confidential document never reveals secret accounts.
        # Only non-secret account metadata is selected, not hashes or passwords.
        rows = db.execute(select(User.login, User.display_name, User.clearance, User.created_at)
                          .where(User.clearance.in_(LEVELS[:3])).order_by(User.login)).all()
        response["registry"] = [{"login": row.login, "display_name": row.display_name or row.login,
                                 "clearance": row.clearance, "created_at": row.created_at.isoformat(),
                                 "password_status": "Argon2id · защищён"} for row in rows]
    return response

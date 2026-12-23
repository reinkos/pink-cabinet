from datetime import datetime
from sqlalchemy import DateTime, Integer, String, Text, CheckConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

LEVELS = ("public", "internal", "confidential", "secret")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("clearance IN ('public','internal','confidential','secret')", name="ck_users_clearance"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    login: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    display_name: Mapped[str | None] = mapped_column(String(48), nullable=True)
    avatar: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    clearance: Mapped[str] = mapped_column(String(16), default="internal", server_default="internal")


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (CheckConstraint("classification IN ('public','internal','confidential','secret')", name="ck_resources_classification"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(100))
    classification: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)


def can_read(clearance: str, classification: str) -> bool:
    return LEVELS.index(clearance) >= LEVELS.index(classification)

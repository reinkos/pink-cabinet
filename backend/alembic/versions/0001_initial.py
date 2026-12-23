"""Initial users and classified resources."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("login", sa.String(32), nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("clearance", sa.String(16), server_default="internal", nullable=False),
        sa.CheckConstraint("clearance IN ('public','internal','confidential','secret')", name="ck_users_clearance"),
    )
    op.create_index("ix_users_login", "users", ["login"], unique=True)
    resources = op.create_table(
        "resources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("classification", sa.String(16), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.CheckConstraint("classification IN ('public','internal','confidential','secret')", name="ck_resources_classification"),
    )
    op.bulk_insert(resources, [
        {"title": "Открытый справочник", "classification": "public", "content": "Общедоступные сведения о лаборатории."},
        {"title": "Внутренний регламент", "classification": "internal", "content": "Учебные правила внутренней работы."},
        {"title": "Конфиденциальный отчёт", "classification": "confidential", "content": "Учебные закрытые результаты проверки."},
        {"title": "Секретный документ", "classification": "secret", "content": "Демонстрационное содержание высшего уровня."},
    ])


def downgrade():
    op.drop_table("resources")
    op.drop_index("ix_users_login", table_name="users")
    op.drop_table("users")

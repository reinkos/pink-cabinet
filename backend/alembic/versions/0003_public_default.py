"""Make public the least-privilege registration level and allow public reading."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def update_public_text(content):
    resources = sa.table("resources", sa.column("classification", sa.String()), sa.column("content", sa.Text()))
    op.execute(resources.update().where(resources.c.classification == "public").values(content=content))


def upgrade():
    # Alter the default only; already assigned clearances and existing users are preserved.
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("clearance", existing_type=sa.String(16),
                              existing_nullable=False, server_default="public")
    update_public_text("Добро пожаловать в Pink Cabinet! Здесь собраны открытые материалы: правила общения, описание библиотеки и основы бережного отношения к данным. Открытые документы доступны даже без регистрации.")


def downgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("clearance", existing_type=sa.String(16),
                              existing_nullable=False, server_default="internal")
    update_public_text("Добро пожаловать в Pink Cabinet! Здесь собраны открытые материалы: правила общения, описание библиотеки и основы бережного отношения к данным. Открытые документы доступны каждому авторизованному участнику.")

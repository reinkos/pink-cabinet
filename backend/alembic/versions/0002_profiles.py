"""Add profile and session revocation fields; preserve existing data."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("display_name", sa.String(48), nullable=True))
    op.add_column("users", sa.Column("avatar", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="0", nullable=False))
    resources = sa.table("resources", sa.column("classification", sa.String()), sa.column("title", sa.String()), sa.column("content", sa.Text()))
    materials = [
        ("public", "Открытая библиотека", "Добро пожаловать в Pink Cabinet! Здесь собраны открытые материалы: правила общения, описание библиотеки и основы бережного отношения к данным. Открытые документы доступны каждому авторизованному участнику."),
        ("internal", "Внутренний регламент", "Внутренний регламент клуба. Не передавайте пароль другим людям. Используйте уникальные учётные данные. Уровень доступа назначается администратором и определяет, какие документы можно прочитать."),
        ("confidential", "Конфиденциальный реестр", "Внутренний реестр учётных записей с допуском не выше confidential. Пароли не доступны для чтения: система хранит только хэши Argon2id. Не распространяйте сведения из реестра."),
        ("secret", "Досье «Операция Розовый Бриллиант»", "СОВЕРШЕННО СЕКРЕТНО · Досье PX-007. Объект наблюдения: загадочное исчезновение блёсток из центрального хранилища. Агент Фуксия сообщает: подозреваемый — плюшевый фламинго. Протокол: проверить сейф с помадами, сверить запас страз и не раскрывать пароль от шкафчика. Статус операции: блестяще, но непонятно. Все сведения вымышлены."),
    ]
    for level, title, content in materials:
        op.execute(resources.update().where(resources.c.classification == level).values(title=title, content=content))


def downgrade():
    # Titles/content are not reverted: preserve current material text.
    op.drop_column("users", "token_version")
    op.drop_column("users", "avatar")
    op.drop_column("users", "display_name")

"""Run from the local administrator console, never through a public API."""
from getpass import getpass
from sqlalchemy import select
from app.database import SessionLocal
from app.models import User
from app.security import hasher, validate_password

ACCOUNTS = (
    ("agent_rose", "Агент Роза", "internal"),
    ("agent_fuchsia", "Агент Фуксия", "confidential"),
    ("agent_diamond", "Агент Бриллиант", "secret"),
)


def main():
    with SessionLocal() as db:
        for login, name, level in ACCOUNTS:
            if db.scalar(select(User.id).where(User.login == login)) is not None:
                print(f"{login}: уже существует, пропускаем (права и пароль не меняются).")
                continue
            while True:
                password = getpass(f"Пароль для {login} ({level}): ")
                try:
                    validate_password(password)
                except ValueError as exc:
                    print(exc)
                    continue
                if password != getpass("Повторите пароль: "):
                    print("Пароли не совпадают.")
                    continue
                break
            db.add(User(login=login, display_name=name, clearance=level, password_hash=hasher.hash(password)))
            db.commit()
            print(f"Создан {login}, допуск {level}.")
            del password


if __name__ == "__main__":
    main()

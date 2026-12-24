# Pink Cabinet

Лабораторная работа № 4, вариант 1 — мандатное разграничение доступа (MAC).

Pink Cabinet — учебный веб-сайт с регистрацией, личным кабинетом и библиотекой материалов. Доступ к материалам зависит от уровня допуска пользователя. Для интерфейса выбрали розовую стилистику Y2K.

Стек: React + Vite, FastAPI, PostgreSQL, SQLAlchemy, Alembic и Docker Compose.

## Запуск

Понадобятся Docker Desktop с WSL 2 и Git. Устанавливать Python, Node.js и PostgreSQL отдельно не нужно.

Откройте PowerShell в папке проекта. При первом запуске создайте `.env` из шаблона, заменив пароль БД и секретный ключ:

```powershell
if (-not (Test-Path .env)) {
    $dbPassword = [guid]::NewGuid().ToString("N")
    $secret = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
    (Get-Content .env.example -Raw).Replace("local_lab_password_change_me", $dbPassword).Replace("replace-with-random-key-before-launch", $secret) | Set-Content .env -Encoding ascii
}
docker compose up --build -d
docker compose ps
```

- Сайт: http://localhost:8080/
- Документация API: http://localhost:8000/docs

При следующих запусках достаточно `docker compose up -d`. Для остановки — `docker compose down`. Данные сохраняются в томе `pgdata`, поэтому не удаляйте его и не меняйте пароль БД в уже созданном `.env`.

## Регистрация и аккаунты

Логин: от 3 до 32 символов, латинские буквы, цифры, точка, дефис и подчёркивание.

Пароль: от 8 до 128 символов, как минимум одна заглавная и одна строчная латинская буква, цифра и специальный символ.

При обычной регистрации пользователь получает уровень `public`. Чтобы проверить повышенные допуски, после запуска выполните:

```powershell
docker compose exec backend python -m app.create_demo_users
```

| Логин | Никнейм | Допуск |
| --- | --- | --- |
| agent_rose | Агент Роза | internal |
| agent_fuchsia | Агент Фуксия | confidential |
| agent_diamond | Агент Бриллиант | secret |

Скрипт попросит задать и подтвердить пароль для каждого аккаунта. При вводе пароль не отображается. Если аккаунт уже существует, скрипт его пропустит.

## Как устроен доступ

Пользователь может читать материалы своего уровня и всех уровней ниже него (правило No Read Up). Сервер сравнивает допуск из БД с секретностью ресурса.

| Пользователь | public | internal | confidential | secret |
| --- | :---: | :---: | :---: | :---: |
| Гость | + | − | − | − |
| public | + | − | − | − |
| internal | + | + | − | − |
| confidential | + | + | + | − |
| secret | + | + | + | + |

Гость видит только открытые материалы, но не имеет профиля. Каталог показывает разрешённые материалы. При обращении по прямому адресу сервер снова проверяет допуск и возвращает HTTP 403, если читать ресурс нельзя.

Конфиденциальный реестр содержит только сведения об аккаунтах не выше уровня confidential: логины, никнеймы, допуски и отметки о защите паролей. Пароли и хэши не отображаются. Секретное досье содержит вымышленные сведения.

## Проверка работы

1. Откройте раздел «Информация» без входа. Доступна только открытая библиотека.
2. Зарегистрируйте нового пользователя. Повторите регистрацию с тем же логином (409), затем попробуйте слабый пароль (422).
3. Войдите под новым аккаунтом. По адресу `/information/2` появится отказ (403).
4. Войдите под agent_rose: доступны два материала. Откройте `/information/2`, затем `/information/4` — второй запрос должен быть отклонён.
5. Войдите под agent_fuchsia: доступны три материала, в том числе реестр.
6. Войдите под agent_diamond: доступны все четыре материала.
7. В профиле измените никнейм и аватар. Попробуйте сменить пароль с неверным старым паролем, затем с правильным. После успешной смены нужно войти заново.

Допуск можно повысить и вручную из административной консоли БД. Например, для уже зарегистрированного пользователя student01:

```powershell
docker compose exec db psql -U labuser -d lab4 -c "UPDATE users SET clearance='internal' WHERE login='student01';"
```

## API

| Метод | Адрес | Назначение |
| --- | --- | --- |
| GET | /api/health | Проверка подключения к БД |
| POST | /api/register | Регистрация (201, 409, 422) |
| POST | /api/login | Получение токена (200, 401) |
| GET | /api/me | Получение профиля |
| PATCH | /api/me | Изменение никнейма и аватара |
| POST | /api/me/password | Смена пароля |
| GET | /api/resources | Список доступных материалов |
| GET | /api/resources/{id} | Чтение материала (200, 403, 404) |

### Примеры curl (Git Bash)

Регистрация и вход. Учебный логин должен быть свободен; пароль ниже приведён только как пример для локальной проверки.

```bash
curl -i -X POST http://localhost:8000/api/register \
  -H 'Content-Type: application/json' \
  -d '{"login":"curlstudent","password":"Study2026!"}'

curl -s -X POST http://localhost:8000/api/login \
  -H 'Content-Type: application/json' \
  -d '{"login":"curlstudent","password":"Study2026!"}'
```

Скопируйте значение access_token из ответа на запрос входа:

```bash
TOKEN='вставьте_токен'

curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources
curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources/1
curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources/4
```

Для обычного аккаунта последний запрос должен вернуть 403. Открытую библиотеку можно прочитать без токена: `curl -i http://localhost:8000/api/resources/1`.

## Безопасность: что сделано

- Пароли хранятся в виде Argon2id-хэшей со случайной солью. Параметры хэширования вынесены в `.env`: ARGON2_TIME_COST, ARGON2_MEMORY_COST, ARGON2_PARALLELISM.
- Логин проверяется на сервере и защищён уникальным индексом БД.
- Уровень допуска проверяется на backend при каждом запросе ресурса. Самостоятельно изменить логин или повысить допуск через API нельзя.
- Подписанные токены действуют один час. При смене пароля старые токены аннулируются.
- Аватары проверяются по формату и размеру (PNG, JPEG, WebP до 2 МиБ), затем преобразуются в JPEG 256 × 256.
- Пароли, хэши и токены не записываются в журналы. Ошибки валидации не возвращают исходный пароль.
- Секреты хранятся в `.env`, который исключён из Git. В репозитории находится только шаблон `.env.example`.
- Сайт и API доступны локально, порт БД не опубликован. Проект рассчитан на учебный стенд, а не на публичное развёртывание.

## База данных, журналы и тесты

Миграции Alembic применяются автоматически при запуске backend. Они создают таблицы users и resources, добавляют поля профилей и устанавливают public как допуск по умолчанию.

```powershell
docker compose exec backend alembic current
docker compose exec db psql -U labuser -d lab4 -c "SELECT id, login, clearance, left(password_hash,25) AS hash_prefix FROM users ORDER BY id;"
docker compose exec db psql -U labuser -d lab4 -c "SELECT id, title, classification FROM resources ORDER BY id;"
```

Сервер ведёт JSON-журналы с уровнями INFO и ERROR. В них записываются результаты регистрации, ошибки валидации, входа и проверки доступа.

```powershell
docker compose logs backend
docker compose exec backend python -m pytest -v
```

В итоговой версии — 20 успешно пройденных тестов. Они проверяют регистрацию, доступ, профиль и смену пароля. Для изоляции тестов используется SQLite в памяти; работу с PostgreSQL проверяли отдельно вручную.

## Структура проекта

```
backend/
  app/               API, модели БД, безопасность
  alembic/versions/  миграции
  tests/             автоматические тесты
  Dockerfile
frontend/
  src/               интерфейс React и стили
  Dockerfile
  default.conf.template
docker-compose.yml
.env.example
README.md
```

Отчёт со скриншотами работы приложения приложен в корне репозитория.

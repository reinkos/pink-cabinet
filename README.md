# Pink Cabinet — лабораторная работа № 4, вариант 1

Веб-приложение с регистрацией и мандатным разграничением доступа (MAC). React + Vite, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Docker Compose. Интерфейс в розовой стилистике Y2K.

## Запуск на Windows

Требуются Docker Desktop с WSL 2 и Docker Compose. Python, Node.js и PostgreSQL отдельно не нужны. В PowerShell перейдите в корень проекта, где находится docker-compose.yml.

При обновлении существующего проекта распакуйте файлы поверх старых, не удаляя .env и том PostgreSQL. Не выполняйте docker compose down -v. Миграции автоматически обновляют схему БД. 0003 меняет стандартный допуск новых аккаунтов на public и текст открытого материала; существующие пользователи, пароли и назначенные уровни сохраняются.

При первом запуске создайте конфигурацию со случайным паролем БД и ключом подписи. Если .env уже существует, не создавайте его заново.

```powershell
if (-not (Test-Path .env)) {
    $dbPassword = [guid]::NewGuid().ToString("N")
    $secret = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
    (Get-Content .env.example -Raw).Replace("local_lab_password_change_me", $dbPassword).Replace("replace-with-random-key-before-launch", $secret) | Set-Content .env -Encoding ascii
}
docker compose up --build -d
docker compose ps
```

Главная: http://localhost:8080/  
API: http://localhost:8000/docs  
Проверка БД: http://localhost:8000/api/health

При последующих запусках: `docker compose up -d`. Остановка: `docker compose down`. Данные сохраняются в томе pgdata. Не меняйте пароль PostgreSQL в .env для существующего тома.

## Демонстрационные аккаунты с повышенным допуском

После запуска контейнеров создайте три учётные записи из локальной административной консоли:

```powershell
docker compose exec backend python -m app.create_demo_users
```

Для каждой учётной записи задайте сильный пароль и повторите его. При вводе символы не отображаются. Пароли не записываются в файлы, логи или исходный код.

| Логин | Никнейм | Допуск |
| --- | --- | --- |
| agent_rose | Агент Роза | internal |
| agent_fuchsia | Агент Фуксия | confidential |
| agent_diamond | Агент Бриллиант | secret |

Команда пропускает существующие логины, не меняя у них пароль или допуск. Обычная регистрация через сайт назначает только public. Допуски существующих пользователей не меняются автоматически.

## Мандатная модель

Порядок уровней: public (0) → internal (1) → confidential (2) → secret (3).

Чтение разрешено только если допуск пользователя не ниже секретности ресурса. Вариант реализует проверку чтения, а не полный формальный набор правил модели Белла — ЛаПадулы.

| Допуск / Ресурс | public | internal | confidential | secret |
| --- | --- | --- | --- | --- |
| Гость (без аккаунта) | ✓ | ✗ | ✗ | ✗ |
| public | ✓ | ✗ | ✗ | ✗ |
| internal | ✓ | ✓ | ✗ | ✗ |
| confidential | ✓ | ✓ | ✓ | ✗ |
| secret | ✓ | ✓ | ✓ | ✓ |

Каталог возвращает только разрешённые материалы. Запрос конкретного ресурса повторно проверяется сервером. Прямая ссылка на недоступный материал показывает страницу с ошибкой 403 (API возвращает HTTP 403; HTML оболочка SPA загружается отдельно). Гости без авторизации получают только материалы public, но не имеют доступ к профилю или изменению пароля. Некорректный или просроченный токен отклоняется (401), а не превращается в гостевой доступ.

В конфиденциальном документе доступен демонстрационный реестр логинов и ников пользователей до confidential включительно. Пароли и даже их хэши не выдаются. Секретное досье содержит вымышленные игровые сведения.

## Проверка вручную

1. Откройте /information без входа: в каталоге только открытая библиотека. Откройте /information/1 (200), а затем /information/2 (403).
2. Откройте /register, создайте нового пользователя (например, student01, учебный пароль Study2026!): HTTP 201, допуск public.
3. Повторная регистрация: HTTP 409. Слабый пароль: HTTP 422.
4. Войдите под новым аккаунтом public: только открытая библиотека; переход на /information/2 возвращает отказ 403.
5. Войдите как agent_rose (internal): открытая библиотека и внутренний регламент. Откройте /information/2 (200), /information/4 (403).
6. Войдите как agent_fuchsia: три материала, включая конфиденциальный реестр.
7. Войдите как agent_diamond: все четыре материала, включая секретное досье.
8. Нажмите на аватар и имя в верхней панели. Измените ник, загрузите PNG/JPEG/WebP до 2 МБ и сохраните профиль. Логин неизменяем.
9. В профиле проверьте смену пароля с неверным старым паролем (403), новым слабым паролем (422) и затем с правильным старым и сильным новым паролем (200). После успеха нужно войти заново. Старые токены больше не действуют.

Повышение допуска — административное действие. Например, администратор может перевести student01 на internal:

```powershell
docker compose exec db psql -U labuser -d lab4 -c "UPDATE users SET clearance='internal' WHERE login='student01';"
```

Возврат минимального допуска:

```powershell
docker compose exec db psql -U labuser -d lab4 -c "UPDATE users SET clearance='public' WHERE login='student01';"
```

## API

| Метод | Путь | Результат |
| --- | --- | --- |
| GET | /api/health | Проверка подключения к БД |
| POST | /api/register | Регистрация: 201 / 409 / 422 |
| POST | /api/login | Bearer-токен либо 401 |
| GET | /api/me | Текущий профиль и допуск |
| PATCH | /api/me | Изменение ника и изображения |
| POST | /api/me/password | Смена пароля с проверкой старого |
| GET | /api/resources | Только доступные материалы (для гостя только public) |
| GET | /api/resources/{id} | 200 с содержимым, 403 при отказе, 404 если нет ресурса |

Запросы профиля и закрытых материалов требуют действующий Authorization: Bearer TOKEN. Открытые материалы доступны без токена. Примеры curl (Bash / Git Bash):

```bash
curl -i http://localhost:8000/api/resources
curl -i http://localhost:8000/api/resources/1
curl -i -X POST http://localhost:8000/api/register \
  -H 'Content-Type: application/json' \
  -d '{"login":"curlstudent","password":"Study2026!"}'
curl -s -X POST http://localhost:8000/api/login \
  -H 'Content-Type: application/json' \
  -d '{"login":"curlstudent","password":"Study2026!"}'
# Подставьте access_token из предыдущего ответа.
TOKEN='вставьте_токен'
curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources
curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources/2
curl -i -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/resources/4
curl -i -X PATCH -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"display_name":"Pink Star","avatar":null}' http://localhost:8000/api/me
```

Проверка в Windows PowerShell:

```powershell
$body = @{ login = "psstudent"; password = "Study2026!" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/register -ContentType application/json -Body $body
$auth = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/login -ContentType application/json -Body $body
$headers = @{ Authorization = "Bearer " + $auth.access_token }
Invoke-RestMethod -Uri http://localhost:8000/api/resources/1 -Headers $headers
Invoke-RestMethod -Uri http://localhost:8000/api/resources/4 -Headers $headers
```

Последний запрос обычного пользователя вернёт HTTP 403.

## Безопасность: что сделано

- Argon2id со случайной индивидуальной солью и настраиваемыми параметрами.
- Валидация логина и пароля; при смене нового пароля используются те же ограничения и проверяется старый.
- Уникальный индекс на users.login. Пароли не сохраняются и не выводятся в открытом виде, исходные данные ошибок валидации не возвращаются.
- Подписанные токены на 1 час. Токен хранится в sessionStorage вкладки для прямых переходов на страницы; после смены пароля предыдущие токены недействительны.
- Минимальные привилегии: новый пользователь получает public; гость имеет доступ только к открытым материалам. Уровень допуска проверяется на backend по данным БД. В API нет возможности повысить себе допуск или изменить логин.
- Аватары: проверка фактического формата, ограничение 2 МБ и числа пикселей, перекодирование к JPEG 256×256, без загрузки внешних URL.
- Конфиденциальный реестр не содержит хэшей, паролей или секретных пользователей.
- .env исключён из Git, .env.example содержит только шаблон. API отвечает с Cache-Control: no-store.
- Frontend и backend привязаны к localhost; БД не публикует порт на хост.
- Учебный локальный стенд; для публичного развёртывания нужны дополнительные меры, включая HTTPS, защиту от перебора и аудит.

## Миграции, логи и тесты

```powershell
docker compose exec backend alembic current
docker compose exec db psql -U labuser -d lab4 -c "SELECT id, login, clearance, left(password_hash,10) AS hash_prefix FROM users;"
docker compose exec db psql -U labuser -d lab4 -c "SELECT id, title, classification FROM resources ORDER BY id;"
docker compose logs backend
docker compose exec backend python -m pytest -v
```

Миграция 0001 создаёт users/resources и уникальный индекс; 0002 добавляет поля display_name, avatar, token_version и обновляет материалы; 0003 устанавливает public по умолчанию и сохраняет существующие допуски. JSON-логи INFO/ERROR отражают регистрацию, дублирование, валидацию, доступ, профиль и смену пароля. Пароли и токены не логируются.

20 тестов покрывают гостевой доступ, отклонение недействительного токена, регистрацию, ошибки, допуски, фильтрацию каталога, профиль, аватары, смену пароля и защищённый реестр. Тесты используют изолированную SQLite в памяти; реальные контейнеры PostgreSQL проверяются вручную.

## Структура проекта

```
backend/
  app/                  API, ORM, безопасность, профили, CLI
  alembic/versions/     миграции
  tests/                pytest
  Dockerfile
  requirements.txt
frontend/
  src/                  React и стили
  Dockerfile
  default.conf.template Nginx-прокси /api и SPA
  package.json
docker-compose.yml      три контейнера
.env.example            шаблон конфигурации
README.md
```

## Сдача

Инициализируйте Git, если проект ещё не является репозиторием:
```powershell
git init -b main
git add .
git commit -m "Implement Pink Cabinet and mandatory access control"
git log --oneline --all --graph
git branch
```

Если Git уже создан, просто добавьте изменения и создайте новый коммит. Укажите реальные имена участников и вклад в backend, frontend, БД, тесты и документацию. Скриншоты: Docker, регистрация, ошибка валидации/дублирования, доступ и отказ по прямому URL для гостя, public и internal, уровень secret, профиль, тесты и ветка Git. Не добавляйте .env и резервные копии базы в Git.

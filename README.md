# Telegram бот учета рабочего времени (гео + Google Sheets)

Этот проект делает отметку сотрудника через Telegram:
- сотрудник выбирает объект;
- отправляет геолокацию;
- запись сохраняется в Google Sheets;
- бот проверяет, попадает ли точка в допустимый радиус объекта.

## 1) Подготовка Telegram бота

1. В Telegram откройте `@BotFather`.
2. Выполните `/newbot` и получите `BOT_TOKEN`.
3. Сохраните токен для `.env`.

## 2) Подготовка Google Sheets + Service Account

1. Создайте Google Sheet.
2. Скопируйте `SPREADSHEET_ID` из URL таблицы.
3. В Google Cloud:
   - создайте проект;
   - включите `Google Sheets API` и `Google Drive API`;
   - создайте `Service Account`;
   - скачайте JSON-ключ (например `service_account.json`).
4. Поделитесь таблицей с email сервис-аккаунта (Editor).

## 3) Установка проекта

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Скопируйте `.env.example` в `.env` и заполните:

```env
BOT_TOKEN=...
SPREADSHEET_ID=...
GOOGLE_SERVICE_ACCOUNT_JSON=service_account.json
GOOGLE_SERVICE_ACCOUNT_INFO=
TIMEZONE=Asia/Almaty
DEFAULT_RADIUS_METERS=150
BOT_MODE=polling
PORT=8080
WEBHOOK_URL=
```

Положите файл сервис-аккаунта рядом с `bot.py` (или укажите абсолютный путь в `.env`).

## 4) Структура листов

При первом запуске бот автоматически создаст листы:
- `objects` - объекты и координаты;
- `employees` - список сотрудников;
- `checkins` - журнал отметок.

### Лист `objects`
Обязательно заполните минимум 1 объект:

- `object_id` (например `OBJ-1`)
- `object_name` (например `Склад 1`)
- `center_lat` (например `43.238949`)
- `center_lon` (например `76.889709`)
- `radius_m` (например `150`, можно пусто, тогда возьмется `DEFAULT_RADIUS_METERS`)

### Лист `employees`
Добавьте сотрудников, которым разрешена отметка:

- `telegram_user_id` (числовой id пользователя Telegram)
- `full_name`
- `role` (например `employee`)
- `is_active` (`true` или `1`)

## 5) Запуск

### Локально (polling)

```bash
python bot.py
```

Сценарий сотрудника:
1. `/start`
2. выбрать объект;
3. отправить геолокацию.

После этого запись добавляется в `checkins` со статусом:
- `OK` - в радиусе объекта;
- `OUT_OF_RADIUS` - за пределами радиуса.

### На Cloud Run (webhook, 24/7 и дешево)

1. Подготовьте переменные для прод:
   - `BOT_MODE=webhook`
   - `PORT=8080`
   - `WEBHOOK_URL` пока пусто (добавите после первого деплоя)
2. Создайте репозиторий (например GitHub) и загрузите код.
3. В Google Cloud Console откройте **Cloud Run** и создайте сервис из репозитория.
4. В Environment Variables добавьте:
   - `BOT_TOKEN`
   - `SPREADSHEET_ID`
   - `TIMEZONE`
   - `DEFAULT_RADIUS_METERS`
   - `BOT_MODE=webhook`
   - `PORT=8080`
5. Для сервис-аккаунта Google APIs:
   - либо передайте `GOOGLE_SERVICE_ACCOUNT_INFO` одной строкой JSON;
   - либо используйте `GOOGLE_SERVICE_ACCOUNT_JSON` и смонтированный секрет-файл.
6. Разрешите unauthenticated invocations (Telegram должен иметь доступ к endpoint).
7. После первого деплоя получите URL сервиса (например `https://my-bot-xyz.a.run.app`) и задайте:
   - `WEBHOOK_URL=https://my-bot-xyz.a.run.app`
8. Сделайте redeploy с обновленной переменной.

После этого Telegram будет отправлять обновления сразу в Cloud Run endpoint.

## 6) Как узнать telegram_user_id сотрудника

Самый простой способ:
- временно добавьте в бот обработчик, который отвечает `update.effective_user.id`;
- либо используйте отдельного бота типа `@userinfobot`.

## 7) Что можно улучшить дальше

- отметки `Пришел/Ушел`;
- защита от частых повторных отметок (анти-спам);
- ежедневные отчеты руководителю;
- команды админа для управления объектами и сотрудниками.

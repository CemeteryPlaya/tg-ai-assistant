# CLAUDE.md — OpenClaw

Ориентир для любого нового сеанса/чата. Прочитай это первым, затем `docs/ROADMAP.md`.

## Что это за проект

**OpenClaw** — переиспользуемый шаблон Telegram-ботов-ассистентов для департаментов.
Каждый бот = AI-агент на базе **Pydantic AI** (LLM-провайдер настраивается per-департамент:
OpenRouter/Anthropic), который помогает сотрудникам с рутинными задачами. Планируется ≥4 ботов: **HR, Планирование, Финансы,
Операционка** (далее ещё). В будущих фазах агент должен **сам выполнять действия**
(почта, файлы/диск, действия на ПК), в т.ч. автономно — с настраиваемым слоем прав.

## Текущий статус

- **Фаза 1 (MVP) — ГОТОВО.** Рабочий шаблон: бот отвечает на сообщения через LLM
  с инструкциями департамента, меню-кнопки (заглушки), изоляция данных/логов по департаменту.
- **Слой доступа/админки — ГОТОВО (ветка `Sanjar`).** Whitelist только для сотрудников
  (SQLite на департамент), онбординг (самозапрос ФИО + подтверждение / добавление по ID),
  роли super_admin/admin/employee, inline-панель `/admin`, секретное слово/`ADMIN_IDS`,
  файловый JSONL-архив диалога с восстановлением контекста (заменил in-memory историю).
  Спека/план: `docs/superpowers/{specs,plans}/2026-06-18-access-control-and-admin*`.
- **Фаза 2 — СПЕКА-ЧЕРНОВИК** (инструменты + слой прав на действия + меню задач + аудит).
  Часть ядра (хранилище/права доступа) уже заложена слоем выше. Требует брейншторма.
- **Фаза 3 — СПЕКА-ЧЕРНОВИК** (computer-use на офисном ПК). Требует брейншторма.

## Ключевые решения (зафиксированы)

- **Язык/стек:** Python 3.10+, Pydantic AI (LLM-провайдер настраивается через `agent.provider`:
  `openrouter`/`anthropic`; HR по умолчанию — OpenRouter + `minimax/minimax-m3`), aiogram v3, PyYAML, python-dotenv.
  Ключ провайдера в env: `OPENROUTER_API_KEY` или `ANTHROPIC_API_KEY`.
- **Изоляция:** один кодбейс, **один процесс на департамент** (`python -m openclaw --config <yaml>`).
  Изоляция памяти/файлов на уровне ОС; `department.id` задаёт `data/<id>/` и `logs/<id>.log`.
- **Конфиг на департамент:** всё различие ботов — в YAML + файле промпта; секреты только в `.env`.
- **Агент:** `instructions=` (не `system_prompt=`) — инструкции переинъектируются каждый запуск
  и не сохраняются в истории; история диалога ведётся отдельно через `message_history`.
- **Автономность (цель):** полный доступ + автономное выполнение, но через **настраиваемый
  слой прав** на задачу/департамент (`auto` / `confirm` / `draft`) + аудит + kill-switch.
  Реализуется в Фазе 2+, заложены точки расширения.
- **Среда исполнения:** гибрид сервер+API (основное) + офисный ПК для систем без API (Фаза 3).

## Структура репозитория

```
src/openclaw/
  config.py     # pydantic-модели конфига + load_config (валидация при старте)
  agent.py      # Deps, load_prompt, build_model (провайдер), build_agent
  access.py     # Role(enum), resolve_role, проверки прав, parse_admin_ids
  archive.py    # ChatArchive — JSONL-архив диалога + восстановление контекста
  services.py   # Services — бандл зависимостей для хендлеров
  storage/db.py + storage/users.py   # SQLite-подключение + UserStore (whitelist/роли/заявки)
  onboarding.py # FSM самозапроса доступа + approve/deny заявок
  admin.py      # inline-панель /admin (управление доступом и ролями)
  bot.py        # aiogram-хендлеры (гейт по роли) + build_dispatcher(services)
  __main__.py   # точка входа: конфиг → БД/архив/агент → диспетчер → polling
config/
  hr.example.yaml + prompts/hr.md   # пример департамента
tests/          # config/storage/access/archive/agent/bot/onboarding/admin/wiring + conftest
docs/
  ROADMAP.md                         # дорожная карта всех фаз — ЧИТАТЬ ВТОРЫМ
  superpowers/specs/                 # дизайн-документы по фазам
  superpowers/plans/                 # детальные планы реализации (по фазам)
```

## Запуск и тесты

```bash
python -m venv .venv && . .venv/Scripts/activate   # Linux/macOS: . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                           # 65 тестов, без обращений к API
python -m openclaw --config config/hr.yaml          # поднять бота (нужны .env: токен + ключ)
```

## Конвенции

- **TDD:** тест → провал → реализация → зелёный → коммит. Тесты не ходят в сеть
  (`ALLOW_MODEL_REQUESTS=False`; в conftest есть фиктивный `ANTHROPIC_API_KEY` для
  конструирования Agent — реальные вызовы запрещены).
- **Частые осмысленные коммиты.** Сообщения коммитов заканчивать строкой:
  `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- **Секреты только в env/.env** (в репозиторий не коммитим; `.env`, `data/`, `logs/` в .gitignore).
- **Один файл = одна ответственность**, файлы небольшие.

## Как продолжать проект (в новом чате)

1. Прочитай `CLAUDE.md` (этот файл) и `docs/ROADMAP.md`.
2. Выбери фазу/задачу из роадмапа.
3. Для новой фазы соблюдай процесс: **брейншторм → спека (`docs/superpowers/specs/`) →
   план (`docs/superpowers/plans/`) → реализация субагентами** (skills: `superpowers:brainstorming`,
   `writing-plans`, `subagent-driven-development`).
4. Не реализуй Фазы 2/3 «с листа» — их спеки сейчас черновики; сначала брейншторм, чтобы
   снять открытые вопросы (см. раздел Open Questions в каждой спеке и в ROADMAP).
```

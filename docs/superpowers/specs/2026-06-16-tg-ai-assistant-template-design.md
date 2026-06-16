# Дизайн: Шаблон Telegram-ассистента для департаментов («OpenClaw»)

- **Дата:** 2026-06-16
- **Статус:** Утверждён к реализации (Фаза 1 / MVP)
- **Автор:** brainstorming-сессия

---

## 1. Контекст и проблема

Руководящий штаб тратит много времени на рутинные задачи. Цель — набор Telegram-ботов
(по одному на департамент), где каждый бот — это AI-агент («OpenClaw») на базе Anthropic
API, который понимает инструкции своего департамента и помогает сотрудникам.

Планируются как минимум 4 бота: **HR, Планирование, Финансы, Операционка**; далее ещё.
У каждого со временем будет ~10 рутинных задач (шаблонных и сложных). В перспективе агент
должен уметь **сам выполнять действия** (почта, файлы/диск, действия на ПК), в т.ч.
автономно — поэтому архитектура закладывает места под инструменты и слой прав, но
**в Фазе 1 они не реализуются**.

### Что такое «OpenClaw»
AI-агент на базе Anthropic API, который не просто отвечает текстом, а (в будущих фазах)
взаимодействует с почтой / файлообменником / ПК пользователя и выполняет действия за
сотрудника. В Фазе 1 — это «мозг» бота, отвечающий на сообщения с учётом инструкций
департамента.

---

## 2. Цели и не-цели

### Цели (Фаза 1 / MVP)
- Лёгкий **переиспользуемый шаблон** Telegram-бота на Python.
- **Один сервис = один бот = один департамент**: отдельный процесс, отдельные данные/логи,
  изоляция памяти и файлов. Добавить бота = добавить YAML-конфиг и поднять ещё один процесс.
- Бот подключается к Telegram и к Anthropic (через **Pydantic AI**), отвечает на сообщения
  с учётом системного промпта департамента.
- Минимальный каркас меню (кнопки-заглушки) + свободный диалог.
- Конфиг и секреты на департамент; валидация конфига при старте.
- Тесты без обращения к реальному API (`TestModel`/`FunctionModel`).

### Не-цели (отложено на будущие фазы)
- Реестр инструментов (email, drive, docgen, http/CRM).
- Слой прав/подтверждений, аудит-лог, kill-switch, белый список (кроме простого
  `allowed_users` — он входит в MVP как дешёвая страховка).
- Меню из 10 реальных задач с формами и шаблонами (`tasks`).
- Computer-use на офисном ПК (отдельный executor-сервис).
- Постоянное хранилище (SQLite) — в MVP история в памяти процесса.
- Webhook-деплой — в MVP long-polling.

---

## 3. Ключевые решения (из брейншторма)

| Вопрос | Решение |
|---|---|
| Что такое OpenClaw | Агент на Anthropic API, выполняющий действия (почта/файлы/ПК) — будущие фазы |
| Уровень автономии | Полный доступ + автономно — целевое; реализуется через **настраиваемый слой прав** (Фаза 2+) |
| Стек | **Python** |
| Среда исполнения | Гибрид: сервер+API (основное) + офисный ПК для систем без API (Фаза 3) |
| Движок агента | **Pydantic AI** (типобезопасные инструменты, structured output, тесты) |
| Развёртывание | **Процесс-на-бота** на департамент (изоляция памяти/файлов) |
| Транспорт Telegram | **aiogram v3**, long-polling в MVP |

### Декомпозиция по фазам
- **Фаза 1 (этот спек):** движок-шаблон + **HR-бот целиком** как вертикальный срез
  (только ответы на сообщения, без инструментов).
- **Фаза 2:** размножение на Планирование/Финансы/Операционку конфигом; реестр инструментов
  (email/drive/docgen) + слой прав/подтверждений + меню реальных задач.
- **Фаза 3:** computer-use на офисном ПК через отдельный executor-сервис.

---

## 4. Архитектура

Один кодбейс — «фабрика ботов». Запускается как **отдельный процесс на департамент**, каждый
читает свой YAML-конфиг и пишет в свою папку данных/логов. Это даёт изоляцию памяти и файлов
на уровне ОС без дублирования кода.

### Поток одного взаимодействия
```
/start → меню департамента (inline-кнопки из конфига)
  → выбор кнопки  → подсказка-затравка → свободный диалог
  → свободное сообщение
       → проверка доступа (allowed_users)
       → загрузка истории диалога пользователя
       → запуск pydantic-ai агента (system prompt департамента)
       → ответ + сохранение истории
  (Фаза 2: действия с побочным эффектом → слой прав: auto / confirm / draft → аудит)
```

### Компоненты (Фаза 1)
| Файл/слой | Назначение |
|---|---|
| `__main__.py` | Точка входа: `python -m openclaw --config <path>`; поднимает бота |
| `bot.py` | aiogram-хендлеры: `/start`, кнопки-заглушки, свободный текст |
| `agent.py` | Фабрика pydantic-ai `Agent` из конфига (модель + system prompt); `Deps` |
| `config.py` | Pydantic-модель конфига департамента + загрузка/валидация YAML |
| `sessions.py` | Хранилище истории диалога в памяти (на пользователя), интерфейс `SessionStore` |

### Структура репозитория
```
tg-ai-assistant-template/
├─ src/openclaw/
│  ├─ __main__.py
│  ├─ bot.py
│  ├─ agent.py
│  ├─ config.py
│  └─ sessions.py
├─ config/
│  ├─ hr.example.yaml
│  └─ prompts/
│     └─ hr.md
├─ tests/
│  ├─ conftest.py
│  ├─ test_config.py
│  ├─ test_agent.py
│  ├─ test_bot.py
│  └─ test_sessions.py
├─ .env.example          # HR_BOT_TOKEN, ANTHROPIC_API_KEY
├─ pyproject.toml
└─ README.md
```

### Запуск ботов (по процессу на департамент)
```
python -m openclaw --config config/hr.yaml        # процесс HR
python -m openclaw --config config/finance.yaml   # отдельный процесс Финансов
```

---

## 5. Формат конфига департамента

Всё, что отличает ботов, — в YAML + файле промпта. Секреты только в `.env`; в YAML лежит
лишь *имя* env-переменной.

### Пример `config/hr.yaml`
```yaml
department:
  id: hr                          # задаёт пути: data/hr/, logs/hr.log
  name: "HR-ассистент"
  bot_token_env: HR_BOT_TOKEN     # имя env-переменной с токеном Telegram

agent:
  model: claude-sonnet-4-6        # opus для сложных, sonnet — дешевле/быстрее
  system_prompt_file: prompts/hr.md   # ИЛИ system_prompt: "..."
  max_tokens: 2048

ui:
  greeting: |
    Привет! Я HR-ассистент 🤝
    Помогу с типовыми задачами. Выберите кнопку или просто напишите вопрос.
  menu:                           # кнопки-заглушки (Фаза 1)
    - { id: leave_request, label: "🏖 Заявка на отпуск" }
    - { id: policy_q,      label: "📋 Вопрос по политикам" }
    - { id: onboarding,    label: "🚀 Онбординг сотрудника" }

access:
  allowed_users: []               # Telegram user id; пусто = все (warning в лог)

# зарезервировано под будущие фазы: tools, tasks, permissions
```

### `config/prompts/hr.md`
Отдельный markdown с инструкциями департамента: личность, тон, границы, что можно/нельзя.
Длинные промпты не засоряют YAML и легко правятся.

### Pydantic-модели (`config.py`)
```python
class DepartmentMeta(BaseModel):
    id: str
    name: str
    bot_token_env: str

class AgentCfg(BaseModel):
    model: str = "claude-sonnet-4-6"
    system_prompt: str | None = None
    system_prompt_file: str | None = None
    max_tokens: int = 2048
    # валидатор: задан ровно один из system_prompt / system_prompt_file

class MenuItem(BaseModel):
    id: str
    label: str

class UICfg(BaseModel):
    greeting: str
    menu: list[MenuItem] = []

class AccessCfg(BaseModel):
    allowed_users: list[int] = []

class DepartmentConfig(BaseModel):
    department: DepartmentMeta
    agent: AgentCfg
    ui: UICfg
    access: AccessCfg = AccessCfg()
```
Кривой YAML падает при старте с понятной ошибкой, а не в рантайме.

### Поведение кнопок в MVP
Нажатие кнопки не запускает сложную логику (её нет в Фазе 1): бот отвечает подсказкой-затравкой
(*«Опишите детали для „Заявка на отпуск“, и я помогу»*) и переводит в свободный диалог.
Реальные сценарии — Фаза 2 (`tasks`/`tools`).

---

## 6. Агент и обработка сообщений

### `agent.py` — фабрика агента
```python
from dataclasses import dataclass
from pydantic_ai import Agent

@dataclass
class Deps:                       # контекст запроса; расширится под инструменты/права
    department_id: str
    user_id: int

def build_agent(cfg: DepartmentConfig) -> Agent[Deps, str]:
    agent = Agent(
        model=f"anthropic:{cfg.agent.model}",
        deps_type=Deps,
        output_type=str,                       # MVP — обычный текст
        system_prompt=load_prompt(cfg.agent),  # из system_prompt или *_file
        model_settings={"max_tokens": cfg.agent.max_tokens},
    )
    # Фаза 2: здесь регистрируются @agent.tool, обёрнутые слоем прав
    return agent
```

### `bot.py` — хендлеры (aiogram v3)
```python
@dp.message(CommandStart())
async def start(m):
    if not allowed(cfg, m.from_user.id):
        return await m.answer("Извините, нет доступа к этому боту.")
    await m.answer(cfg.ui.greeting, reply_markup=menu_keyboard(cfg.ui.menu))

@dp.callback_query(F.data.startswith("menu:"))
async def on_button(c):
    item = find_item(cfg, c.data.removeprefix("menu:"))
    await c.message.answer(f"Опишите детали для «{item.label}», и я помогу.")
    await c.answer()

@dp.message(F.text)
async def on_text(m):
    if not allowed(cfg, m.from_user.id):
        return await m.answer("Извините, нет доступа.")
    history = sessions.get(m.from_user.id)
    await m.bot.send_chat_action(m.chat.id, "typing")
    try:
        result = await agent.run(m.text, message_history=history,
                                 deps=Deps(cfg.department.id, m.from_user.id))
    except Exception:
        log.exception("agent run failed")
        return await m.answer("Упс, что-то пошло не так. Попробуйте ещё раз.")
    sessions.set(m.from_user.id, result.all_messages())
    await m.answer(result.output)
```

### `__main__.py` — запуск процесса-бота
```python
cfg = load_config(args.config)                  # валидируется pydantic
agent = build_agent(cfg)
bot = Bot(token=os.environ[cfg.department.bot_token_env])
dp = build_dispatcher(cfg, agent, InMemorySessions())
dp.run_polling(bot)                             # long-polling: публичный URL не нужен
```

### Ключевые решения
- **Long-polling** в MVP — без домена/вебхука, проще локального запуска. Webhook — при деплое.
- **История диалога** — через `message_history` и `result.all_messages()`; многоходовость из коробки.
- **Доступ** проверяется в каждом апдейте (`allowed_users`, пусто = все + warning).
- **Ошибки** агента не роняют бота: лог + дружелюбный ответ.
- **Стриминг прогресса** (`agent.run_stream` + правка сообщения) — опционально, не в MVP.

---

## 7. Сессии и изоляция данных/логов

### Хранилище истории
`InMemorySessions`: `dict[user_id] -> list[ModelMessage]` в памяти процесса. Через интерфейс
`SessionStore`, чтобы в Фазе 2 безболезненно заменить на SQLite-реализацию.

```python
class SessionStore(Protocol):
    def get(self, user_id: int) -> list[ModelMessage]: ...
    def set(self, user_id: int, messages: list[ModelMessage]) -> None: ...

class InMemorySessions:
    def __init__(self, max_messages: int = 40):  # ограничение роста памяти на пользователя
        self._store: dict[int, list[ModelMessage]] = {}
        self._max = max_messages
    # get/set с обрезкой истории до _max последних сообщений
```

- **Ограничение длины истории** (`max_messages`) защищает от неограниченного роста памяти.
- История теряется при перезапуске — приемлемо для MVP. Постоянство — Фаза 2 (SQLite).

### Изоляция по департаменту
- `department.id` задаёт пути `data/<id>/` и `logs/<id>.log`.
- Каждый департамент = **отдельный процесс** → изоляция памяти на уровне ОС, нет
  пересечения контекста/файлов между ботами.
- Логирование — в файл департамента + stdout; уровень настраивается через env (`LOG_LEVEL`).

---

## 8. Тестирование

Pydantic AI позволяет тестировать **без реальных вызовов API**: `TestModel` (авто-ответы),
`FunctionModel` (заданная логика), `agent.override(model=...)` — своп модели на время теста.

### Защита от случайных реальных вызовов (`conftest.py`)
```python
from pydantic_ai import models
models.ALLOW_MODEL_REQUESTS = False   # реальный запрос к Anthropic в тестах = ошибка
```

### Покрытие по слоям
1. **Конфиг** (`test_config.py`): валидный YAML грузится; заданы оба/ни одного источника
   промпта → `ValidationError`; отсутствие обязательного поля → понятная ошибка.
2. **Агент** (`test_agent.py`): system prompt департамента доходит до модели
   (`FunctionModel`: ищем `SystemPromptPart` с инструкциями в первом запросе `messages`);
   многоходовая история накапливается (`TestModel` + `message_history`).
   *(Точный API Pydantic AI — `AgentInfo`/`SystemPromptPart` — сверяем при реализации.)*
3. **Хендлеры** (`test_bot.py`): вызов хендлеров с мок-`Message` (`AsyncMock`); неразрешённый
   пользователь получает отказ; `/start` отдаёт приветствие + клавиатуру; кнопка → затравка.
4. **Сессии** (`test_sessions.py`): изоляция истории между пользователями; обрезка по
   `max_messages`.

### Инструменты и запуск
- `pytest` + `pytest-asyncio`; опц. `pytest-cov`.
- Команда: `pytest -q`. Ключ Anthropic для тестов не нужен (`ALLOW_MODEL_REQUESTS=False`).
- **Разработка по TDD**: сначала тест слоя (конфиг → агент → хендлер → сессии), потом реализация.

---

## 9. Безопасность (заметки на будущие фазы)

Целевой режим — «полный доступ + автономно», поэтому в Фазе 2+ обязательны:
- **Слой прав на задачу/департамент:** `auto` / `confirm` (подтверждение в Telegram) / `draft`.
- **Аудит-лог** каждого действия с побочным эффектом (кто, когда, задача, аргументы, результат).
- **Белый список пользователей** (в MVP — простой `allowed_users`).
- **Kill-switch / стоп-слово**, лимиты на число вызовов инструментов за задачу (анти-runaway).
- **Секреты только в env/.env**, не в конфиге и не в репозитории.

---

## 10. Критерии готовности (Фаза 1)

- [ ] `python -m openclaw --config config/hr.yaml` поднимает работающего HR-бота.
- [ ] `/start` показывает приветствие и меню-кнопки из конфига.
- [ ] Свободное сообщение получает осмысленный ответ от Claude с учётом промпта департамента.
- [ ] Многоходовый диалог сохраняет контекст в рамках сессии.
- [ ] `allowed_users` ограничивает доступ, когда задан.
- [ ] Невалидный конфиг падает на старте с понятной ошибкой.
- [ ] `pytest -q` зелёный, без обращений к реальному API.
- [ ] `README.md` описывает, как поднять бота на новый департамент (добавить YAML + токен).

---

## 11. Открытые вопросы / точки расширения

- Конкретные провайдеры почты/диска для Фазы 2 (Google Workspace? M365? — уточнить позже).
- Постоянное хранилище: SQLite vs внешняя БД при росте.
- Деплой: systemd-юниты vs контейнеры (по процессу на департамент).
- Модель по умолчанию на департамент (баланс цена/качество): opus vs sonnet.

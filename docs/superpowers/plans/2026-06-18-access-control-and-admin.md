# Access Control & Admin Panel — Implementation Plan

> **For agentic workers:** Execute task-by-task with TDD (test → fail → implement → pass → commit). Steps use checkbox (`- [ ]`) syntax. Branch: `Sanjar`.

**Goal:** Add employee-only access control (whitelist + roles), an inline `/admin` panel, and a file-based JSONL chat archive with context restore — the common template's core runtime layer.

**Architecture:** Per-department SQLite (`data/<id>/openclaw.db`, table `users`) behind a `UserStore`. Pure role logic in `access.py`. JSONL chat archive in `archive.py` replaces `InMemorySessions` as the agent's history source. aiogram built-in FSM (`MemoryStorage`) for ФИО/ID input. Handlers gate on resolved role.

**Tech Stack:** Python 3.10+ (venv 3.14), Pydantic AI, aiogram v3, stdlib `sqlite3`/`json`. No new dependencies.

**Spec:** [docs/superpowers/specs/2026-06-18-access-control-and-admin-design.md](../specs/2026-06-18-access-control-and-admin-design.md)

## Global Constraints

- TDD; tests never hit the network (`ALLOW_MODEL_REQUESTS=False`, dummy keys in conftest).
- No new dependencies. SQLite/JSON via stdlib; FSM via aiogram's built-in `MemoryStorage`.
- Per-department isolation: all state under `data/<department.id>/`.
- User-facing strings in Russian. One file = one responsibility; small files.
- Commit messages end with: `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- Run tests with `.\.venv\Scripts\python.exe -m pytest -q`.

---

## File Structure

- Create `src/openclaw/storage/__init__.py` — package marker.
- Create `src/openclaw/storage/db.py` — `connect(path)`, `init_schema(conn)`.
- Create `src/openclaw/storage/users.py` — `UserRow` dataclass + `UserStore` (CRUD).
- Create `src/openclaw/access.py` — `Role` enum, `parse_admin_ids`, `resolve_role`, permission helpers.
- Create `src/openclaw/archive.py` — `ChatArchive` (JSONL append + history reconstruct).
- Create `src/openclaw/onboarding.py` — onboarding FSM states + handlers/helpers.
- Create `src/openclaw/admin.py` — `/admin` panel keyboards, handlers, callbacks, FSM.
- Create `src/openclaw/services.py` — `Services` dataclass bundling runtime deps.
- Modify `src/openclaw/config.py` — extend `AccessCfg`.
- Modify `src/openclaw/bot.py` — role gating, wire onboarding/admin/archive, admin notifications.
- Modify `src/openclaw/__main__.py` — init db/store/archive, read admin envs, seed, FSM storage.
- Modify `config/hr.example.yaml`, `.env.example` — access config + admin envs.
- Modify `tests/factories.py`, `tests/conftest.py` — helpers (tmp store, fake Message/Callback).

---

### Task 1: Extend AccessCfg

**Files:**
- Modify: `src/openclaw/config.py` (AccessCfg)
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `AccessCfg(allowed_users: list[int] = [], admin_ids_env: str | None = None, admin_secret_env: str | None = None)`.

- [ ] **Step 1 — failing tests** in `tests/test_config.py`:
  - `test_access_admin_envs_default_none`: parse `_base_dict(system_prompt="x")` → `cfg.access.admin_ids_env is None and cfg.access.admin_secret_env is None`.
  - `test_access_admin_envs_parsed`: add `access` with `admin_ids_env: "HR_ADMIN_IDS"` to a config dict → parsed equal.
- [ ] **Step 2** — run, expect AttributeError/FAIL.
- [ ] **Step 3** — implement: add the two optional fields to `AccessCfg`.
- [ ] **Step 4** — run `pytest tests/test_config.py -q`, expect PASS (existing config tests stay green).
- [ ] **Step 5** — commit `feat: AccessCfg admin_ids_env/admin_secret_env`.

---

### Task 2: SQLite connection + schema (`storage/db.py`)

**Files:**
- Create: `src/openclaw/storage/__init__.py` (empty), `src/openclaw/storage/db.py`
- Test: `tests/test_storage_db.py`

**Interfaces:**
- Produces: `connect(db_path: str | Path) -> sqlite3.Connection` (sets `row_factory = sqlite3.Row`, calls `init_schema`); `init_schema(conn) -> None`.
- Schema (`users` table) columns exactly: `telegram_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL DEFAULT '', username TEXT, tg_name TEXT, status TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'employee', source TEXT, requested_at TEXT, decided_at TEXT, decided_by INTEGER, updated_at TEXT`.

- [ ] **Step 1 — failing test** `tests/test_storage_db.py`:
  - `test_schema_creates_users_table(tmp_path)`: `conn = connect(tmp_path/"db.sqlite")`; query `SELECT name FROM sqlite_master WHERE type='table' AND name='users'` returns one row; `PRAGMA table_info(users)` contains all expected column names.
- [ ] **Step 2** — run, expect ImportError/FAIL.
- [ ] **Step 3** — implement `db.py` with `SCHEMA` string + `connect`/`init_schema`.
- [ ] **Step 4** — run `pytest tests/test_storage_db.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: SQLite db connect + users schema`.

---

### Task 3: UserStore CRUD (`storage/users.py`)

**Files:**
- Create: `src/openclaw/storage/users.py`
- Test: `tests/test_storage_users.py`

**Interfaces:**
- Produces:
  - `@dataclass UserRow` with all 11 columns as attributes (types: `telegram_id:int, full_name:str, username:str|None, tg_name:str|None, status:str, role:str, source:str|None, requested_at/decided_at/updated_at:str|None, decided_by:int|None`).
  - `class UserStore(conn)` methods:
    - `get(telegram_id) -> UserRow | None`
    - `list_all() -> list[UserRow]` (ordered by full_name then id)
    - `list_by_status(status) -> list[UserRow]`
    - `list_admins() -> list[UserRow]` (role in ('admin','super_admin') AND status='active')
    - `create_request(telegram_id, full_name, username, tg_name) -> None` (status='pending', source='self', requested_at=now)
    - `add_by_admin(telegram_id, full_name, decided_by) -> None` (status='active', role='employee', source='admin', decided_*)
    - `set_status(telegram_id, status, decided_by) -> None` (sets decided_at=now)
    - `set_role(telegram_id, role) -> None`
    - `touch_identity(telegram_id, username, tg_name) -> None` (UPDATE username/tg_name/updated_at; no-op if absent)
    - `upsert_active(telegram_id, full_name='', role='employee', source='admin') -> None` (INSERT OR IGNORE active row; used for seed)
    - `promote_super(telegram_id, full_name='') -> None` (UPSERT role='super_admin', status='active')
  - All writes set `updated_at=now`; `now` = `datetime.now(timezone.utc).isoformat(timespec="seconds")`.

- [ ] **Step 1 — failing tests** `tests/test_storage_users.py` (use `connect(tmp_path/...)` per test):
  - `test_create_request_then_get`: create_request(1,"Иван","ivan","Иван И") → get(1).status=='pending', role=='employee', source=='self', full_name=='Иван'.
  - `test_approve_sets_active`: create_request → set_status(1,"active",decided_by=99) → status=='active', decided_by==99, decided_at not None.
  - `test_deny_sets_denied`: set_status(1,"denied",99) → status=='denied'.
  - `test_add_by_admin`: add_by_admin(2,"Пётр",99) → status=='active', source=='admin', role=='employee'.
  - `test_set_role_and_list_admins`: add_by_admin(2,...); set_role(2,"admin") → list_admins() contains id 2; employee not listed.
  - `test_touch_identity_updates`: add_by_admin(2,"Пётр",99); touch_identity(2,"petr","Пётр П") → get(2).username=='petr'.
  - `test_upsert_active_idempotent`: upsert_active(3); upsert_active(3) → single row, status=='active'.
  - `test_promote_super`: promote_super(4) → get(4).role=='super_admin', status=='active'.
  - `test_list_by_status`: one pending + one active → list_by_status('pending') has 1.
- [ ] **Step 2** — run, expect ImportError/FAIL.
- [ ] **Step 3** — implement `UserRow` + `UserStore` (parameterized SQL, `INSERT ... ON CONFLICT(telegram_id) DO UPDATE` for upserts; `_row(r)->UserRow` mapper).
- [ ] **Step 4** — run `pytest tests/test_storage_users.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: UserStore CRUD over SQLite`.

---

### Task 4: Role logic (`access.py`)

**Files:**
- Create: `src/openclaw/access.py`
- Test: `tests/test_access.py`

**Interfaces:**
- Produces:
  - `class Role(str, Enum)`: NONE, PENDING, DENIED, EMPLOYEE, ADMIN, SUPER_ADMIN.
  - `parse_admin_ids(raw: str | None) -> set[int]` ("123, 456" → {123,456}; None/""/garbage-safe → ignores non-ints).
  - `resolve_role(user_row, telegram_id: int, env_admin_ids: set[int]) -> Role` (duck-typed row with `.status`,`.role`; logic per spec §6: env super first, None→NONE, denied/pending, else Role(role)).
  - `can_use_bot(role) -> bool` (EMPLOYEE/ADMIN/SUPER_ADMIN).
  - `can_manage_access(role) -> bool` (ADMIN/SUPER_ADMIN).
  - `can_manage_admins(role) -> bool` (SUPER_ADMIN only).

- [ ] **Step 1 — failing tests** `tests/test_access.py` (build rows via a tiny local `SimpleNamespace`):
  - `test_parse_admin_ids`: "1, 2 ,3" → {1,2,3}; None → set(); "x,4" → {4}.
  - `test_env_super_overrides`: resolve_role(None, 7, {7}) == SUPER_ADMIN.
  - `test_none_when_absent`: resolve_role(None, 1, set()) == NONE.
  - `test_pending_and_denied`: rows with status pending/denied → PENDING/DENIED.
  - `test_active_roles`: active employee/admin/super_admin rows → matching Role.
  - `test_permission_helpers`: can_manage_admins(ADMIN) is False, (SUPER_ADMIN) True; can_manage_access(EMPLOYEE) False, (ADMIN) True; can_use_bot(PENDING) False.
- [ ] **Step 2** — run, expect FAIL.
- [ ] **Step 3** — implement `access.py` (no storage import at runtime; `TYPE_CHECKING` only).
- [ ] **Step 4** — run `pytest tests/test_access.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: role resolution and permission helpers`.

---

### Task 5: Chat archive (`archive.py`)

**Files:**
- Create: `src/openclaw/archive.py`
- Test: `tests/test_archive.py`

**Interfaces:**
- Produces:
  - `class ChatArchive(chats_dir: Path, max_messages: int = 40)` (mkdir parents).
  - `append(user_id: int, name: str, direction: str, text: str) -> None` — writes one JSON line `{"ts","uid","name","dir","text"}` to `<chats_dir>/<user_id>.jsonl` (mode `a`, `ensure_ascii=False`).
  - `load_history(user_id: int) -> list[ModelMessage]` — read file, keep last `max_messages` records, map `dir=="in"`→`ModelRequest(parts=[UserPromptPart(content=text)])`, `dir=="out"`→`ModelResponse(parts=[TextPart(content=text)])`; missing file → `[]`.
- Imports: `from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse, UserPromptPart, TextPart`.

- [ ] **Step 1 — failing tests** `tests/test_archive.py`:
  - `test_append_writes_jsonl(tmp_path)`: append(1,"Иван","in","привет"); read file → 1 line, `json.loads` has dir=='in', text=='привет', uid==1.
  - `test_load_history_reconstructs(tmp_path)`: append in/out/in; `h = load_history(1)`; assert len==3, `isinstance(h[0], ModelRequest)`, `isinstance(h[1], ModelResponse)`.
  - `test_load_history_truncates(tmp_path)`: `ChatArchive(tmp_path, max_messages=2)`; append 4 → load_history returns 2 (last two).
  - `test_load_history_missing_file(tmp_path)`: load_history(999) == [].
  - `test_restart_reads_existing(tmp_path)`: append with one instance; new `ChatArchive(tmp_path)` → load_history sees prior records.
- [ ] **Step 2** — run, expect FAIL.
- [ ] **Step 3** — implement `ChatArchive`.
- [ ] **Step 4** — run `pytest tests/test_archive.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: JSONL chat archive with history restore`.

---

### Task 6: Services bundle + test fakes

**Files:**
- Create: `src/openclaw/services.py`
- Modify: `tests/factories.py` (add `make_store(tmp_path)`, fake `Message`/`CallbackQuery`/`Bot`, `make_config` with access)
- Test: covered via later tasks (no standalone test; this is scaffolding folded into Task 7's deliverable — but commit separately for a clean base).

**Interfaces:**
- Produces:
  - `@dataclass Services: cfg: DepartmentConfig; agent: Agent; users: UserStore; archive: ChatArchive; env_admin_ids: set[int]; admin_secret: str | None`.
  - `tests/factories.py`: `make_store(tmp_path) -> UserStore`; `FakeBot` (records `send_message`, `delete_message`); `FakeMessage(text, user_id, username, full_name, bot)` with async `answer`/`bot.send_chat_action`; `FakeCallback(data, user_id, message, bot)` with async `answer`/`message.answer`; `FakeState` (aiogram FSMContext stub: `set_state`, `get_state`, `update_data`, `get_data`, `clear`).
- [ ] **Step 1** — implement `services.py` (dataclass only) and the fakes in `factories.py`.
- [ ] **Step 2** — run full suite `pytest -q` to confirm nothing broke (fakes are additive).
- [ ] **Step 3** — commit `chore: Services bundle and test fakes for handlers`.

---

### Task 7: Bot role-gating, onboarding, secret, archive (`onboarding.py`, `bot.py`)

**Files:**
- Create: `src/openclaw/onboarding.py`
- Modify: `src/openclaw/bot.py`
- Test: `tests/test_onboarding.py`, update `tests/test_bot.py`

**Interfaces:**
- `onboarding.py`: `class Onboarding(StatesGroup): awaiting_full_name = State()`; helpers:
  - `async def start_request(message, state) -> None` — reply «Нет доступа… отправьте ФИО», `state.set_state(Onboarding.awaiting_full_name)`.
  - `async def receive_full_name(message, state, svc: Services) -> None` — `svc.users.create_request(...)`; reply with copyable id (Markdown `` `id` ``); `notify_admins(...)`; `state.clear()`.
  - `async def notify_admins(bot, svc, applicant_row) -> None` — to each id in `svc.env_admin_ids | {a.telegram_id for a in svc.users.list_admins()}` send card + inline `req:approve:<id>` / `req:deny:<id>`.
- `bot.py`:
  - `def resolve(svc, user) -> Role` — `touch_identity` if known, then `access.resolve_role(svc.users.get(uid), uid, svc.env_admin_ids)`.
  - `handle_text` rewritten: secret check first (text == svc.admin_secret → `promote_super`, reply, delete msg); then role: NONE/awaiting → onboarding; PENDING → «заявка на рассмотрении»; DENIED → «обратитесь к администратору»; active roles → archive.load_history → agent.run → archive.append in/out → answer.
  - `build_dispatcher(svc: Services) -> Dispatcher` (replaces `(cfg, agent, sessions)` signature); registers approve/deny callback handlers (`req:approve|deny`) gated by `can_manage_access`.

- [ ] **Step 1 — failing tests** `tests/test_onboarding.py`:
  - `test_unknown_user_prompted_for_name`: FakeMessage from unknown → answered text contains «ФИО»; state set to awaiting_full_name.
  - `test_name_creates_request_and_shows_id`: in awaiting state, send "Иван Иванов" → `svc.users.get(uid).status=='pending'`; reply text contains str(uid); admin FakeBot got a send_message with approve/deny buttons.
  - `test_pending_user_gets_waiting_message`: existing pending user texts → reply «рассмотрении»; agent NOT called.
  - `test_secret_promotes_super`: svc.admin_secret="open"; user texts "open" → `get(uid).role=='super_admin'`; FakeBot.delete_message called.
  - `test_approve_callback_activates`: admin FakeCallback `req:approve:<applicant>` → applicant status=='active'.
  - `test_deny_callback_denies`, `test_non_admin_cannot_approve` (employee callback → no status change).
  - In `tests/test_bot.py`: `test_active_employee_reaches_agent` (override TestModel; archive gets in/out lines) and update existing tests to new `build_dispatcher(svc)` signature.
- [ ] **Step 2** — run, expect FAIL.
- [ ] **Step 3** — implement `onboarding.py` and rewrite `bot.py` handlers + `build_dispatcher(svc)`.
- [ ] **Step 4** — run `pytest tests/test_onboarding.py tests/test_bot.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: role-gated handlers, onboarding, secret, archive wiring`.

---

### Task 8: Admin panel (`admin.py`)

**Files:**
- Create: `src/openclaw/admin.py`
- Modify: `src/openclaw/bot.py` (register admin router/handlers in `build_dispatcher`)
- Test: `tests/test_admin.py`

**Interfaces:**
- `admin.py`:
  - `class AdminFSM(StatesGroup): awaiting_add_id = State(); awaiting_add_name = State()`.
  - `def panel_keyboard(role) -> InlineKeyboardMarkup` — buttons: `adm:users`, `adm:requests`, `adm:add`, and `adm:admins` only if `can_manage_admins(role)`.
  - `async def open_panel(message, svc) -> None` — gate: non-admin → «Команда недоступна.»; else send panel.
  - callbacks (data prefixes): `adm:users`, `adm:requests`, `adm:add`, `adm:admins`, `usr:<id>` (detail), `act:revoke:<id>`, `act:promote:<id>`, `act:demote:<id>`, plus reuse `req:approve|deny:<id>`. Each gated: access ops need `can_manage_access`; promote/demote/admins need `can_manage_admins`; never revoke an env-super.
  - `async def add_id_received` / `add_name_received` (FSM) → `svc.users.add_by_admin(...)`.
  - `def register(dp: Dispatcher, svc: Services) -> None` — wires the `/admin` command, callbacks, FSM.

- [ ] **Step 1 — failing tests** `tests/test_admin.py`:
  - `test_panel_hidden_for_employee`: employee `/admin` → «недоступна»; no keyboard.
  - `test_panel_shown_for_admin`: admin → keyboard has users/requests/add; no `adm:admins`. super → includes `adm:admins`.
  - `test_add_by_id_flow`: super opens add → FSM id then name → `svc.users.get(id).status=='active', source=='admin'`.
  - `test_promote_requires_super`: appointed admin `act:promote:<emp>` → role unchanged + denied answer; super → role=='admin'.
  - `test_revoke_blocks_env_super`: `act:revoke:<env_super_id>` → no change.
  - `test_demote_admin`: super `act:demote:<adminId>` → role=='employee'.
- [ ] **Step 2** — run, expect FAIL.
- [ ] **Step 3** — implement `admin.py`; call `admin.register(dp, svc)` inside `build_dispatcher`.
- [ ] **Step 4** — run `pytest tests/test_admin.py -q`, expect PASS.
- [ ] **Step 5** — commit `feat: inline /admin panel with role-gated actions`.

---

### Task 9: Wiring, config, docs (`__main__.py`, configs, README)

**Files:**
- Modify: `src/openclaw/__main__.py`, `config/hr.example.yaml`, `.env.example`, `README.md`
- Test: update `tests/test_wiring.py`

**Interfaces:**
- `__main__`: build `conn = connect(Path("data", id, "openclaw.db"))`; `users = UserStore(conn)`; `archive = ChatArchive(Path("data", id, "chats"))`; `env_admin_ids = parse_admin_ids(os.environ.get(cfg.access.admin_ids_env)) if cfg.access.admin_ids_env else set()`; `admin_secret = os.environ.get(cfg.access.admin_secret_env) if cfg.access.admin_secret_env else None`; seed `cfg.access.allowed_users` via `upsert_active`; warn if no admin path configured; `svc = Services(...)`; `dp = build_dispatcher(svc)`; `Dispatcher` uses default `MemoryStorage` (FSM).
- `hr.example.yaml`: `access:` gains `admin_ids_env: HR_ADMIN_IDS`, `admin_secret_env: HR_ADMIN_SECRET` (keep `allowed_users`).
- `.env.example`: add `HR_ADMIN_IDS=` and `HR_ADMIN_SECRET=` with comments.
- `README.md`: short "Access & admins" section (roles, ADMIN_IDS/secret, /admin, archive files under data/<id>/chats/).

- [ ] **Step 1 — update** `tests/test_wiring.py`: `test_example_config_loads_and_wires` builds `Services` from the example config on a `tmp_path` db/archive and calls `build_dispatcher(svc)`; assert dispatcher built.
- [ ] **Step 2** — run, expect FAIL (signature mismatch).
- [ ] **Step 3** — implement `__main__` wiring + config/env/README edits.
- [ ] **Step 4** — run full suite `pytest -q`, expect ALL PASS.
- [ ] **Step 5** — commit `feat: wire access control into entrypoint; configs and docs`.

---

### Task 10: Final verification

- [ ] Run `.\.venv\Scripts\python.exe -m pytest -q` — all green.
- [ ] Smoke-build agent+dispatcher from `config/hr.yaml` on a temp db (no network) to confirm startup path.
- [ ] Update `CLAUDE.md`/`ROADMAP.md` status lines (test count, access layer done) and commit `docs: update status after access-control layer`.

## Self-Review

- **Spec coverage:** §1 goals → Tasks 1–9 (access T4/T7, whitelist T3/T7/T8, roles T4/T8, panel T8, SQLite T2/T3, archive T5/T7). §5 schema → T2. §5.1 archive → T5/T7. §6 roles → T4. §7 flows → T7 (onboarding/secret), T8 (panel/add/promote). §8 config → T1/T9. §9 testing → each task's tests. §10 done-criteria → T7/T8/T9/T10.
- **Placeholders:** none — signatures and test names are concrete.
- **Type consistency:** `Services`, `UserRow`, `Role`, `UserStore` method names used identically across Tasks 3/4/6/7/8/9.

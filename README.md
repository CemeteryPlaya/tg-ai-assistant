# OpenClaw — Department Telegram AI Assistant Template

One codebase, one process per department bot. Each bot reads its own YAML config,
answers messages with a Pydantic AI agent using department-specific instructions,
and keeps per-user conversation context in memory.

The LLM provider is configurable per department via `agent.provider`:
`openrouter` (default for the HR example, running MiniMax M3) or `anthropic`.
Each provider reads its API key from the environment — `OPENROUTER_API_KEY` or
`ANTHROPIC_API_KEY` respectively.

## Setup

1. `python -m venv .venv && . .venv/Scripts/activate` (Linux/macOS: `. .venv/bin/activate`)
2. `pip install -e ".[dev]"`
3. `cp .env.example .env` and fill in the provider key (`OPENROUTER_API_KEY` for the
   default HR/MiniMax setup, or `ANTHROPIC_API_KEY` for `provider: anthropic`) and each bot token.
4. `cp config/hr.example.yaml config/hr.yaml` — your runtime config (edit it as needed; it holds no secrets — the token comes from the env var named in `bot_token_env`).

## Run a bot

```bash
python -m openclaw --config config/hr.yaml
```

Run each department in its own process (own logs in `logs/<id>.log`, data in `data/<id>/`).

## Access & admins

Only whitelisted employees can use a bot. State lives per department in
`data/<id>/openclaw.db` (SQLite).

- **Roles:** `super_admin` (manages employees *and* admins) > `admin` (manages
  employee access only) > `employee`.
- **Bootstrap admins:** set `HR_ADMIN_IDS` in `.env` (comma-separated Telegram ids,
  referenced by `access.admin_ids_env`). Optionally set `HR_ADMIN_SECRET` — whoever
  sends that exact phrase to the bot becomes a super-admin.
- **Onboarding:** an unknown user is asked for their ФИО; this creates a request that
  admins approve/deny (the user also gets their copyable id to forward). Admins can
  also add an employee directly by id via the panel.
- **Admin panel:** admins send `/admin` for an inline panel (users, requests, add by
  id, and — for super-admins — managing admins).
- **Chat archive:** each user↔agent exchange is appended to
  `data/<id>/chats/<user_id>.jsonl`; on restart the agent restores context from it.

## Add a new department

1. Create `config/<dept>.yaml` (copy `config/hr.example.yaml`).
2. Set a unique `department.id`, a `bot_token_env` name (e.g. `FINANCE_BOT_TOKEN`),
   and `agent.provider`/`agent.model` (e.g. `openrouter` + `minimax/minimax-m3`).
3. Write instructions in `config/prompts/<dept>.md`.
4. Add the token to `.env` and start another process with `--config config/<dept>.yaml`.

## Test

```bash
pytest -q
```

Tests never call the real API (`ALLOW_MODEL_REQUESTS=False`), so no key is needed.

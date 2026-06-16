# OpenClaw — Department Telegram AI Assistant Template

One codebase, one process per department bot. Each bot reads its own YAML config,
answers messages with a Pydantic AI (Claude) agent using department-specific
instructions, and keeps per-user conversation context in memory.

## Setup

1. `python -m venv .venv && . .venv/Scripts/activate` (Linux/macOS: `. .venv/bin/activate`)
2. `pip install -e ".[dev]"`
3. `cp .env.example .env` and fill in `ANTHROPIC_API_KEY` and each bot token.
4. `cp config/hr.example.yaml config/hr.yaml` — your runtime config (edit it as needed; it holds no secrets — the token comes from the env var named in `bot_token_env`).

## Run a bot

```bash
python -m openclaw --config config/hr.yaml
```

Run each department in its own process (own logs in `logs/<id>.log`, data in `data/<id>/`).

## Add a new department

1. Create `config/<dept>.yaml` (copy `config/hr.example.yaml`).
2. Set a unique `department.id` and a `bot_token_env` name (e.g. `FINANCE_BOT_TOKEN`).
3. Write instructions in `config/prompts/<dept>.md`.
4. Add the token to `.env` and start another process with `--config config/<dept>.yaml`.

## Test

```bash
pytest -q
```

Tests never call the real API (`ALLOW_MODEL_REQUESTS=False`), so no key is needed.

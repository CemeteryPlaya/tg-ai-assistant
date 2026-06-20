from pathlib import Path

import pytest
from pydantic import ValidationError

from openclaw.config import DepartmentConfig, load_config


def _base_dict(**agent_overrides):
    agent = {"model": "claude-sonnet-4-6", "max_tokens": 256}
    agent.update(agent_overrides)
    return {
        "department": {"id": "hr", "name": "HR", "bot_token_env": "HR_BOT_TOKEN"},
        "agent": agent,
        "ui": {"greeting": "Привет!", "menu": [{"id": "leave", "label": "Отпуск"}]},
        "access": {"allowed_users": [111]},
    }


def test_valid_config_parses():
    cfg = DepartmentConfig.model_validate(_base_dict(system_prompt="Ты HR-ассистент."))
    assert cfg.department.id == "hr"
    assert cfg.agent.system_prompt == "Ты HR-ассистент."
    assert cfg.ui.menu[0].id == "leave"
    assert cfg.access.allowed_users == [111]


def test_defaults_applied():
    data = _base_dict(system_prompt="x")
    del data["access"]
    cfg = DepartmentConfig.model_validate(data)
    assert cfg.access.allowed_users == []
    assert cfg.agent.max_tokens == 256


def test_provider_defaults_to_anthropic():
    cfg = DepartmentConfig.model_validate(_base_dict(system_prompt="x"))
    assert cfg.agent.provider == "anthropic"


def test_provider_openrouter_accepted():
    cfg = DepartmentConfig.model_validate(
        _base_dict(system_prompt="x", provider="openrouter")
    )
    assert cfg.agent.provider == "openrouter"


def test_rejects_unknown_provider():
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(_base_dict(system_prompt="x", provider="cohere"))


def test_access_admin_envs_default_none():
    cfg = DepartmentConfig.model_validate(_base_dict(system_prompt="x"))
    assert cfg.access.admin_ids_env is None
    assert cfg.access.admin_secret_env is None


def test_access_admin_envs_parsed():
    data = _base_dict(system_prompt="x")
    data["access"] = {
        "allowed_users": [111],
        "admin_ids_env": "HR_ADMIN_IDS",
        "admin_secret_env": "HR_ADMIN_SECRET",
    }
    cfg = DepartmentConfig.model_validate(data)
    assert cfg.access.admin_ids_env == "HR_ADMIN_IDS"
    assert cfg.access.admin_secret_env == "HR_ADMIN_SECRET"


def test_rejects_both_prompt_sources():
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(
            _base_dict(system_prompt="x", system_prompt_file="prompts/hr.md")
        )


def test_rejects_no_prompt_source():
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(_base_dict())


def test_rejects_missing_required_field():
    data = _base_dict(system_prompt="x")
    del data["department"]["id"]
    with pytest.raises(ValidationError):
        DepartmentConfig.model_validate(data)


def test_load_config_reads_yaml(tmp_path: Path):
    yaml_text = (
        "department:\n"
        "  id: hr\n"
        "  name: HR\n"
        "  bot_token_env: HR_BOT_TOKEN\n"
        "agent:\n"
        "  model: claude-sonnet-4-6\n"
        "  system_prompt: 'Ты HR-ассистент.'\n"
        "ui:\n"
        "  greeting: 'Привет!'\n"
        "  menu: []\n"
    )
    p = tmp_path / "hr.yaml"
    p.write_text(yaml_text, encoding="utf-8")
    cfg = load_config(p)
    assert cfg.department.name == "HR"
    assert cfg.agent.system_prompt == "Ты HR-ассистент."

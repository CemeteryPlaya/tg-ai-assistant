from pathlib import Path

from openclaw.agent import build_agent
from openclaw.bot import build_dispatcher
from openclaw.config import load_config
from openclaw.sessions import InMemorySessions

CONFIG = Path("config/hr.example.yaml")


def test_example_config_loads_and_wires():
    cfg = load_config(CONFIG)
    assert cfg.department.id == "hr"
    # Prompt file is resolved relative to the config file's directory.
    agent = build_agent(cfg, CONFIG.parent)
    dp = build_dispatcher(cfg, agent, InMemorySessions())
    assert dp is not None

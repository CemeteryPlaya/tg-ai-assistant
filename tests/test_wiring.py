from pathlib import Path

from openclaw.agent import build_agent
from openclaw.archive import ChatArchive
from openclaw.bot import build_dispatcher
from openclaw.config import load_config
from openclaw.services import Services
from openclaw.storage.db import connect
from openclaw.storage.users import UserStore

CONFIG = Path("config/hr.example.yaml")


def test_example_config_loads_and_wires(tmp_path: Path):
    cfg = load_config(CONFIG)
    assert cfg.department.id == "hr"
    # Prompt file is resolved relative to the config file's directory.
    agent = build_agent(cfg, CONFIG.parent)
    svc = Services(
        cfg=cfg,
        agent=agent,
        users=UserStore(connect(tmp_path / "db.sqlite")),
        archive=ChatArchive(tmp_path / "chats"),
        env_admin_ids=set(),
        admin_secret=None,
    )
    dp = build_dispatcher(svc)
    assert dp is not None

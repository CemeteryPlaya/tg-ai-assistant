from pathlib import Path

from pydantic_ai import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.test import TestModel

from openclaw.agent import Deps, build_agent, load_prompt
from openclaw.config import AgentCfg
from tests.factories import MARKER, make_config


def test_load_prompt_inline(tmp_path: Path):
    cfg = AgentCfg(system_prompt="inline text")
    assert load_prompt(cfg, tmp_path) == "inline text"


def test_load_prompt_from_file(tmp_path: Path):
    (tmp_path / "p.md").write_text("file text", encoding="utf-8")
    cfg = AgentCfg(system_prompt_file="p.md")
    assert load_prompt(cfg, tmp_path) == "file text"


def test_instructions_reach_model(tmp_path: Path):
    cfg = make_config()  # inline system_prompt contains MARKER
    agent = build_agent(cfg, tmp_path)
    captured: dict[str, str | None] = {}

    def model_fn(messages, info):
        # Pydantic AI attaches agent instructions to the current ModelRequest.
        captured["instructions"] = messages[-1].instructions
        return ModelResponse(parts=[TextPart(content="ok")])

    with agent.override(model=FunctionModel(model_fn)):
        result = agent.run_sync("привет", deps=Deps("hr", 1))

    assert result.output == "ok"
    assert MARKER in (captured["instructions"] or "")


def test_history_accumulates(tmp_path: Path):
    cfg = make_config()
    agent = build_agent(cfg, tmp_path)
    with agent.override(model=TestModel()):
        r1 = agent.run_sync("first", deps=Deps("hr", 1))
        r2 = agent.run_sync(
            "second", message_history=r1.all_messages(), deps=Deps("hr", 1)
        )
    assert len(r2.all_messages()) > len(r1.all_messages())

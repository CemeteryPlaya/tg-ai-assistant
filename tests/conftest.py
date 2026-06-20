"""Shared pytest setup: forbid real model requests in the whole suite."""

import os

from pydantic_ai import models

# Any accidental real call to a provider raises instead of hitting the network.
models.ALLOW_MODEL_REQUESTS = False

# Agent(...) eagerly constructs the Anthropic provider client at __init__ time
# (to validate the model name) even when the model is swapped out later via
# agent.override(...). Provide a dummy key so that construction succeeds in
# tests; ALLOW_MODEL_REQUESTS=False above guarantees it is never used to make
# a real call.
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test-dummy-key")

# Same rationale for the OpenRouter provider: OpenRouterModel(...) builds an
# AsyncOpenAI client at __init__ time and requires a key even when the model is
# overridden in tests. ALLOW_MODEL_REQUESTS=False still blocks any real call.
os.environ.setdefault("OPENROUTER_API_KEY", "sk-or-test-dummy-key")

"""Shared pytest setup: forbid real model requests in the whole suite."""

from pydantic_ai import models

# Any accidental real call to a provider raises instead of hitting the network.
models.ALLOW_MODEL_REQUESTS = False

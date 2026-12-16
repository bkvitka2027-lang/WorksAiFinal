import os
from app.providers.local import LocalProvider
from app.providers.ai import AIProvider
from app.providers.mock import MockProvider


def get_provider():
    name = os.getenv("PROVIDER", "local").lower()
    if name == "ai":
        return AIProvider()
    if name == "mock":
        return MockProvider()
    return LocalProvider()
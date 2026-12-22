"""Generation provider registry."""

from engine.providers.base import GenerationProvider
from engine.providers.higgsfield.adapter import HiggsfieldCLIProvider

__all__ = ["GenerationProvider", "HiggsfieldCLIProvider", "get_provider"]


def get_provider(name: str = "higgsfield") -> GenerationProvider:
    if name != "higgsfield":
        raise ValueError(f"Unsupported provider: {name}. MVP implements Higgsfield only.")
    return HiggsfieldCLIProvider()

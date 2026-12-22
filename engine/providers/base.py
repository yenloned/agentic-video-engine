"""Provider abstraction. Implementations must use real provider interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ProviderStatus:
    name: str
    capability: str
    status: str
    detail: str


@dataclass
class CostEstimate:
    credits: float | None
    reliable: bool
    source: str
    raw: dict[str, Any] = field(default_factory=dict)
    detail: str = ""


@dataclass
class JobResult:
    job_id: str
    status: str
    result_url: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class GenerationProvider(ABC):
    name: str

    @abstractmethod
    def check_connection(self) -> ProviderStatus:
        raise NotImplementedError

    @abstractmethod
    def list_models(self, media_type: str | None = None) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def get_credit_balance(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def estimate_cost(self, model: str, params: dict[str, Any]) -> CostEstimate:
        raise NotImplementedError

    @abstractmethod
    def generate_image(self, model: str, params: dict[str, Any]) -> JobResult:
        raise NotImplementedError

    @abstractmethod
    def generate_video(self, model: str, params: dict[str, Any]) -> JobResult:
        raise NotImplementedError

    @abstractmethod
    def generate_audio(self, model: str, params: dict[str, Any]) -> JobResult:
        raise NotImplementedError

    @abstractmethod
    def get_job_status(self, job_id: str) -> JobResult:
        raise NotImplementedError

    @abstractmethod
    def retrieve_asset(self, job_id: str, destination: Path) -> Path:
        raise NotImplementedError

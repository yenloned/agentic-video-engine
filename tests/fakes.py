from __future__ import annotations

from pathlib import Path

from engine.providers.base import CostEstimate, GenerationProvider, JobResult, ProviderStatus
from tests.conftest import make_color_clip, make_tone


class FakeProvider(GenerationProvider):
    name = "fake"

    def __init__(self, credits: float = 2.0, reliable: bool = True) -> None:
        self.credits = credits
        self.reliable = reliable
        self.jobs: dict[str, dict] = {}
        self.submit_count = 0

    def check_connection(self) -> ProviderStatus:
        return ProviderStatus("fake", "check_connection", "VERIFIED", "fake")

    def list_models(self, media_type: str | None = None) -> list[dict]:
        return [{"job_set_type": "fake_model", "media_type": media_type or "video"}]

    def get_credit_balance(self) -> dict:
        return {"credits": 999}

    def estimate_cost(self, model: str, params: dict) -> CostEstimate:
        if not self.reliable:
            return CostEstimate(None, False, "fake", detail="unreliable")
        return CostEstimate(self.credits, True, "fake")

    def generate_image(self, model: str, params: dict) -> JobResult:
        return self._submit("image")

    def generate_video(self, model: str, params: dict) -> JobResult:
        return self._submit("video")

    def generate_audio(self, model: str, params: dict) -> JobResult:
        return self._submit("audio")

    def get_job_status(self, job_id: str) -> JobResult:
        if job_id not in self.jobs:
            raise KeyError(job_id)
        return JobResult(job_id, "completed", result_url=f"https://example.invalid/{job_id}")

    def retrieve_asset(self, job_id: str, destination: Path) -> Path:
        job = self.jobs[job_id]
        destination.parent.mkdir(parents=True, exist_ok=True)
        if job["kind"] == "audio":
            make_tone(destination)
        elif job["kind"] == "video":
            make_color_clip(destination, "navy")
        else:
            destination.write_bytes(b"fake-image")
        return destination

    def _submit(self, kind: str) -> JobResult:
        self.submit_count += 1
        job_id = f"job-{self.submit_count}"
        self.jobs[job_id] = {"kind": kind}
        return JobResult(job_id, "submitted")

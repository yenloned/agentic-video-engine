"""Higgsfield adapter using the official account-based CLI.

Verified command surface from Higgsfield CLI 1.2.5:
- higgsfield account status --json
- higgsfield model list [--image|--video|--audio] --json
- higgsfield model get <job_type> --json
- higgsfield generate cost <job_type> ... --json
- higgsfield generate create <job_type> ... --json
- higgsfield generate get <job_id> --json
- higgsfield generate wait <job_id> --json
- higgsfield upload create <path>

Live generation, model catalog, and credit quotes remain UNTESTED until a user
authenticates. This adapter never invents prices.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from engine.errors import ProviderError, UnsupportedOperationError
from engine.providers.base import CostEstimate, GenerationProvider, JobResult, ProviderStatus
from engine.providers.higgsfield.cli_runner import resolve_cli, run_cli


class HiggsfieldCLIProvider(GenerationProvider):
    name = "higgsfield"

    def check_connection(self) -> ProviderStatus:
        if not resolve_cli():
            return ProviderStatus(
                name=self.name,
                capability="check_connection",
                status="AUTH_REQUIRED",
                detail=(
                    "Official Higgsfield CLI is not installed. Cursor Marketplace "
                    "connection is a separate path and is not visible to this process."
                ),
            )
        try:
            payload = run_cli(["account", "status"])
        except Exception as exc:  # noqa: BLE001 - mapped to a status object
            message = str(exc)
            status = "AUTH_REQUIRED" if "auth" in message.lower() else "UNKNOWN"
            return ProviderStatus(
                name=self.name,
                capability="check_connection",
                status=status,
                detail=message,
            )
        return ProviderStatus(
            name=self.name,
            capability="check_connection",
            status="VERIFIED",
            detail=_public_account_summary(payload),
        )

    def list_models(self, media_type: str | None = None) -> list[dict[str, Any]]:
        args = ["model", "list"]
        if media_type in {"image", "video", "audio", "text"}:
            args.append(f"--{media_type}")
        payload = run_cli(args)
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in ("models", "items", "data"):
                if isinstance(payload.get(key), list):
                    return payload[key]
        raise ProviderError("Higgsfield model list returned an unexpected shape.")

    def get_credit_balance(self) -> dict[str, Any]:
        payload = run_cli(["account", "status"])
        if not isinstance(payload, dict):
            raise ProviderError("Higgsfield account status returned an unexpected shape.")
        credits = payload.get("credits")
        return {
            "credits": credits,
            "plan": payload.get("subscription_plan_type") or payload.get("plan"),
            "raw_keys": sorted(payload.keys()),
        }

    def estimate_cost(self, model: str, params: dict[str, Any]) -> CostEstimate:
        if not model:
            return CostEstimate(
                credits=None,
                reliable=False,
                source="higgsfield-cli",
                detail="No model selected. Live model discovery is required.",
            )
        args = ["generate", "cost", model, *_params_to_args(params)]
        try:
            payload = run_cli(args, timeout=180)
        except Exception as exc:  # noqa: BLE001
            return CostEstimate(
                credits=None,
                reliable=False,
                source="higgsfield-cli",
                detail=str(exc),
            )
        credits = _extract_credits(payload)
        if credits is None:
            return CostEstimate(
                credits=None,
                reliable=False,
                source="higgsfield-cli",
                raw=payload if isinstance(payload, dict) else {"raw": payload},
                detail="CLI cost response did not include a numeric credits field.",
            )
        return CostEstimate(
            credits=float(credits),
            reliable=True,
            source="higgsfield generate cost",
            raw=payload if isinstance(payload, dict) else {"credits": credits},
        )

    def generate_image(self, model: str, params: dict[str, Any]) -> JobResult:
        return self._create(model, params)

    def generate_video(self, model: str, params: dict[str, Any]) -> JobResult:
        return self._create(model, params)

    def generate_audio(self, model: str, params: dict[str, Any]) -> JobResult:
        return self._create(model, params)

    def get_job_status(self, job_id: str) -> JobResult:
        payload = run_cli(["generate", "get", job_id])
        return _job_result(job_id, payload)

    def wait_for_job(self, job_id: str, timeout: str = "20m") -> JobResult:
        payload = run_cli(
            ["generate", "wait", job_id, "--timeout", timeout],
            timeout=1300,
        )
        return _job_result(job_id, payload)

    def retrieve_asset(self, job_id: str, destination: Path) -> Path:
        result = self.get_job_status(job_id)
        if not result.result_url:
            waited = self.wait_for_job(job_id)
            result = waited
        if not result.result_url:
            raise ProviderError(f"Job {job_id} has no downloadable result URL yet.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        _download(result.result_url, destination)
        return destination

    def _create(self, model: str, params: dict[str, Any]) -> JobResult:
        if not model:
            raise UnsupportedOperationError("A provider-supported model ID is required.")
        payload = run_cli(["generate", "create", model, *_params_to_args(params)], timeout=180)
        job_id = _extract_job_id(payload)
        if not job_id:
            raise ProviderError("Higgsfield create did not return a job ID.")
        return _job_result(job_id, payload)


def _params_to_args(params: dict[str, Any]) -> list[str]:
    args: list[str] = []
    for key, value in params.items():
        if value is None or value == "":
            continue
        flag = "--" + str(key).replace("_", "-")
        if isinstance(value, bool):
            args.extend([flag, "true" if value else "false"])
        elif isinstance(value, (list, tuple)):
            for item in value:
                args.extend([flag, str(item)])
        else:
            args.extend([flag, str(value)])
    return args


def _extract_credits(payload: Any) -> float | None:
    if isinstance(payload, dict):
        for key in ("credits", "estimated_credits", "cost"):
            value = payload.get(key)
            if isinstance(value, (int, float)):
                return float(value)
    return None


def _extract_job_id(payload: Any) -> str | None:
    if isinstance(payload, list) and payload:
        return _extract_job_id(payload[0])
    if isinstance(payload, dict):
        for key in ("id", "job_id", "jobId"):
            if payload.get(key):
                return str(payload[key])
        if isinstance(payload.get("jobs"), list) and payload["jobs"]:
            return _extract_job_id(payload["jobs"][0])
    if isinstance(payload, str) and payload.strip():
        return payload.strip()
    return None


def _extract_result_url(payload: Any) -> str | None:
    if isinstance(payload, list) and payload:
        return _extract_result_url(payload[0])
    if isinstance(payload, str) and payload.startswith("http"):
        return payload
    if isinstance(payload, dict):
        for key in ("result_url", "url", "output_url"):
            value = payload.get(key)
            if isinstance(value, str) and value.startswith("http"):
                return value
        for key in ("results", "outputs", "assets"):
            nested = payload.get(key)
            url = _extract_result_url(nested)
            if url:
                return url
    return None


def _job_result(job_id: str, payload: Any) -> JobResult:
    status = "unknown"
    if isinstance(payload, dict):
        status = str(payload.get("status") or payload.get("state") or "unknown")
    elif isinstance(payload, list) and payload and isinstance(payload[0], dict):
        status = str(payload[0].get("status") or "unknown")
    return JobResult(
        job_id=job_id,
        status=status,
        result_url=_extract_result_url(payload),
        raw=payload if isinstance(payload, dict) else {"payload": payload},
    )


def _download(url: str, destination: Path) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ProviderError("Refusing to download a non-HTTP asset URL.")
    urllib.request.urlretrieve(url, destination)  # noqa: S310 - URL comes from provider job output


def _public_account_summary(payload: Any) -> str:
    if not isinstance(payload, dict):
        return "Account status returned."
    credits = payload.get("credits")
    plan = payload.get("subscription_plan_type") or payload.get("plan")
    parts = []
    if plan:
        parts.append(f"plan={plan}")
    if credits is not None:
        parts.append(f"credits={credits}")
    return ", ".join(parts) or "Authenticated account status received."

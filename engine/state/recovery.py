"""Resume interrupted provider jobs without blindly resubmitting."""

from __future__ import annotations

from typing import Any

from engine.errors import RecoveryError
from engine.providers.base import GenerationProvider

IN_FLIGHT = {
    "queued",
    "running",
    "in_progress",
    "processing",
    "pending",
    "submitted",
    "submitting",
}
TERMINAL_OK = {"completed", "succeeded", "success", "done"}
TERMINAL_FAIL = {"failed", "error", "nsfw", "canceled", "cancelled"}


def recover_interrupted_jobs(
    manifest: dict[str, Any],
    provider: GenerationProvider | None = None,
) -> dict[str, Any]:
    jobs = manifest.get("jobs") or []
    unfinished = [
        job
        for job in jobs
        if str(job.get("status") or "").lower() not in TERMINAL_OK | TERMINAL_FAIL
    ]
    report = {
        "unfinished_jobs": unfinished,
        "resumed": [],
        "blocked": [],
    }
    if not unfinished:
        return report
    if provider is None:
        report["blocked"].append(
            "Unfinished jobs exist. Re-run generate with --resume after the provider is available."
        )
        return report

    for job in unfinished:
        job_id = job.get("job_id")
        if not job_id:
            report["blocked"].append(
                "A previous request may have been submitted without a stored job ID. "
                "Do not retry automatically."
            )
            continue
        try:
            status = provider.get_job_status(str(job_id))
        except Exception as exc:  # noqa: BLE001
            report["blocked"].append(f"Could not reconcile job {job_id}: {exc}")
            continue
        job["status"] = status.status
        job["result_url"] = status.result_url
        report["resumed"].append({"job_id": job_id, "status": status.status})
    return report


def assert_safe_to_submit(
    manifest: dict[str, Any],
    shot_id: str,
    kind: str,
    *,
    allow_new_version: bool = False,
) -> None:
    retry_key = f"{shot_id}:{kind}"
    retries = int((manifest.get("retry_counts") or {}).get(retry_key) or 0)
    max_retries = None
    # max retries is enforced by caller using project config; this guard is about duplicate submits.
    for job in manifest.get("jobs") or []:
        if job.get("shot_id") == shot_id and job.get("kind") == kind:
            status = str(job.get("status") or "").lower()
            if status in IN_FLIGHT or status in {"unknown", ""}:
                raise RecoveryError(
                    f"A {kind} job for {shot_id} may already be in flight "
                    f"(job_id={job.get('job_id')}). Reconcile it before submitting again."
                )
            if status in TERMINAL_OK and job.get("asset_path") and not allow_new_version:
                raise RecoveryError(
                    f"{kind} for {shot_id} already completed. Use targeted regeneration "
                    "to create a new version."
                )
    _ = retries
    _ = max_retries

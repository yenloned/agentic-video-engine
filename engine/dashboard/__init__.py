"""Local read-only workspace dashboard."""

from engine.dashboard.server import serve_dashboard
from engine.dashboard.snapshot import build_workspace_snapshot

__all__ = ["build_workspace_snapshot", "serve_dashboard"]

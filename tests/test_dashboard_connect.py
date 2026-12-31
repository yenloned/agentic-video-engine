from __future__ import annotations

import json
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from engine.credits.cursor_usage import read_cursor_usage, write_usage_snapshot
from engine.dashboard.actions import confirm_official_connect
from engine.dashboard.server import serve_dashboard
from engine.dashboard.snapshot import build_workspace_snapshot
from engine.errors import ValidationError
from engine.pipeline.external_handoff import export_claude_prompt
from tests.helpers import make_ready_project
from tests.test_external_handoff import _external_project
from tests.test_reel_reference import VALID_NOTES, _enable_reel_reference


def _post(url: str, payload: dict) -> dict:
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def test_user_reported_usage_snapshot_makes_other_models_known(repo: Path) -> None:
    make_ready_project(repo)
    result = write_usage_snapshot(12.5, root=repo, source="cli_user_reported")
    assert result["status"] == "KNOWN"
    assert result["percent_used"] == 12.5
    usage = read_cursor_usage(root=repo)
    assert usage["status"] == "KNOWN"
    snapshot = build_workspace_snapshot(repo)
    item = next(entry for entry in snapshot["connections"]["items"] if entry["id"] == "cursor_other_models")
    assert item["status"] == "READY"
    assert item["ready"] is True


def test_usage_write_requires_workspace(repo: Path) -> None:
    try:
        write_usage_snapshot(10, root=repo)
        raise AssertionError("missing workspace should fail")
    except ValidationError:
        pass


def test_official_connect_confirm_does_not_store_passwords(repo: Path) -> None:
    make_ready_project(repo)
    confirm_official_connect("instagram", root=repo)
    snapshot = build_workspace_snapshot(repo)
    item = next(entry for entry in snapshot["connections"]["items"] if entry["id"] == "instagram")
    assert item["status"] == "USER_CONFIRMED"
    assert item["ready"] is True
    payload = json.loads((repo / "workspace" / "cache" / "manual-connect.json").read_text(encoding="utf-8"))
    assert "password" not in payload["instagram"]
    assert payload["instagram"]["method"] == "official_browser"
    assert "token" not in payload["instagram"]


def test_dashboard_http_records_usage_and_connects_without_password_fields(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _enable_reel_reference(project)
    server = serve_dashboard(host="127.0.0.1", port=0, open_browser=False, root=repo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        with urlopen(f"{base}/", timeout=5) as response:
            html = response.read().decode("utf-8")
        assert 'type="password"' not in html
        usage = _post(f"{base}/api/cursor-usage", {"percent_used": 18})
        assert usage["status"] == "KNOWN"
        connected = _post(f"{base}/api/connect", {"target": "muse"})
        assert connected["status"] == "USER_CONFIRMED"
        exported = _post(f"{base}/api/muse/export", {"project": "demo", "pages": ["example.page"]})
        assert exported["status"] == "AWAITING_MANUAL_INPUT"
        imported = _post(f"{base}/api/muse/import", {"project": "demo", "paste": VALID_NOTES})
        assert imported["status"] == "IMPORTED"
        with urlopen(f"{base}/api/snapshot", timeout=5) as response:
            snapshot = json.loads(response.read().decode("utf-8"))
        usage_item = next(item for item in snapshot["connections"]["items"] if item["id"] == "cursor_other_models")
        muse_item = next(item for item in snapshot["connections"]["items"] if item["id"] == "muse")
        assert usage_item["ready"] is True
        assert muse_item["status"] == "USER_CONFIRMED"
        try:
            _post(f"{base}/api/muse/import", {"project": "demo", "paste": "token sk-secret"})
            raise AssertionError("secret paste should fail")
        except HTTPError as exc:
            assert exc.code == 400
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_http_claude_export_and_import(repo: Path) -> None:
    project, episode = _external_project(repo)
    server = serve_dashboard(host="127.0.0.1", port=0, open_browser=False, root=repo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        exported = _post(
            f"{base}/api/claude/export",
            {"project": project.name, "episode": "ep01", "mode": "NEW_EPISODE", "blank": ""},
        )
        assert exported["mode"] == "NEW_EPISODE"
        assert "BLANK" in exported["prompt"]
        from tests.fixtures.claude_story import valid_response

        imported = _post(
            f"{base}/api/claude/import",
            {
                "project": project.name,
                "episode": "ep01",
                "paste": json.dumps(valid_response(request_id=exported["request_id"])),
            },
        )
        assert imported
        prompt = export_claude_prompt(project, episode, mode="NEW_EPISODE")
        assert prompt["prompt"]
    finally:
        server.shutdown()
        server.server_close()

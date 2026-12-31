from __future__ import annotations

import json
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

from engine.cli import main
from engine.dashboard.server import serve_dashboard
from engine.dashboard.snapshot import build_workspace_snapshot, resolve_workspace_file
from engine.errors import ValidationError
from engine.io_utils import read_yaml, write_yaml
from engine.pipeline.reel_reference import export_muse_prompt
from engine.projects import create_project
from tests.helpers import make_ready_project


@pytest.fixture(autouse=True)
def stub_higgsfield_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("engine.dashboard.connections.resolve_cli", lambda: None)


def test_snapshot_guides_when_no_private_project_exists(repo: Path) -> None:
    snapshot = build_workspace_snapshot(repo)
    assert snapshot["project_count"] == 0
    assert snapshot["setup"]["workspace_exists"] is False
    assert snapshot["setup"]["has_projects"] is False
    assert snapshot["guidelines"]
    commands = " ".join(step.get("command") or "" for step in snapshot["next_steps"])
    details = " ".join(step.get("detail") or "" for step in snapshot["next_steps"])
    ids = {step.get("id") for step in snapshot["next_steps"]}
    assert "agentic-video init" in commands
    assert "agentic-video project create my-series" in commands
    assert "examples/sample-project/" in details
    assert "create_workspace" in ids
    assert "create_private_series" in ids
    assert not (repo / "workspace").exists()
    connections = snapshot["connections"]
    ids_found = {item["id"] for item in connections["items"]}
    assert ids_found >= {
        "python",
        "ffmpeg",
        "ffprobe",
        "gitignore",
        "workspace",
        "higgsfield_cli",
        "higgsfield_connection",
        "cursor_other_models",
        "muse",
        "claude",
        "instagram",
    }
    assert connections["local_ready"] is False
    assert connections["paid_generation_ready"] is False
    higgsfield = next(item for item in connections["items"] if item["id"] == "higgsfield_connection")
    assert higgsfield["status"] == "UNTESTED"
    assert higgsfield["ready"] is False
    usage = next(item for item in connections["items"] if item["id"] == "cursor_other_models")
    assert usage["status"] == "UNKNOWN"
    assert usage["ready"] is False
    muse = next(item for item in connections["items"] if item["id"] == "muse")
    assert muse["status"] == "MANUAL"
    assert muse["ready"] is False


def test_snapshot_reads_private_workspace_layout(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    snapshot = build_workspace_snapshot(repo)
    assert snapshot["project_count"] == 1
    item = snapshot["projects"][0]
    assert item["id"] == "demo"
    assert item["references"]["files"]
    paths = {entry["path"] for entry in item["references"]["files"]}
    assert "references.md" in paths
    assert "references/reel-style.md" in paths
    assert any(episode["id"] == "ep01" for episode in item["episodes"])
    assert item["next_steps"]
    assert snapshot["setup"]["has_projects"] is True
    reel = item["reel_reference_status"]
    assert "needed" in reel
    assert "commands" in reel
    assert "reel-reference" in reel["commands"]["check"]
    assert "files" in reel
    assert reel["needed"] is False
    assert reel["files"]["prompt"] is False
    assert (project / "references" / "README.md").is_file()
    readiness_ids = {entry["id"] for entry in item["readiness"]["items"]}
    assert readiness_ids >= {"customization", "character_sheets", "muse_notes", "generation_mode", "models"}
    assert any(entry["id"] == "episode:ep01" for entry in item["readiness"]["items"])
    assert item["generation"]["mode"] == "cli"


def test_snapshot_reports_muse_handoff_state(repo: Path) -> None:
    create_project("reel-dash", repo)
    project = repo / "workspace" / "projects" / "reel-dash"
    config = read_yaml(project / "project.yaml")
    config["reel_reference"] = {
        "required": True,
        "source": "muse",
        "pages": [{"handle": "example.page", "url": "https://www.instagram.com/example.page/"}],
    }
    write_yaml(project / "project.yaml", config)
    snapshot = build_workspace_snapshot(repo)
    item = snapshot["projects"][0]
    reel = item["reel_reference_status"]
    assert reel["needed"] is True
    assert reel["required"] is True
    assert reel["pages"][0]["handle"] == "example.page"
    assert reel["files"]["prompt"] is False
    assert reel["awaiting_muse"] is False
    assert {step["id"] for step in item["next_steps"]} >= {"export_reel_prompt"}
    export_muse_prompt(project, root=repo)
    snapshot = build_workspace_snapshot(repo)
    item = snapshot["projects"][0]
    reel = item["reel_reference_status"]
    assert reel["awaiting_muse"] is True
    assert reel["status"] == "AWAITING_MANUAL_INPUT"
    assert reel["files"]["prompt"] is True
    assert reel["prompt_exported"] is True
    assert "export-prompt" not in " ".join(step.get("command") or "" for step in item["next_steps"] if step.get("id") == "import_reel_notes")
    assert {step["id"] for step in item["next_steps"]} >= {"import_reel_notes"}
    assert (project / "references" / "muse-reel-prompt.md").is_file()


def test_dashboard_http_serves_snapshot_and_blocks_escape(repo: Path) -> None:
    create_project("dash-demo", repo)
    server = serve_dashboard(host="127.0.0.1", port=0, open_browser=False, root=repo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        with urlopen(f"http://{host}:{port}/", timeout=5) as response:
            html = response.read().decode("utf-8")
        assert "Workspace dashboard" in html
        assert "Guide" in html
        assert 'data-lang="en"' in html
        assert 'data-lang="zh-TW"' in html
        with urlopen(f"http://{host}:{port}/static/i18n.js", timeout=5) as response:
            i18n = response.read().decode("utf-8")
        assert "zh-TW" in i18n
        assert "繁中" in html
        with urlopen(f"http://{host}:{port}/api/snapshot", timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["projects"][0]["id"] == "dash-demo"
        assert payload["guidelines"]
        assert payload["projects"][0]["next_steps"]
        assert payload["projects"][0]["next_steps"][0]["id"]
        assert payload["projects"][0]["reel_reference_status"]["commands"]["export"]
        assert payload["connections"]["items"]
        assert payload["projects"][0]["readiness"]["items"]
        with urlopen(f"http://{host}:{port}/static/i18n.js", timeout=5) as response:
            i18n_again = response.read().decode("utf-8")
        assert "museTitle" in i18n_again
        with urlopen(f"http://{host}:{port}/static/app.js", timeout=5) as response:
            app_js = response.read().decode("utf-8")
        assert "renderMusePanel" in app_js
        assert "doThisNow" in app_js
        assert "copy-btn" in app_js
        assert "renderConnections" in app_js
        assert "renderConnectPanel" in app_js
        assert 'type="password"' not in html
        with urlopen(f"http://{host}:{port}/static/i18n.js", timeout=5) as response:
            i18n_board = response.read().decode("utf-8")
        assert "connectionsTitle" in i18n_board
        assert "連線與是否就緒" in i18n_board
        with urlopen(f"http://{host}:{port}/static/i18n.js", timeout=5) as response:
            i18n_labels = response.read().decode("utf-8")
        assert "Character sheet" in i18n_labels
        assert "角色表" in i18n_labels
        try:
            urlopen(
                f"http://{host}:{port}/api/file?project=dash-demo&path=../../../pyproject.toml",
                timeout=5,
            )
            raise AssertionError("path escape should fail")
        except HTTPError as exc:
            assert exc.code == 400
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_http_empty_workspace_includes_first_run_guide(repo: Path) -> None:
    server = serve_dashboard(host="127.0.0.1", port=0, open_browser=False, root=repo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        with urlopen(f"http://{host}:{port}/api/snapshot", timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["project_count"] == 0
        assert payload["next_steps"]
        assert any("init" in (step.get("command") or "") for step in payload["next_steps"])
        assert payload["connections"]["local_ready"] is False
        assert any(item["id"] == "higgsfield_connection" for item in payload["connections"]["items"])
        assert not (repo / "workspace").exists()
    finally:
        server.shutdown()
        server.server_close()


def test_resolve_workspace_file_rejects_escape(repo: Path) -> None:
    create_project("dash-demo", repo)
    try:
        resolve_workspace_file("dash-demo", "../../../pyproject.toml", root=repo)
        raise AssertionError("escape should fail")
    except ValidationError:
        pass


def test_cli_dashboard_rejects_public_bind(repo: Path) -> None:
    assert main(["dashboard", "--host", "0.0.0.0", "--port", "8765", "--no-browser"]) == 1

"""Localhost dashboard server for the private workspace."""

from __future__ import annotations

import json
import mimetypes
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from engine.dashboard.actions import (
    confirm_official_connect,
    export_episode_claude_prompt,
    export_project_muse_prompt,
    import_episode_claude_paste,
    import_project_muse_paste,
    read_handoff_prompt,
    record_cursor_usage,
)
from engine.dashboard.snapshot import (
    IMAGE_SUFFIXES,
    build_project_snapshot,
    build_workspace_snapshot,
    read_workspace_text,
    resolve_workspace_file,
)
from engine.errors import PipelineError, ValidationError
from engine.paths import repo_root

STATIC_DIR = Path(__file__).resolve().parent / "static"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def serve_dashboard(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    root: Path | None = None,
) -> ThreadingHTTPServer:
    if host not in ALLOWED_HOSTS:
        raise ValidationError("The dashboard binds to localhost only.")
    repo = root or repo_root()
    handler = _handler_for(repo)
    server = ThreadingHTTPServer((host, port), handler)
    bound_host, bound_port = server.server_address[:2]
    url = f"http://{bound_host}:{bound_port}/"
    print(f"Workspace dashboard: {url}")
    print("Localhost only. Official logins stay in the browser. No passwords are collected.")
    if open_browser:
        webbrowser.open(url)
    return server


def _handler_for(root: Path):
    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            try:
                if path in {"/", "/index.html"}:
                    self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
                    return
                if path.startswith("/static/"):
                    relative = path[len("/static/") :]
                    self._send_static(relative)
                    return
                if path == "/api/snapshot":
                    self._send_json(build_workspace_snapshot(root))
                    return
                if path.startswith("/api/projects/"):
                    name = path[len("/api/projects/") :].strip("/")
                    if not name or "/" in name:
                        raise ValidationError("Unknown project route.")
                    self._send_json(build_project_snapshot(name, root))
                    return
                if path == "/api/prompt":
                    query = parse_qs(parsed.query)
                    self._send_json(
                        read_handoff_prompt(
                            (query.get("project") or [""])[0],
                            root=root,
                            kind=(query.get("kind") or [""])[0],
                            episode_id=(query.get("episode") or [""])[0],
                        )
                    )
                    return
                if path == "/api/file":
                    query = parse_qs(parsed.query)
                    project = (query.get("project") or [""])[0]
                    relative = (query.get("path") or [""])[0]
                    self._send_json(read_workspace_text(project, relative, root=root))
                    return
                if path == "/media":
                    query = parse_qs(parsed.query)
                    project = (query.get("project") or [""])[0]
                    relative = (query.get("path") or [""])[0]
                    media = resolve_workspace_file(project, relative, root=root)
                    if media.suffix.lower() not in IMAGE_SUFFIXES:
                        raise ValidationError("Only reference images can be shown.")
                    content_type = mimetypes.guess_type(media.name)[0] or "application/octet-stream"
                    self._send_file(media, content_type)
                    return
                self._send_json({"error": "Not found"}, status=404)
            except ValidationError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except PipelineError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:  # pragma: no cover - unexpected server errors
                self._send_json({"error": str(exc)}, status=500)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            try:
                self._assert_local_write()
                payload = self._read_json_body()
                if path == "/api/cursor-usage":
                    self._send_json(record_cursor_usage(payload.get("percent_used"), root=root))
                    return
                if path == "/api/connect":
                    self._send_json(confirm_official_connect(str(payload.get("target") or ""), root=root))
                    return
                if path == "/api/muse/export":
                    pages = payload.get("pages") or []
                    if isinstance(pages, str):
                        pages = [part.strip() for part in pages.split(",") if part.strip()]
                    self._send_json(
                        export_project_muse_prompt(
                            str(payload.get("project") or ""),
                            root=root,
                            pages=list(pages),
                        )
                    )
                    return
                if path == "/api/muse/import":
                    self._send_json(
                        import_project_muse_paste(
                            str(payload.get("project") or ""),
                            str(payload.get("paste") or ""),
                            root=root,
                        )
                    )
                    return
                if path == "/api/claude/export":
                    self._send_json(
                        export_episode_claude_prompt(
                            str(payload.get("project") or ""),
                            str(payload.get("episode") or ""),
                            root=root,
                            blank=str(payload.get("blank") or ""),
                            mode=str(payload.get("mode") or "NEW_EPISODE"),
                        )
                    )
                    return
                if path == "/api/claude/import":
                    self._send_json(
                        import_episode_claude_paste(
                            str(payload.get("project") or ""),
                            str(payload.get("episode") or ""),
                            str(payload.get("paste") or ""),
                            root=root,
                        )
                    )
                    return
                self._send_json({"error": "Not found"}, status=404)
            except ValidationError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except PipelineError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:  # pragma: no cover - unexpected server errors
                self._send_json({"error": str(exc)}, status=500)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

        def _assert_local_write(self) -> None:
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ALLOWED_HOSTS:
                raise ValidationError("Dashboard writes are localhost only.")
            origin = self.headers.get("Origin")
            if origin:
                origin_host = urlparse(origin).hostname
                if origin_host not in ALLOWED_HOSTS:
                    raise ValidationError("Dashboard writes are localhost only.")

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            if length > 1_000_000:
                raise ValidationError("Request body is too large.")
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValidationError("Request body must be JSON.") from exc
            if not isinstance(payload, dict):
                raise ValidationError("Request body must be a JSON object.")
            return payload

        def _send_static(self, relative: str) -> None:
            target = (STATIC_DIR / relative).resolve()
            if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
                raise ValidationError("Invalid static path.")
            if not target.is_file():
                self._send_json({"error": "Not found"}, status=404)
                return
            content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix == ".js":
                content_type = "text/javascript; charset=utf-8"
            elif target.suffix == ".css":
                content_type = "text/css; charset=utf-8"
            self._send_file(target, content_type)

        def _send_file(self, path: Path, content_type: str) -> None:
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
            data = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return DashboardHandler

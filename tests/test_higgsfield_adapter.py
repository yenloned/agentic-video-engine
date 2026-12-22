from __future__ import annotations

from engine.providers.higgsfield.cli_runner import resolve_cli


def test_adapter_does_not_treat_huggingface_hf_as_higgsfield(monkeypatch) -> None:
    monkeypatch.delenv("HIGGSFIELD_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    assert resolve_cli() is None

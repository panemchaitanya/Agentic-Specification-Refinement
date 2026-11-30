"""Tests for the `reqhq app` UI launcher command."""

from __future__ import annotations

from pathlib import Path
import sys

from typer.testing import CliRunner

SRC_DIR = Path(__file__).resolve().parents[2] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import reqhq.cli as cli
from reqhq.cli import app

runner = CliRunner()


def test_streamlit_app_path_finds_repo_app_py() -> None:
    found = cli._streamlit_app_path()
    assert found is not None
    assert found.name == "app.py"
    assert found.is_file()


def test_streamlit_app_path_returns_none_without_checkout(tmp_path: Path) -> None:
    deep = tmp_path / "a" / "b" / "c.py"
    deep.parent.mkdir(parents=True)
    deep.write_text("", encoding="utf-8")
    assert cli._streamlit_app_path(anchor=deep) is None


def test_streamlit_argv_shape(tmp_path: Path) -> None:
    argv = cli._streamlit_argv(tmp_path / "app.py", 8600)
    assert argv[1:4] == ["-m", "streamlit", "run"]
    assert str(tmp_path / "app.py") in argv
    assert "8600" in argv


def test_app_command_errors_without_app_py(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_streamlit_app_path", lambda: None)
    result = runner.invoke(app, ["app"])
    assert result.exit_code == 1
    assert "app.py" in result.output


def test_app_command_execs_streamlit(monkeypatch, tmp_path: Path) -> None:
    fake_app = tmp_path / "app.py"
    fake_app.write_text("# ui", encoding="utf-8")
    monkeypatch.setattr(cli, "_streamlit_app_path", lambda: fake_app)
    calls = []
    monkeypatch.setattr(cli.os, "execvp",
                        lambda exe, argv: calls.append((exe, argv)))
    result = runner.invoke(app, ["app", "--port", "8600"])
    assert result.exit_code == 0
    assert len(calls) == 1
    assert calls[0][1] == cli._streamlit_argv(fake_app, 8600)

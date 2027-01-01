"""The knowledge-ui command: settings file, first run and running-instance reuse."""
import os
from pathlib import Path
import subprocess
import sys

from dotenv import dotenv_values
import pytest

from federation_support import ROOT
from knowledge_ui import cli

CLI = ROOT / "foundation/tools/knowledge-ui/knowledge_ui/cli.py"
MINIMAL = ROOT / "examples/minimal/CATALOG.md"


def run(tmp_path, *args, cwd=None, **extra):
    env = {key: value for key, value in os.environ.items()
           if key not in {"FEDERATION_CATALOG", "KNOWLEDGE_CATALOG", "XDG_CONFIG_HOME"}}
    env.update(HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / "config"), **extra)
    return subprocess.run([sys.executable, str(CLI), "--check-config", *args], cwd=cwd or tmp_path,
                          env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)


def write_env(path, catalog):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"FEDERATION_CATALOG={catalog}\n", encoding="utf-8")


@pytest.mark.skipif(sys.platform != "linux", reason="XDG paths")
def test_default_settings_file_is_loaded(tmp_path):
    write_env(tmp_path / "config/knowledge-management/runtime.env", MINIMAL)
    result = run(tmp_path)
    assert result.returncode == 0, result.stderr
    assert str(MINIMAL) in result.stdout


def test_relative_env_file_overrides_the_default_one(tmp_path):
    write_env(tmp_path / "config/knowledge-management/runtime.env", "/nonexistent/CATALOG.md")
    write_env(tmp_path / "caller dir/my config.env", MINIMAL)
    result = run(tmp_path, "--env-file", "my config.env", cwd=tmp_path / "caller dir")
    assert result.returncode == 0, result.stderr


def test_process_environment_wins_over_the_file(tmp_path):
    write_env(tmp_path / "file.env", "/nonexistent/CATALOG.md")
    result = run(tmp_path, "--env-file", "file.env", FEDERATION_CATALOG=str(MINIMAL))
    assert result.returncode == 0, result.stderr


def test_missing_settings_are_reported_without_prompting(tmp_path):
    missing = run(tmp_path, "--env-file", "none.env")
    assert missing.returncode == 1 and "env file not found" in missing.stderr
    unset = run(tmp_path)
    assert unset.returncode == 2 and "Missing catalog" in unset.stderr


@pytest.mark.parametrize("quote", ["", '"', "'"])
def test_answer_accepts_folder_or_catalog(tmp_path, quote):
    catalog = tmp_path / "my store" / "CATALOG.md"
    catalog.parent.mkdir()
    catalog.write_text("# Catalog\n", encoding="utf-8")
    for answer in (catalog.parent, catalog):
        assert cli.catalog_from_answer(f" {quote}{answer}{quote} ") == catalog.resolve()
    assert cli.catalog_from_answer("") is None
    assert cli.catalog_from_answer(str(tmp_path)) is None


def test_saved_catalog_round_trips_and_keeps_other_settings(tmp_path):
    catalog = tmp_path / "it's 記事 $HOME #1" / "CATALOG.md"
    env_file = tmp_path / "config" / "runtime.env"
    env_file.parent.mkdir()
    env_file.write_text("UI_PORT=7801", encoding="utf-8")
    cli.save_catalog(env_file, catalog)
    values = dotenv_values(env_file, encoding="utf-8")
    assert values["UI_PORT"] == "7801"
    assert Path(values["FEDERATION_CATALOG"]) == catalog


def test_running_instance_is_opened_instead_of_started(monkeypatch):
    opened = []
    monkeypatch.setattr(cli, "default_env_file", lambda: Path("/nonexistent/runtime.env"))
    monkeypatch.setattr(cli, "is_knowledge_ui", lambda url: True)
    monkeypatch.setattr(cli.webbrowser, "open", opened.append)
    monkeypatch.setenv("UI_PORT", "7801")
    monkeypatch.setenv("PYTHONUTF8", "1")
    assert cli.main([]) == 0
    assert opened == ["http://127.0.0.1:7801/"]

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from devflow.cli import main


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's environment from leaking into tests."""
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """An empty git repository on branch ``main`` with a configured identity."""
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.name", "Test User")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "commit.gpgsign", "false")
    _git(path, "config", "tag.gpgsign", "false")
    _git(path, "config", "core.autocrlf", "false")
    return path.resolve()


GitFn = Callable[..., str]


@pytest.fixture
def git() -> GitFn:
    return _git


@pytest.fixture
def commit(repo: Path) -> Callable[..., str]:
    """Create a commit (empty unless files are given) and return its SHA."""

    def make(message: str, files: dict[str, str] | None = None) -> str:
        for name, content in (files or {}).items():
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            _git(repo, "add", name)
        _git(repo, "commit", "-q", "--allow-empty", "--no-verify", "-m", message)
        return _git(repo, "rev-parse", "HEAD")

    return make


@pytest.fixture
def cli(capsys: pytest.CaptureFixture[str]) -> Callable[..., tuple[int, str, str]]:
    """Run the CLI in-process; returns (exit_code, stdout, stderr)."""

    def run(*args: str, cwd: Path | None = None) -> tuple[int, str, str]:
        argv = ["-C", str(cwd), *args] if cwd else list(args)
        code = main(argv)
        out, err = capsys.readouterr()
        return code, out, err

    return run

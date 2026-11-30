"""End-to-end tests that drive the CLI the way a user would."""

import json
import re
from pathlib import Path

import pytest

from devflow import __version__
from devflow.cli import main


def test_version_and_help(cli, capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"devflow {__version__}"

    code, out, _ = cli()
    assert code == 0
    assert "common workflows" in out


def test_extra_args_rejected_for_other_commands(cli) -> None:
    with pytest.raises(SystemExit):
        cli("doctor", "--", "x")


def test_init_then_tasks_and_run(cli, tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "0.1.0"\n')
    code, out, _ = cli("init", cwd=tmp_path)
    assert code == 0 and "python project" in out
    assert (tmp_path / "devflow.toml").is_file()

    code, _, err = cli("init", cwd=tmp_path)
    assert code == 1 and "already exists" in err

    code, out, _ = cli("tasks", cwd=tmp_path)
    assert code == 0 and "check" in out and "after: lint, test" in out

    code, out, _ = cli("tasks", "--json", cwd=tmp_path)
    assert {t["name"] for t in json.loads(out)} >= {"lint", "test", "check"}

    code, out, _ = cli("run", "check", "--dry-run", cwd=tmp_path)
    assert code == 0 and "ruff check ." in out and "pytest" in out


def test_run_without_config(cli, tmp_path: Path) -> None:
    code, _, err = cli("run", "test", cwd=tmp_path)
    assert code == 1 and "devflow init" in err


def test_run_reports_failure_code(cli, tmp_path: Path) -> None:
    (tmp_path / "devflow.toml").write_text('[tasks]\nok = "echo fine"\nboom = "exit 4"\n')
    assert cli("run", "ok", cwd=tmp_path)[0] == 0
    assert cli("run", "boom", cwd=tmp_path)[0] == 4
    code, _, err = cli("run", "bom", cwd=tmp_path)
    assert code == 1 and "did you mean 'boom'" in err


def test_invalid_config_is_reported(cli, tmp_path: Path) -> None:
    (tmp_path / "devflow.toml").write_text('[tasks.t]\ncmd = "x"\ndepnds = []\n')
    code, _, err = cli("tasks", cwd=tmp_path)
    assert code == 1 and "unknown key 'depnds'" in err


def test_explicit_config_flag(cli, tmp_path: Path) -> None:
    (tmp_path / "ci.toml").write_text('[tasks]\nci = "echo ci"\n')
    code, out, _ = cli("--config", "ci.toml", "tasks", cwd=tmp_path)
    assert code == 0 and "ci" in out


def test_changelog_and_release_flow(cli, repo: Path, git, commit) -> None:
    commit(
        "chore: initial", {"VERSION": "1.4.2\n", "devflow.toml": '[bump]\nfiles = ["VERSION"]\n'}
    )
    git(repo, "tag", "v1.4.2")
    git(repo, "remote", "add", "origin", "https://github.com/acme/demo.git")
    commit("feat(api): add search (#7)")
    commit("fix: crash on empty input")

    code, out, _ = cli("changelog", cwd=repo)
    assert code == 0
    assert out.startswith("## Unreleased")
    assert "**api:** add search ([#7](https://github.com/acme/demo/issues/7))" in out
    assert "### Bug Fixes" in out

    code, out, _ = cli("bump", "auto", "--dry-run", cwd=repo)
    assert code == 0 and "suggest: minor" in out and "1.5.0" in out
    assert (repo / "VERSION").read_text() == "1.4.2\n"

    code, out, _ = cli("bump", "auto", "--changelog", "--tag", cwd=repo)
    assert code == 0, out
    assert (repo / "VERSION").read_text() == "1.5.0\n"
    changelog = (repo / "CHANGELOG.md").read_text()
    assert re.search(r"## \[1\.5\.0\] - \d{4}-\d{2}-\d{2}", changelog)
    assert git(repo, "log", "-1", "--format=%s") == "chore(release): v1.5.0"
    assert git(repo, "describe", "--tags") == "v1.5.0"
    assert git(repo, "status", "--porcelain") == ""

    code, _, err = cli("bump", "auto", cwd=repo)
    assert code == 1 and "nothing to release" in err

    code, out, _ = cli("bump", "minor", "--pre", "rc", cwd=repo)
    assert code == 0 and (repo / "VERSION").read_text() == "1.6.0-rc.1\n"


def test_bump_refuses_existing_tag(cli, repo: Path, git, commit) -> None:
    commit("chore: initial", {"VERSION": "1.0.0\n"})
    git(repo, "tag", "v1.0.1")
    code, _, err = cli("bump", "patch", "--tag", cwd=repo)
    assert code == 1 and "already exists" in err
    assert (repo / "VERSION").read_text() == "1.0.0\n"


def test_changelog_write(cli, repo: Path, commit) -> None:
    commit("feat: first feature")
    code, _, _ = cli("changelog", "--write", "--version", "v0.1.0", cwd=repo)
    assert code == 0
    text = (repo / "CHANGELOG.md").read_text()
    assert text.startswith("# Changelog") and "## [0.1.0]" in text


def test_todo_command(cli, tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("# TODO: one\n# FIXME(bob): two\n")
    code, out, _ = cli("todo", cwd=tmp_path)
    assert code == 0 and "2 annotation(s): 1 TODO, 1 FIXME" in out and "(bob)" in out

    code, out, _ = cli("todo", "--format", "json", cwd=tmp_path)
    assert [f["tag"] for f in json.loads(out)] == ["TODO", "FIXME"]

    code, out, _ = cli("todo", "--format", "markdown", cwd=tmp_path)
    assert "| `a.py` | 2 | FIXME | two (bob) |" in out

    code, _, err = cli("todo", "--fail-on", "FIXME", cwd=tmp_path)
    assert code == 1 and "blocking" in err

    code, _, err = cli("todo", "--tag", "TODO", "--fail-on", "FIXME", cwd=tmp_path)
    assert code == 1 and "not being scanned" in err


def test_doctor_command(cli, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("DEVFLOW_DEFINITELY_UNSET", raising=False)
    (tmp_path / "devflow.toml").write_text(
        '[doctor]\ntools = ["git"]\nenv = ["DEVFLOW_DEFINITELY_UNSET"]\n'
    )
    code, out, _ = cli("doctor", cwd=tmp_path)
    assert code == 1 and "1 problem(s) found." in out

    code, out, _ = cli("doctor", "--json", cwd=tmp_path)
    report = json.loads(out)
    assert code == 1 and report["ok"] is False
    assert [c["ok"] for c in report["checks"]] == [True, False]


def test_hooks_command(cli, repo: Path) -> None:
    (repo / "devflow.toml").write_text(
        '[tasks]\nlint = "echo lint"\n\n[hooks]\npre-commit = ["lint"]\n'
    )
    code, out, _ = cli("hooks", "install", cwd=repo)
    assert code == 0 and "pre-commit installed" in out
    code, out, _ = cli("hooks", "status", cwd=repo)
    assert "installed" in out
    code, out, _ = cli("hooks", "uninstall", cwd=repo)
    assert code == 0 and "removed" in out


def test_branches_command(cli, repo: Path, git, commit) -> None:
    commit("chore: init")
    git(repo, "branch", "done")
    code, out, _ = cli("branches", cwd=repo)
    assert code == 0 and "done" in out and "--delete" in out
    code, out, _ = cli("branches", "--delete", cwd=repo)
    assert code == 0 and "deleted done" in out
    code, out, _ = cli("branches", cwd=repo)
    assert "no stale branches" in out


def test_template_command(cli, tmp_path: Path) -> None:
    code, out, _ = cli("template", "list")
    assert code == 0 and "license-mit" in out

    code, _, _ = cli(
        "template", "add", "license-mit", "editorconfig", "--var", "author=Ada", cwd=tmp_path
    )
    assert code == 0
    assert "Ada" in (tmp_path / "LICENSE").read_text()
    assert (tmp_path / ".editorconfig").is_file()

    code, _, err = cli("template", "add", "license-mit", cwd=tmp_path)
    assert code == 1 and "already exists" in err

    code, _, err = cli("template", "add", "gitignore-python", "gitignore-node", cwd=tmp_path)
    assert code == 1 and "multiple templates" in err

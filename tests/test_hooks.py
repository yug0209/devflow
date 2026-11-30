from pathlib import Path

import pytest

from devflow import hooks
from devflow.errors import DevFlowError


def hook_path(repo: Path, name: str) -> Path:
    return repo / ".git" / "hooks" / name


def test_render_hook() -> None:
    script = hooks.render_hook(["lint", "test"], python="/usr/bin/python3")
    assert script.startswith("#!/bin/sh\n")
    assert hooks.MARKER in script
    assert "exec devflow run lint test" in script
    assert "exec /usr/bin/python3 -m devflow run lint test" in script
    assert "'/path with space/python'" in hooks.render_hook(["x"], python="/path with space/python")


def test_install_update_and_uninstall(repo: Path) -> None:
    changes = hooks.install(repo, {"pre-commit": ["lint"], "pre-push": ["test"]})
    assert {(c.hook, c.action) for c in changes} == {
        ("pre-commit", "installed"),
        ("pre-push", "installed"),
    }
    assert hooks.is_managed(hook_path(repo, "pre-commit"))
    assert [row[2] for row in hooks.status(repo, {"pre-commit": ["lint"]})] == ["installed"]

    # Configuration changed -> status reports outdated, reinstall updates in place.
    assert "outdated" in hooks.status(repo, {"pre-commit": ["lint", "test"]})[0][2]
    again = hooks.install(repo, {"pre-commit": ["lint", "test"]})
    assert [(c.hook, c.action) for c in again] == [("pre-commit", "updated")]
    assert "devflow run lint test" in hook_path(repo, "pre-commit").read_text()

    removed = hooks.uninstall(repo)
    assert {c.hook for c in removed} == {"pre-commit", "pre-push"}
    assert not hook_path(repo, "pre-commit").exists()


def test_foreign_hooks_are_preserved(repo: Path) -> None:
    foreign = hook_path(repo, "pre-commit")
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_text("#!/bin/sh\necho mine\n")

    skipped = hooks.install(repo, {"pre-commit": ["lint"]})
    assert [c.action for c in skipped] == ["skipped"]
    assert foreign.read_text() == "#!/bin/sh\necho mine\n"
    assert "conflict" in hooks.status(repo, {"pre-commit": ["lint"]})[0][2]

    forced = hooks.install(repo, {"pre-commit": ["lint"]}, force=True)
    assert [c.action for c in forced] == ["backed-up", "installed"]
    assert hooks.is_managed(foreign)

    actions = [c.action for c in hooks.uninstall(repo)]
    assert actions == ["removed", "restored"]
    assert foreign.read_text() == "#!/bin/sh\necho mine\n"


def test_install_requires_hooks_and_repo(tmp_path: Path, repo: Path) -> None:
    with pytest.raises(DevFlowError, match="no hooks configured"):
        hooks.install(repo, {})
    outside = tmp_path / "outside"
    outside.mkdir()
    with pytest.raises(DevFlowError, match="not inside a git repository"):
        hooks.install(outside, {"pre-commit": ["x"]})

from pathlib import Path

import pytest

from devflow import branches
from devflow.errors import GitError


def test_stale_branches_merged_and_gone(repo: Path, tmp_path: Path, git, commit) -> None:
    commit("chore: init")
    # A bare "remote" so we can create upstream branches and then delete them.
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "-u", "origin", "main")

    git(repo, "branch", "merged-feature")  # same commit as main -> merged
    git(repo, "checkout", "-q", "-b", "squashed-feature")
    commit("feat: work that was squash-merged upstream")
    git(repo, "push", "-q", "-u", "origin", "squashed-feature")
    git(repo, "checkout", "-q", "-b", "wip")
    commit("feat: unfinished")
    git(repo, "checkout", "-q", "main")
    git(repo, "push", "-q", "origin", "--delete", "squashed-feature")
    git(repo, "fetch", "-q", "--prune")

    found = branches.stale_branches(repo, "main")
    assert [(b.name, b.reason) for b in found] == [("merged-feature", "merged")]

    with_gone = branches.stale_branches(repo, "main", include_gone=True)
    assert [(b.name, b.reason) for b in with_gone] == [
        ("merged-feature", "merged"),
        ("squashed-feature", "gone"),
    ]

    for b in with_gone:
        branches.delete(repo, b, force=b.reason == "gone")
    remaining = git(repo, "branch", "--format=%(refname:short)").split()
    assert sorted(remaining) == ["main", "wip"]


def test_protected_and_current_branches_are_skipped(repo: Path, git, commit) -> None:
    commit("chore: init")
    git(repo, "branch", "develop")
    git(repo, "checkout", "-q", "-b", "current")
    assert branches.stale_branches(repo, "main") == []


def test_missing_base(repo: Path, commit) -> None:
    commit("chore: init")
    with pytest.raises(GitError, match="does not exist"):
        branches.stale_branches(repo, "nope")

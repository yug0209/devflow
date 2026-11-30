"""Find stale local git branches."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from devflow import git
from devflow.errors import GitError

PROTECTED = frozenset({"main", "master", "develop", "development", "trunk", "release"})


@dataclass(frozen=True)
class StaleBranch:
    name: str
    reason: str  # "merged" or "gone"


def stale_branches(repo: Path, base: str, include_gone: bool = False) -> list[StaleBranch]:
    """Local branches fully merged into ``base`` (and, optionally, whose upstream is gone)."""
    git.require_repo(repo)
    if not git.branch_exists(base, repo):
        raise GitError(f"base branch '{base}' does not exist locally")
    skip = PROTECTED | {base, git.current_branch(repo) or ""}

    merged_out = git.git("branch", "--merged", base, "--format=%(refname:short)", cwd=repo)
    result = {
        name: StaleBranch(name, "merged")
        for name in (line.strip() for line in merged_out.splitlines())
        if name and name not in skip
    }
    if include_gone:
        refs = git.git(
            "for-each-ref", "--format=%(refname:short)%09%(upstream:track)", "refs/heads", cwd=repo
        )
        for line in refs.splitlines():
            name, _, track = line.partition("\t")
            if track.strip() == "[gone]" and name not in skip and name not in result:
                result[name] = StaleBranch(name, "gone")
    return sorted(result.values(), key=lambda b: b.name)


def delete(repo: Path, branch: StaleBranch, force: bool = False) -> None:
    git.git("branch", "-D" if force else "-d", branch.name, cwd=repo)

"""Thin wrappers around the ``git`` command line."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from devflow.errors import GitError

# ASCII unit/record separators keep commit parsing robust against any message content.
_FIELD = "\x1f"
_RECORD = "\x1e"


@dataclass(frozen=True)
class Commit:
    sha: str
    subject: str
    body: str = ""

    @property
    def short_sha(self) -> str:
        return self.sha[:7]


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    """Run ``git`` and return stripped stdout. Raises :class:`GitError` on failure."""
    if shutil.which("git") is None:
        raise GitError("git is not installed or not on PATH")
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if check and proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise GitError(f"git {' '.join(args)} failed: {detail}")
    return proc.stdout.strip()


def is_repo(cwd: Path) -> bool:
    try:
        return git("rev-parse", "--is-inside-work-tree", cwd=cwd, check=False) == "true"
    except GitError:
        return False


def require_repo(cwd: Path) -> None:
    if not is_repo(cwd):
        raise GitError(f"{cwd} is not inside a git repository")


def toplevel(cwd: Path) -> Path:
    return Path(git("rev-parse", "--show-toplevel", cwd=cwd))


def hooks_dir(cwd: Path) -> Path:
    """Directory git reads hooks from (respects ``core.hooksPath`` and worktrees)."""
    path = Path(git("rev-parse", "--git-path", "hooks", cwd=cwd))
    return path if path.is_absolute() else (cwd / path).resolve()


def current_branch(cwd: Path) -> str | None:
    name = git("branch", "--show-current", cwd=cwd, check=False)
    return name or None


def branch_exists(name: str, cwd: Path) -> bool:
    proc = git("rev-parse", "--verify", "--quiet", f"refs/heads/{name}", cwd=cwd, check=False)
    return bool(proc)


def default_branch(cwd: Path) -> str:
    """Best guess at the repository's main branch."""
    ref = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", cwd=cwd, check=False)
    if ref.startswith("refs/remotes/origin/"):
        return ref.removeprefix("refs/remotes/origin/")
    for candidate in ("main", "master", "trunk", "develop"):
        if branch_exists(candidate, cwd):
            return candidate
    return current_branch(cwd) or "main"


def latest_tag(cwd: Path, prefix: str = "v") -> str | None:
    """Most recent tag reachable from HEAD that looks like ``<prefix><number>...``."""
    tag = git("describe", "--tags", "--abbrev=0", f"--match={prefix}[0-9]*", cwd=cwd, check=False)
    return tag or None


def commits(cwd: Path, rev_range: str | None = None) -> list[Commit]:
    """Return non-merge commits in ``rev_range`` (default: all of HEAD), newest first."""
    args = ["log", "--no-merges", f"--format=%H{_FIELD}%s{_FIELD}%b{_RECORD}"]
    if rev_range:
        args.append(rev_range)
    if not git("rev-parse", "--verify", "--quiet", "HEAD", cwd=cwd, check=False):
        return []  # no commits yet
    out = git(*args, cwd=cwd)
    result: list[Commit] = []
    for record in out.split(_RECORD):
        record = record.strip("\n")
        if not record:
            continue
        sha, subject, body = [*record.split(_FIELD), "", ""][:3]
        result.append(Commit(sha=sha.strip(), subject=subject.strip(), body=body.strip()))
    return result


def remote_url(cwd: Path, remote: str = "origin") -> str | None:
    url = git("remote", "get-url", remote, cwd=cwd, check=False)
    return url or None


_GITHUB_URL = re.compile(
    r"^(?:https?://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)"
    r"(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?$"
)


def github_slug(url: str | None) -> str | None:
    """Return ``owner/repo`` for a GitHub remote URL, else ``None``."""
    if not url:
        return None
    match = _GITHUB_URL.match(url.strip())
    return f"{match['owner']}/{match['repo']}" if match else None


def list_files(cwd: Path) -> list[Path]:
    """Tracked and untracked-but-not-ignored files, relative to ``cwd``."""
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=cwd)
    seen: dict[str, None] = {}
    for name in out.split("\0"):
        if name:
            seen.setdefault(name, None)
    return [Path(name) for name in seen]

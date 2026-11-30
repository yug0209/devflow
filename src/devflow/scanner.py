"""Find TODO / FIXME style annotations in source files."""

from __future__ import annotations

import fnmatch
import os
import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from devflow import git

# Directories never worth scanning when git is unavailable.
SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        "dist",
        "build",
        "target",
        ".next",
        ".idea",
        ".vscode",
    }
)
MAX_FILE_BYTES = 1_000_000


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    tag: str
    text: str
    author: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


# A tag only counts at the start of a line or right after a comment marker, so prose
# such as "list TODO/FIXME annotations" or `tags = ["TODO"]` is not reported.
_COMMENT_START = r"(?:^[ \t]*|(?:#+|/{2,}|/\*+|\*|<!--|-{2,}|;+|%+)[ \t]*)"


def build_pattern(tags: Sequence[str]) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(t) for t in sorted(tags, key=len, reverse=True))
    return re.compile(
        rf"{_COMMENT_START}(?P<tag>{alternatives})(?=[\s:(]|$)"
        r"(?:\((?P<author>[^)]*)\))?:?[ \t]*(?P<text>.*)$"
    )


def iter_files(root: Path, paths: Sequence[Path] = (), exclude: Sequence[str] = ()) -> list[Path]:
    """Return candidate files (relative to ``root``), honouring .gitignore when possible."""
    if git.is_repo(root):
        files = git.list_files(root)
    else:
        files = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            base = Path(dirpath).relative_to(root)
            files.extend(base / name for name in sorted(filenames))

    if paths:
        prefixes = [_relative(p, root) for p in paths]
        files = [f for f in files if any(_is_within(f, prefix) for prefix in prefixes)]

    return [f for f in files if not _excluded(f, exclude)]


def scan(
    root: Path,
    tags: Sequence[str],
    paths: Sequence[Path] = (),
    exclude: Sequence[str] = (),
) -> list[Finding]:
    pattern = build_pattern(tags)
    findings: list[Finding] = []
    for rel in iter_files(root, paths, exclude):
        findings.extend(scan_file(root / rel, rel.as_posix(), pattern))
    return findings


def scan_file(path: Path, display: str, pattern: re.Pattern[str]) -> Iterable[Finding]:
    try:
        if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            return []
        data = path.read_bytes()
    except OSError:
        return []
    if b"\0" in data[:8192]:
        return []  # binary
    return scan_file_text(data.decode("utf-8", errors="replace"), pattern, display)


def scan_file_text(text: str, pattern: re.Pattern[str], display: str = "<text>") -> list[Finding]:
    results = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = pattern.search(line)
        if match:
            results.append(
                Finding(
                    path=display,
                    line=lineno,
                    tag=match["tag"],
                    text=_clean(match["text"]),
                    author=(match["author"] or "").strip() or None,
                )
            )
    return results


def _clean(text: str) -> str:
    text = text.strip()
    for closer in ("*/", "-->", "#}", "%>", "--}}"):
        if text.endswith(closer):
            text = text[: -len(closer)].rstrip()
    return text


def _relative(path: Path, root: Path) -> Path:
    absolute = path if path.is_absolute() else (Path.cwd() / path)
    try:
        return absolute.resolve().relative_to(root.resolve())
    except ValueError:
        return path


def _is_within(path: Path, prefix: Path) -> bool:
    if str(prefix) in ("", "."):
        return True
    return path == prefix or prefix in path.parents


def _excluded(path: Path, patterns: Sequence[str]) -> bool:
    posix = path.as_posix()
    for pattern in patterns:
        pat = pattern.rstrip("/")
        if fnmatch.fnmatch(posix, pat) or fnmatch.fnmatch(posix, f"{pat}/*"):
            return True
        if posix.startswith(pat + "/"):
            return True
    return False

"""Locate, read, and rewrite version strings inside project files."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from devflow.config import VersionFile
from devflow.errors import DevFlowError
from devflow.semver import SEMVER_PATTERN

_V = rf"(?P<version>{SEMVER_PATTERN})"

# Built-in patterns, chosen by file name. Only the first match in a file is updated.
_BY_NAME: dict[str, str] = {
    "package.json": rf'"version"\s*:\s*"{_V}"',
    "pyproject.toml": rf'(?m)^version\s*=\s*["\']{_V}["\']',
    "Cargo.toml": rf'(?m)^version\s*=\s*"{_V}"',
    "setup.cfg": rf"(?m)^version\s*=\s*{_V}\s*$",
    "VERSION": rf"(?m)^\s*{_V}\s*$",
    "version.txt": rf"(?m)^\s*{_V}\s*$",
}
_PYTHON = rf'(?m)^__version__\s*(?::\s*str\s*)?=\s*["\']{_V}["\']'
_GENERIC = rf'(?i)\bversion\b["\']?\s*[:=]\s*["\']?{_V}'

# Files `devflow init` and `devflow bump` look for when none are configured.
AUTO_DETECT = ("package.json", "pyproject.toml", "Cargo.toml", "setup.cfg", "VERSION")


@dataclass(frozen=True)
class Located:
    file: VersionFile
    path: Path
    version: str
    span: tuple[int, int]


def pattern_for(file: VersionFile) -> re.Pattern[str]:
    if file.pattern:
        before, _, after = file.pattern.partition("{version}")
        return re.compile(re.escape(before) + _V + re.escape(after))
    name = Path(file.path).name
    if name in _BY_NAME:
        return re.compile(_BY_NAME[name])
    if name.endswith(".py"):
        return re.compile(_PYTHON)
    return re.compile(_GENERIC)


def locate(root: Path, file: VersionFile) -> Located | None:
    path = root / file.path
    if not path.is_file():
        raise DevFlowError(f"version file not found: {file.path}")
    text = _read(path)
    match = pattern_for(file).search(text)
    if not match:
        return None
    return Located(file, path, match["version"], match.span("version"))


def detect(root: Path) -> list[VersionFile]:
    """Find well-known files in ``root`` that contain a static version."""
    found = []
    for name in AUTO_DETECT:
        candidate = VersionFile(name)
        if (root / name).is_file() and locate(root, candidate) is not None:
            found.append(candidate)
    return found


def current_version(root: Path, files: Sequence[VersionFile]) -> tuple[str, list[Located]]:
    """Read the version from every file; they must all agree."""
    if not files:
        raise DevFlowError(
            "no version files found. Configure them in devflow.toml:\n\n"
            '  [bump]\n  files = ["pyproject.toml", "src/app/__init__.py"]\n'
        )
    located: list[Located] = []
    for file in files:
        loc = locate(root, file)
        if loc is None:
            hint = f" with pattern {file.pattern!r}" if file.pattern else ""
            raise DevFlowError(f"no version string found in {file.path}{hint}")
        located.append(loc)
    versions = {loc.version for loc in located}
    if len(versions) > 1:
        detail = ", ".join(f"{loc.file.path}={loc.version}" for loc in located)
        raise DevFlowError(f"version files disagree: {detail}")
    return located[0].version, located


def write_version(located: Sequence[Located], new_version: str) -> list[Path]:
    changed = []
    for loc in located:
        text = _read(loc.path)
        start, end = loc.span
        if text[start:end] != loc.version:
            raise DevFlowError(f"{loc.file.path} changed while bumping; aborting")
        with loc.path.open("w", encoding="utf-8", newline="") as fh:  # keep line endings
            fh.write(text[:start] + new_version + text[end:])
        changed.append(loc.path)
    return changed


def _read(path: Path) -> str:
    with path.open(encoding="utf-8", newline="") as fh:
        return fh.read()

"""Parse Conventional Commits (https://www.conventionalcommits.org) and render changelogs."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from devflow.git import Commit

_HEADER = re.compile(
    r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^()\r\n]+)\))?(?P<breaking>!)?:\s+(?P<description>.+)$"
)
_BREAKING_FOOTER = re.compile(r"^BREAKING[ -]CHANGE:\s*(?P<text>.+)", re.MULTILINE)
_ISSUE_REF = re.compile(r"(?<![\w/\[])#(\d+)\b")

# (type, heading) in display order. Types not listed fall under "Other Changes".
SECTIONS: tuple[tuple[str, str], ...] = (
    ("feat", "Features"),
    ("fix", "Bug Fixes"),
    ("perf", "Performance"),
    ("refactor", "Refactoring"),
    ("docs", "Documentation"),
    ("revert", "Reverts"),
)
MAINTENANCE_TYPES = frozenset({"build", "chore", "ci", "style", "test"})


@dataclass(frozen=True)
class ConventionalCommit:
    sha: str
    type: str
    scope: str | None
    description: str
    breaking: bool
    breaking_note: str | None = None

    @property
    def short_sha(self) -> str:
        return self.sha[:7]


def parse(commit: Commit) -> ConventionalCommit | None:
    """Parse a commit; returns ``None`` if the subject is not a conventional commit."""
    match = _HEADER.match(commit.subject.strip())
    if not match:
        return None
    footer = _BREAKING_FOOTER.search(commit.body or "")
    return ConventionalCommit(
        sha=commit.sha,
        type=match["type"].lower(),
        scope=match["scope"],
        description=match["description"].strip(),
        breaking=bool(match["breaking"] or footer),
        breaking_note=footer["text"].strip() if footer else None,
    )


def recommend_bump(commits: Iterable[Commit]) -> str | None:
    """Return ``major``/``minor``/``patch`` for the given commits, or ``None`` if empty."""
    level: str | None = None
    for raw in commits:
        parsed = parse(raw)
        if parsed is None:
            level = level or "patch"
            continue
        if parsed.breaking:
            return "major"
        if parsed.type == "feat":
            level = "minor"
        elif level is None:
            level = "patch"
    return level


def render_changelog(
    commits: Iterable[Commit],
    version: str = "Unreleased",
    date: str | None = None,
    github_slug: str | None = None,
    include_all: bool = False,
) -> str:
    """Render a Markdown changelog section in the Keep-a-Changelog style."""
    breaking: list[ConventionalCommit] = []
    grouped: dict[str, list[ConventionalCommit]] = {}
    other: list[tuple[str, str]] = []  # (sha, subject) for non-conventional commits

    for raw in commits:
        parsed = parse(raw)
        if parsed is None:
            if include_all:
                other.append((raw.sha, raw.subject))
            continue
        if parsed.breaking:
            breaking.append(parsed)
        grouped.setdefault(parsed.type, []).append(parsed)

    title = f"## [{version}]" if version != "Unreleased" else "## Unreleased"
    if date:
        title += f" - {date}"
    lines = [title, ""]

    def entry(c: ConventionalCommit, text: str | None = None) -> str:
        scope = f"**{c.scope}:** " if c.scope else ""
        description = _link_issues(text or c.description, github_slug)
        return f"- {scope}{description} ({_sha(c.sha, github_slug)})"

    if breaking:
        lines += ["### Breaking Changes", ""]
        lines += [entry(c, c.breaking_note or c.description) for c in breaking]
        lines.append("")

    known = {t for t, _ in SECTIONS}
    for type_, heading in SECTIONS:
        items = grouped.get(type_, [])
        if items:
            lines += [f"### {heading}", ""]
            lines += [entry(c) for c in items]
            lines.append("")

    if include_all:
        maintenance = [
            c for type_, items in grouped.items() if type_ in MAINTENANCE_TYPES for c in items
        ]
        if maintenance:
            lines += ["### Maintenance", ""]
            lines += [entry(c) for c in maintenance]
            lines.append("")
        extra = [
            c
            for type_, items in grouped.items()
            if type_ not in known and type_ not in MAINTENANCE_TYPES
            for c in items
        ]
        if extra or other:
            lines += ["### Other Changes", ""]
            lines += [entry(c) for c in extra]
            lines += [
                f"- {_link_issues(subject, github_slug)} ({_sha(sha, github_slug)})"
                for sha, subject in other
            ]
            lines.append("")

    if len(lines) == 2:
        lines += ["_No notable changes._", ""]
    return "\n".join(lines)


def prepend_to_changelog(existing: str | None, section: str) -> str:
    """Insert ``section`` above the newest release in an existing changelog."""
    header = "# Changelog\n\nAll notable changes to this project are documented in this file.\n\n"
    if not existing or not existing.strip():
        return header + section.rstrip() + "\n"
    lines = existing.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return "".join(lines[:i]) + section.rstrip() + "\n\n" + "".join(lines[i:])
    body = existing if existing.endswith("\n") else existing + "\n"
    return body + "\n" + section.rstrip() + "\n"


def _sha(sha: str, slug: str | None) -> str:
    short = sha[:7]
    return f"[{short}](https://github.com/{slug}/commit/{sha})" if slug else short


def _link_issues(text: str, slug: str | None) -> str:
    if not slug:
        return text
    return _ISSUE_REF.sub(lambda m: f"[#{m[1]}](https://github.com/{slug}/issues/{m[1]})", text)

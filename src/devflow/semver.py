"""A small, strict implementation of Semantic Versioning 2.0.0 (https://semver.org)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import total_ordering

from devflow.errors import DevFlowError

SEMVER_PATTERN = (
    r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)

_SEMVER = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)

PARTS = ("major", "minor", "patch", "prerelease")


@total_ordering
@dataclass(frozen=True)
class Version:
    major: int
    minor: int
    patch: int
    prerelease: str | None = None
    build: str | None = None

    @classmethod
    def parse(cls, text: str) -> Version:
        match = _SEMVER.match(text.strip())
        if not match:
            raise DevFlowError(f"not a valid semantic version: {text!r}")
        return cls(
            int(match["major"]),
            int(match["minor"]),
            int(match["patch"]),
            match["pre"],
            match["build"],
        )

    def __str__(self) -> str:
        text = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            text += f"-{self.prerelease}"
        if self.build:
            text += f"+{self.build}"
        return text

    # -- precedence (build metadata is ignored, per the spec) ------------
    def _key(self) -> tuple[object, ...]:
        if self.prerelease is None:
            pre: tuple[object, ...] = (1,)
        else:
            idents: list[tuple[int, int | str]] = []
            for ident in self.prerelease.split("."):
                idents.append((0, int(ident)) if ident.isdigit() else (1, ident))
            pre = (0, tuple(idents))
        return (self.major, self.minor, self.patch, pre)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() < other._key()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    # -- bumping ---------------------------------------------------------
    def bump(self, part: str, pre: str | None = None) -> Version:
        """Return the next version.

        * ``major`` / ``minor`` / ``patch`` follow npm semantics: bumping a
          pre-release whose lower components are already zero *finalises* it
          (``2.0.0-rc.1`` → ``major`` → ``2.0.0``).
        * ``pre`` turns the result into a pre-release (``1.3.0-rc.1``).
        * ``prerelease`` increments an existing pre-release counter
          (``1.3.0-rc.1`` → ``1.3.0-rc.2``), or starts one on the next patch.
        """
        if part not in PARTS:
            raise DevFlowError(f"unknown version part {part!r}; expected one of {PARTS}")
        base = replace(self, build=None)
        if part == "prerelease":
            label = pre or _pre_label(self.prerelease) or "rc"
            if self.prerelease and _pre_label(self.prerelease) == label:
                return replace(base, prerelease=f"{label}.{_pre_number(self.prerelease) + 1}")
            if self.prerelease:
                return replace(base, prerelease=f"{label}.1")
            return Version(self.major, self.minor, self.patch + 1, f"{label}.1")

        is_pre = self.prerelease is not None
        if part == "major":
            finalize = is_pre and self.minor == 0 and self.patch == 0
            nxt = Version(self.major + (0 if finalize else 1), 0, 0)
        elif part == "minor":
            finalize = is_pre and self.patch == 0
            nxt = Version(self.major, self.minor + (0 if finalize else 1), 0)
        else:
            nxt = Version(self.major, self.minor, self.patch + (0 if is_pre else 1))
        if pre:
            if is_pre and _pre_label(self.prerelease) == pre and nxt.release == self.release:
                return replace(nxt, prerelease=f"{pre}.{_pre_number(self.prerelease) + 1}")
            return replace(nxt, prerelease=f"{pre}.1")
        return nxt

    @property
    def release(self) -> tuple[int, int, int]:
        return (self.major, self.minor, self.patch)


def _pre_label(pre: str | None) -> str | None:
    if not pre:
        return None
    head = pre.split(".", 1)[0]
    return None if head.isdigit() else head


def _pre_number(pre: str | None) -> int:
    if not pre:
        return 0
    last = pre.rsplit(".", 1)[-1]
    return int(last) if last.isdigit() else 0

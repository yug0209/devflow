"""Minimal, dependency-free terminal output helpers.

Colour is enabled only when writing to a TTY, and honours the ``NO_COLOR``
(https://no-color.org) and ``FORCE_COLOR`` conventions.
"""

from __future__ import annotations

import os
import sys
from typing import TextIO

_CODES = {
    "bold": "1",
    "dim": "2",
    "red": "31",
    "green": "32",
    "yellow": "33",
    "blue": "34",
    "magenta": "35",
    "cyan": "36",
}


class Console:
    def __init__(
        self,
        out: TextIO | None = None,
        err: TextIO | None = None,
        color: bool | None = None,
    ) -> None:
        self.out = out if out is not None else sys.stdout
        self.err = err if err is not None else sys.stderr
        self.color = _should_color(self.out) if color is None else color
        self.unicode = _supports_unicode(self.out)

    # -- styling ---------------------------------------------------------
    def style(self, text: str, *styles: str) -> str:
        if not self.color or not styles:
            return text
        codes = ";".join(_CODES[s] for s in styles)
        return f"\033[{codes}m{text}\033[0m"

    @property
    def ok_mark(self) -> str:
        return "✓" if self.unicode else "OK"

    @property
    def fail_mark(self) -> str:
        return "✗" if self.unicode else "XX"

    @property
    def warn_mark(self) -> str:
        return "!" if not self.unicode else "⚠"

    @property
    def arrow(self) -> str:
        return "▶" if self.unicode else ">"

    # -- output ----------------------------------------------------------
    def print(self, text: str = "") -> None:
        print(text, file=self.out, flush=True)

    def info(self, text: str) -> None:
        self.print(text)

    def success(self, text: str) -> None:
        self.print(f"{self.style(self.ok_mark, 'green', 'bold')} {text}")

    def warn(self, text: str) -> None:
        print(f"{self.style('warning:', 'yellow', 'bold')} {text}", file=self.err, flush=True)

    def error(self, text: str) -> None:
        print(f"{self.style('error:', 'red', 'bold')} {text}", file=self.err, flush=True)

    def heading(self, text: str) -> None:
        self.print(self.style(text, "bold"))


def _should_color(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty())


def _supports_unicode(stream: TextIO) -> bool:
    encoding = getattr(stream, "encoding", None) or "ascii"
    try:
        "✓✗▶⚠".encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True

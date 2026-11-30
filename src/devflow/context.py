"""Shared state handed to every command handler."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from devflow.config import Config, load_config
from devflow.console import Console


@dataclass
class Context:
    cwd: Path
    console: Console
    config_path: Path | None = None
    extra_args: Sequence[str] = ()
    _config: Config | None = field(default=None, repr=False)

    @property
    def config(self) -> Config:
        """The project configuration, loaded lazily on first access."""
        if self._config is None:
            explicit = None
            if self.config_path is not None:
                explicit = (
                    self.config_path
                    if self.config_path.is_absolute()
                    else self.cwd / self.config_path
                )
            self._config = load_config(self.cwd, explicit)
        return self._config

    def path(self, value: str | Path) -> Path:
        """Resolve a user-supplied path relative to the working directory."""
        p = Path(value)
        return p if p.is_absolute() else (self.cwd / p)

"""CLI command modules.

Each module exposes ``register(subparsers)``, which adds a sub-command and sets
``handler`` on the parser defaults. A handler takes ``(args, ctx)`` and returns
an exit code. To add a command, create a module here and list it in COMMANDS.
"""

from __future__ import annotations

from types import ModuleType

from devflow.commands import (
    branches,
    bump,
    changelog,
    doctor,
    hooks,
    init,
    run,
    template,
    todo,
)

COMMANDS: tuple[ModuleType, ...] = (
    init,
    run,
    changelog,
    bump,
    todo,
    doctor,
    branches,
    hooks,
    template,
)

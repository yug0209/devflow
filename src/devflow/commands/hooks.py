"""``devflow hooks`` — manage git hooks that run DevFlow tasks."""

from __future__ import annotations

import argparse

from devflow import hooks as hookslib
from devflow.context import Context


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "hooks",
        help="install git hooks that run your tasks",
        description="Install git hooks defined under [hooks] in devflow.toml, e.g. "
        'pre-commit = ["lint"]. Existing hooks not created by DevFlow are left alone '
        "unless --force is given (they are backed up).",
    )
    actions = p.add_subparsers(dest="action", metavar="<action>", required=True)
    install = actions.add_parser("install", help="install or update configured hooks")
    install.add_argument("--force", action="store_true", help="back up and replace foreign hooks")
    install.set_defaults(handler=handle_install)
    actions.add_parser("uninstall", help="remove DevFlow-managed hooks").set_defaults(
        handler=handle_uninstall
    )
    actions.add_parser("status", help="show configured hooks and their state").set_defaults(
        handler=handle_status
    )


def handle_install(args: argparse.Namespace, ctx: Context) -> int:
    config = ctx.config
    config.require_file()
    changes = hookslib.install(config.root, config.hooks, force=args.force)
    skipped = 0
    for change in changes:
        if change.action == "skipped":
            skipped += 1
            ctx.console.warn(f"{change.hook}: {change.note}")
        elif change.action == "backed-up":
            ctx.console.print(f"  {change.hook}: {change.note}")
        else:
            ctx.console.success(f"{change.hook} {change.action} -> devflow run {change.note}")
    return 1 if skipped else 0


def handle_uninstall(args: argparse.Namespace, ctx: Context) -> int:
    changes = hookslib.uninstall(ctx.config.root)
    if not changes:
        ctx.console.print("No DevFlow-managed hooks installed.")
    for change in changes:
        ctx.console.success(f"{change.hook} {change.action}")
    return 0


def handle_status(args: argparse.Namespace, ctx: Context) -> int:
    config = ctx.config
    config.require_file()
    rows = hookslib.status(config.root, config.hooks)
    if not rows:
        ctx.console.print("No hooks configured. Add a [hooks] table to devflow.toml.")
        return 0
    width = max(len(r[0]) for r in rows)
    for hook, tasks, state in rows:
        color = "green" if state == "installed" else "yellow"
        ctx.console.print(f"  {hook.ljust(width)}  {tasks}  {ctx.console.style(state, color)}")
    return 0

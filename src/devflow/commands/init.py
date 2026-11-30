"""``devflow init`` — create a starter devflow.toml."""

from __future__ import annotations

import argparse

from devflow import project
from devflow.config import CONFIG_FILENAME, find_config
from devflow.context import Context
from devflow.errors import DevFlowError


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "init",
        help="create a starter devflow.toml for this project",
        description="Detect the project type (Python, Node.js, Go, Rust) and write a "
        "devflow.toml with sensible tasks, hooks, and version settings.",
    )
    p.add_argument("--force", action="store_true", help="overwrite an existing devflow.toml")
    p.add_argument("--stdout", action="store_true", help="print the config instead of writing it")
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    console = ctx.console
    starter = project.detect(ctx.cwd)
    content = project.render_config(ctx.cwd, starter)
    if args.stdout:
        console.out.write(content)
        return 0

    target = ctx.cwd / CONFIG_FILENAME
    if target.exists() and not args.force:
        raise DevFlowError(f"{CONFIG_FILENAME} already exists (use --force to overwrite)")
    parent = find_config(ctx.cwd.parent) if ctx.cwd.parent != ctx.cwd else None
    target.write_text(content, encoding="utf-8")

    console.success(f"created {CONFIG_FILENAME} for a {starter.kind} project")
    if parent:
        console.warn(f"a parent config also exists at {parent}; the nearest one wins")
    console.print()
    console.print("Next steps:")
    console.print("  devflow tasks           # list the generated tasks")
    console.print("  devflow doctor          # check your toolchain")
    console.print("  devflow hooks install   # run lint/test automatically on commit/push")
    return 0

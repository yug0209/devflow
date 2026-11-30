"""``devflow run`` and ``devflow tasks`` — the task runner."""

from __future__ import annotations

import argparse
import json

from devflow.context import Context
from devflow.tasks import run_tasks


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "run",
        help="run one or more tasks (and their dependencies)",
        description="Run tasks defined in devflow.toml. Dependencies run first, once each. "
        "Arguments after `--` are appended to the last command of the task.",
        epilog="examples:\n"
        "  devflow run test\n"
        "  devflow run lint test\n"
        "  devflow run test -- -k smoke",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("tasks", nargs="*", metavar="TASK", help="task(s) to run")
    p.add_argument("-n", "--dry-run", action="store_true", help="print commands without running")
    p.add_argument("--no-deps", action="store_true", help="skip task dependencies")
    p.set_defaults(handler=handle_run, accepts_extra=True)

    t = sub.add_parser("tasks", help="list available tasks", description="List configured tasks.")
    t.add_argument("--json", action="store_true", help="output JSON")
    t.set_defaults(handler=handle_tasks)


def handle_run(args: argparse.Namespace, ctx: Context) -> int:
    config = ctx.config
    config.require_file()
    if not args.tasks:
        return _print_tasks(ctx)
    return run_tasks(
        config,
        args.tasks,
        ctx.console,
        extra_args=ctx.extra_args,
        with_deps=not args.no_deps,
        dry_run=args.dry_run,
    )


def handle_tasks(args: argparse.Namespace, ctx: Context) -> int:
    ctx.config.require_file()
    if args.json:
        data = [
            {
                "name": t.name,
                "description": t.description,
                "commands": list(t.commands),
                "depends": list(t.depends),
            }
            for t in ctx.config.tasks.values()
        ]
        ctx.console.print(json.dumps(data, indent=2))
        return 0
    return _print_tasks(ctx)


def _print_tasks(ctx: Context) -> int:
    console, config = ctx.console, ctx.config
    if not config.tasks:
        console.print("No tasks defined. Add some under [tasks] in devflow.toml.")
        return 0
    width = max(len(name) for name in config.tasks)
    console.heading("Available tasks:")
    for task in config.tasks.values():
        summary = task.description or (task.commands[0] if task.commands else "")
        deps = console.style(f" [after: {', '.join(task.depends)}]", "dim") if task.depends else ""
        console.print(f"  {console.style(task.name.ljust(width), 'cyan')}  {summary}{deps}")
    return 0

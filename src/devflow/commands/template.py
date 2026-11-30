"""``devflow template`` — add common project files from built-in templates."""

from __future__ import annotations

import argparse

from devflow import git, templates
from devflow.context import Context
from devflow.errors import DevFlowError


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "template",
        help="add common files: .gitignore, LICENSE, CI workflows, ...",
        description="Generate common project files from built-in templates.",
    )
    actions = p.add_subparsers(dest="action", metavar="<action>", required=True)
    actions.add_parser("list", help="list available templates").set_defaults(handler=handle_list)
    add = actions.add_parser("add", help="write one or more templates into the project")
    add.add_argument("names", nargs="+", metavar="NAME")
    add.add_argument("--force", action="store_true", help="overwrite existing files")
    add.add_argument("--stdout", action="store_true", help="print instead of writing files")
    add.add_argument(
        "--var",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="template variable (project, author, year)",
    )
    add.set_defaults(handler=handle_add)


def handle_list(args: argparse.Namespace, ctx: Context) -> int:
    width = max(len(n) for n in templates.TEMPLATES)
    ctx.console.heading("Available templates:")
    for t in templates.TEMPLATES.values():
        target = ctx.console.style(f"-> {t.target}", "dim")
        ctx.console.print(
            f"  {ctx.console.style(t.name.ljust(width), 'cyan')}  {t.description} {target}"
        )
    return 0


def handle_add(args: argparse.Namespace, ctx: Context) -> int:
    chosen = [templates.get(name) for name in args.names]
    targets = [t.target for t in chosen]
    duplicates = {t for t in targets if targets.count(t) > 1}
    if duplicates:
        raise DevFlowError(f"multiple templates write to {', '.join(sorted(duplicates))}")

    config = ctx.config
    root = config.root if config.found else ctx.cwd
    author = git.git("config", "user.name", cwd=root, check=False) if git.is_repo(root) else None
    variables = templates.default_variables(config.project_name or root.name, author or None)
    for item in args.var:
        key, sep, value = item.partition("=")
        if not sep or not key:
            raise DevFlowError(f"--var expects KEY=VALUE, got {item!r}")
        variables[key.strip()] = value

    if not args.force and not args.stdout:
        existing = [t.target for t in chosen if (root / t.target).exists()]
        if existing:
            raise DevFlowError(f"already exists: {', '.join(existing)} (use --force to overwrite)")

    for t in chosen:
        content = templates.render(t, variables)
        if args.stdout:
            ctx.console.out.write(content)
            continue
        path = root / t.target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        ctx.console.success(f"wrote {t.target} ({t.name})")
    return 0

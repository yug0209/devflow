"""``devflow todo`` — list TODO/FIXME annotations across the codebase."""

from __future__ import annotations

import argparse
import json
from collections import Counter

from devflow import scanner
from devflow.context import Context
from devflow.errors import DevFlowError


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "todo",
        help="find TODO / FIXME / HACK annotations",
        description="Scan files (respecting .gitignore) for annotations such as TODO and "
        "FIXME. Use --fail-on in CI to block merges that add, say, FIXMEs.",
    )
    p.add_argument("paths", nargs="*", metavar="PATH", help="limit the scan to these paths")
    p.add_argument(
        "-t", "--tag", action="append", metavar="TAG", help="tag to look for (repeatable)"
    )
    p.add_argument(
        "-f", "--format", choices=["text", "json", "markdown"], default="text", help="output format"
    )
    p.add_argument(
        "--fail-on", metavar="TAGS", help="exit 1 if any of these comma-separated tags are found"
    )
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    console, config = ctx.console, ctx.config
    tags = tuple(args.tag) if args.tag else config.todo_tags
    fail_on = {t.strip() for t in (args.fail_on or "").split(",") if t.strip()}
    unknown = fail_on - set(tags)
    if unknown:
        raise DevFlowError(f"--fail-on tags not being scanned for: {', '.join(sorted(unknown))}")

    findings = scanner.scan(
        config.root,
        tags,
        paths=[ctx.path(p) for p in args.paths],
        exclude=config.todo_exclude,
    )

    if args.format == "json":
        console.print(json.dumps([f.to_dict() for f in findings], indent=2))
    elif args.format == "markdown":
        console.print("| File | Line | Tag | Note |")
        console.print("| --- | ---: | --- | --- |")
        for f in findings:
            note = f.text.replace("|", "\\|") + (f" ({f.author})" if f.author else "")
            console.print(f"| `{f.path}` | {f.line} | {f.tag} | {note} |")
    else:
        _print_text(ctx, findings, tags)

    blocking = [f for f in findings if f.tag in fail_on]
    if blocking:
        console.error(f"found {len(blocking)} blocking annotation(s): {', '.join(sorted(fail_on))}")
        return 1
    return 0


def _print_text(ctx: Context, findings: list[scanner.Finding], tags: tuple[str, ...]) -> None:
    console = ctx.console
    if not findings:
        console.success(f"no {'/'.join(tags)} annotations found")
        return
    colors = {"FIXME": "red", "HACK": "magenta", "XXX": "red"}
    width = max(len(t) for t in tags)
    current = None
    for f in findings:
        if f.path != current:
            if current is not None:
                console.print()
            console.print(console.style(f.path, "bold"))
            current = f.path
        tag = console.style(f.tag.ljust(width), colors.get(f.tag, "yellow"))
        author = console.style(f" ({f.author})", "dim") if f.author else ""
        console.print(f"  {str(f.line).rjust(5)}  {tag}  {f.text}{author}")
    counts = Counter(f.tag for f in findings)
    summary = ", ".join(f"{counts[t]} {t}" for t in tags if counts[t])
    console.print()
    console.print(f"{len(findings)} annotation(s): {summary}")

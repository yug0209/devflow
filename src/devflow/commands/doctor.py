"""``devflow doctor`` — verify the local development environment."""

from __future__ import annotations

import argparse
import json
import platform
import sys

from devflow import __version__, git
from devflow import doctor as checks
from devflow.context import Context


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "doctor",
        help="check required tools, versions, and environment variables",
        description="Verify the tools and environment variables listed under [doctor] in "
        "devflow.toml. Exits 1 if anything is missing — handy in onboarding docs and CI.",
    )
    p.add_argument("--json", action="store_true", help="output JSON")
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    console, config = ctx.console, ctx.config
    results = checks.run_checks(config.doctor_tools, config.doctor_env)
    failed = [r for r in results if not r.ok]

    if args.json:
        console.print(
            json.dumps(
                {
                    "ok": not failed,
                    "config": str(config.path) if config.path else None,
                    "checks": [{"name": r.label, "ok": r.ok, "detail": r.detail} for r in results],
                },
                indent=2,
            )
        )
        return 1 if failed else 0

    console.heading("DevFlow doctor")
    console.print(
        console.style(
            f"  devflow {__version__} · Python {platform.python_version()} · {sys.platform}", "dim"
        )
    )
    where = str(config.path) if config.path else "none (using defaults — run `devflow init`)"
    console.print(console.style(f"  config: {where}", "dim"))
    if not git.is_repo(config.root):
        console.print(console.style("  note: not inside a git repository", "dim"))
    console.print()
    width = max((len(r.label) for r in results), default=0)
    for r in results:
        mark = (
            console.style(console.ok_mark, "green")
            if r.ok
            else console.style(console.fail_mark, "red")
        )
        console.print(f"  {mark} {r.label.ljust(width)}  {r.detail}")
    console.print()
    if failed:
        console.print(console.style(f"{len(failed)} problem(s) found.", "red", "bold"))
        return 1
    console.print(console.style("Everything looks good!", "green", "bold"))
    return 0

"""``devflow branches`` — find and clean up stale local branches."""

from __future__ import annotations

import argparse

from devflow import branches as stale
from devflow import git
from devflow.context import Context
from devflow.errors import DevFlowError


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "branches",
        help="list (and optionally delete) merged or abandoned branches",
        description="List local branches already merged into the base branch. With --gone, "
        "also list branches whose remote branch was deleted (typical after a squash-merged "
        "pull request). Nothing is deleted unless --delete is given.",
    )
    p.add_argument(
        "--base", metavar="BRANCH", help="base branch (default: auto-detect main/master)"
    )
    p.add_argument("--gone", action="store_true", help="include branches whose upstream is gone")
    p.add_argument("--delete", action="store_true", help="delete the listed branches")
    p.add_argument(
        "--force",
        action="store_true",
        help="with --delete, also delete unmerged 'gone' branches (git branch -D)",
    )
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    console = ctx.console
    repo = ctx.cwd
    git.require_repo(repo)
    if args.force and not args.delete:
        raise DevFlowError("--force only makes sense together with --delete")
    base = args.base or git.default_branch(repo)
    found = stale.stale_branches(repo, base, include_gone=args.gone)
    if not found:
        console.success(f"no stale branches (base: {base})")
        return 0

    if not args.delete:
        console.heading(f"Stale branches (base: {base}):")
        for b in found:
            console.print(f"  {b.name}  {console.style(f'({b.reason})', 'dim')}")
        console.print()
        console.print("Run again with --delete to remove them.")
        return 0

    failures = 0
    for b in found:
        if b.reason == "gone" and not args.force:
            console.warn(f"skipping {b.name}: upstream is gone but it isn't merged (use --force)")
            continue
        try:
            stale.delete(repo, b, force=b.reason == "gone")
        except DevFlowError as exc:
            failures += 1
            console.error(str(exc))
        else:
            console.success(f"deleted {b.name} ({b.reason})")
    return 1 if failures else 0

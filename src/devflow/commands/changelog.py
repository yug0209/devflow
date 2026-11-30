"""``devflow changelog`` — generate release notes from Conventional Commits."""

from __future__ import annotations

import argparse
import datetime as dt

from devflow import conventional, git
from devflow.context import Context


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "changelog",
        help="generate a changelog from Conventional Commits",
        description="Group commits since the last release tag into a Markdown changelog "
        "section. Prints to stdout unless --write is given.",
    )
    p.add_argument("--from", dest="since", metavar="REF", help="start ref (default: latest tag)")
    p.add_argument(
        "--to", dest="until", metavar="REF", default="HEAD", help="end ref (default: HEAD)"
    )
    p.add_argument(
        "--version", dest="release", metavar="VERSION", help="release name for the heading"
    )
    p.add_argument(
        "--all", action="store_true", help="include maintenance and non-conventional commits"
    )
    p.add_argument(
        "--write", action="store_true", help="prepend to the changelog file instead of printing"
    )
    p.add_argument("--no-links", action="store_true", help="don't link commits/issues to GitHub")
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    config = ctx.config
    root = config.root
    git.require_repo(root)
    since = args.since or git.latest_tag(root, config.tag_prefix)
    rev_range = f"{since}..{args.until}" if since else args.until
    commits = git.commits(root, rev_range)
    slug = None if args.no_links else git.github_slug(git.remote_url(root))
    version = args.release or "Unreleased"
    if args.release and config.tag_prefix and version.startswith(config.tag_prefix):
        version = version[len(config.tag_prefix) :]
    section = conventional.render_changelog(
        commits,
        version=version,
        date=dt.date.today().isoformat() if args.release else None,
        github_slug=slug,
        include_all=args.all,
    )
    if not args.write:
        ctx.console.out.write(section.rstrip() + "\n")
        return 0
    path = root / config.changelog_file
    existing = path.read_text(encoding="utf-8") if path.exists() else None
    path.write_text(conventional.prepend_to_changelog(existing, section), encoding="utf-8")
    ctx.console.success(f"updated {config.changelog_file} ({len(commits)} commits scanned)")
    return 0

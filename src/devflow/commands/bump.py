"""``devflow bump`` — bump the semantic version, optionally changelog/commit/tag."""

from __future__ import annotations

import argparse
import datetime as dt

from devflow import conventional, git, versionfiles
from devflow.context import Context
from devflow.errors import DevFlowError
from devflow.semver import Version


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    p = sub.add_parser(
        "bump",
        help="bump the project version (semver)",
        description="Bump the version in every configured file. `auto` picks the level "
        "from Conventional Commits since the last tag: breaking change -> major, "
        "feat -> minor, anything else -> patch.",
        epilog="examples:\n"
        "  devflow bump patch\n"
        "  devflow bump minor --pre rc\n"
        "  devflow bump auto --changelog --tag",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("part", choices=["major", "minor", "patch", "prerelease", "auto"])
    p.add_argument("--pre", metavar="LABEL", help="make it a pre-release, e.g. alpha, beta, rc")
    p.add_argument("-n", "--dry-run", action="store_true", help="show the new version only")
    p.add_argument("--changelog", action="store_true", help="also prepend release notes")
    p.add_argument("--commit", action="store_true", help="commit the changed files")
    p.add_argument("--tag", action="store_true", help="create an annotated tag (implies --commit)")
    p.set_defaults(handler=handle)


def handle(args: argparse.Namespace, ctx: Context) -> int:
    console, config = ctx.console, ctx.config
    root = config.root
    files = list(config.version_files) or versionfiles.detect(root)
    current_text, located = versionfiles.current_version(root, files)
    current = Version.parse(current_text)

    in_repo = git.is_repo(root)
    commit = args.commit or args.tag
    if (commit or args.changelog or args.part == "auto") and not in_repo:
        raise DevFlowError("--commit/--tag/--changelog and `auto` need a git repository")

    last_tag = git.latest_tag(root, config.tag_prefix) if in_repo else None
    since = git.commits(root, f"{last_tag}..HEAD" if last_tag else None) if in_repo else []

    part = args.part
    if part == "auto":
        recommended = conventional.recommend_bump(since)
        if recommended is None:
            raise DevFlowError(
                f"no commits since {last_tag or 'the beginning'}; nothing to release"
            )
        part = recommended
        console.print(
            f"Conventional Commits since {last_tag or 'the first commit'} suggest: {part}"
        )

    new = current.bump(part, pre=args.pre)
    tag = f"{config.tag_prefix}{new}"
    console.print(
        f"{current} {console.style('→' if console.unicode else '->', 'dim')} "
        f"{console.style(str(new), 'green', 'bold')}"
    )
    if args.dry_run:
        for loc in located:
            console.print(f"  would update {loc.file.path}")
        return 0

    if args.tag and git.git("tag", "--list", tag, cwd=root):
        raise DevFlowError(f"tag {tag} already exists")

    changed = versionfiles.write_version(located, str(new))
    for path in changed:
        console.success(f"updated {path.relative_to(root).as_posix()}")

    if args.changelog:
        path = root / config.changelog_file
        section = conventional.render_changelog(
            since,
            version=str(new),
            date=dt.date.today().isoformat(),
            github_slug=git.github_slug(git.remote_url(root)),
        )
        existing = path.read_text(encoding="utf-8") if path.exists() else None
        path.write_text(conventional.prepend_to_changelog(existing, section), encoding="utf-8")
        changed.append(path)
        console.success(f"updated {config.changelog_file}")

    if commit:
        rel = [p.relative_to(root).as_posix() for p in changed]
        message = config.release_message.format(tag=tag, version=new, previous=current)
        git.git("add", "--", *rel, cwd=root)
        git.git("commit", "-m", message, "--", *rel, cwd=root)
        console.success(f"committed: {message}")
    if args.tag:
        git.git("tag", "-a", tag, "-m", tag, cwd=root)
        console.success(f"tagged {tag}")
        console.print("Push with: git push --follow-tags")
    return 0

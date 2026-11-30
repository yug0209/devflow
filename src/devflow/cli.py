"""DevFlow command-line entry point."""

from __future__ import annotations

import argparse
import contextlib
import sys
from collections.abc import Sequence
from pathlib import Path

from devflow import __version__
from devflow.commands import COMMANDS
from devflow.console import Console
from devflow.context import Context
from devflow.errors import DevFlowError

EPILOG = """\
common workflows:
  devflow init                          create devflow.toml for this project
  devflow run check                     run a task and its dependencies
  devflow hooks install                 run tasks automatically on commit/push
  devflow bump auto --changelog --tag   cut a release from Conventional Commits
  devflow todo --fail-on FIXME          fail CI if FIXMEs are present

docs: https://github.com/yug0209/devflow#readme
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devflow",
        description="DevFlow — automate the repetitive parts of your development workflow.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-V", "--version", action="version", version=f"devflow {__version__}")
    parser.add_argument(
        "-C",
        dest="directory",
        metavar="DIR",
        type=Path,
        help="run as if devflow was started in DIR",
    )
    parser.add_argument("-c", "--config", type=Path, metavar="FILE", help="use this config file")
    parser.add_argument("--no-color", action="store_true", help="disable coloured output")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for module in COMMANDS:
        module.register(sub)
    return parser


def _safe_streams() -> None:
    """Never crash on characters the console's code page can't encode (e.g. Windows cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        reconfigure = getattr(stream, "reconfigure", None)
        if encoding != "utf8" and reconfigure is not None:
            with contextlib.suppress(ValueError, OSError):  # detached/closed streams
                reconfigure(errors="replace")


def main(argv: Sequence[str] | None = None) -> int:
    _safe_streams()
    args_list = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in args_list:
        split = args_list.index("--")
        args_list, extra = args_list[:split], args_list[split + 1 :]

    parser = build_parser()
    args = parser.parse_args(args_list)
    console = Console(color=False if args.no_color else None)

    if args.command is None:
        parser.print_help()
        return 0
    if extra and not getattr(args, "accepts_extra", False):
        parser.error(f"`devflow {args.command}` does not accept arguments after `--`")

    cwd = (args.directory if args.directory else Path.cwd()).resolve()
    if not cwd.is_dir():
        console.error(f"not a directory: {cwd}")
        return 2
    ctx = Context(cwd=cwd, console=console, config_path=args.config, extra_args=extra)

    try:
        result: int = args.handler(args, ctx)
        return result
    except DevFlowError as exc:
        console.error(str(exc))
        return exc.exit_code
    except KeyboardInterrupt:
        console.error("interrupted")
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

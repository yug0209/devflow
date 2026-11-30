"""Environment checks: required tools, versions, and environment variables."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass

from devflow.config import ToolCheck

# Tools that don't support ``--version``.
VERSION_COMMANDS: dict[str, list[str]] = {
    "go": ["go", "version"],
    "java": ["java", "-version"],
    "javac": ["javac", "-version"],
    "ssh": ["ssh", "-V"],
    "terraform": ["terraform", "version"],
    "kubectl": ["kubectl", "version", "--client"],
    "helm": ["helm", "version", "--short"],
}

_VERSION = re.compile(r"(\d+(?:\.\d+)+)")


@dataclass(frozen=True)
class CheckResult:
    label: str
    ok: bool
    detail: str = ""


def parse_version(text: str) -> str | None:
    match = _VERSION.search(text)
    return match.group(1) if match else None


def compare(found: str, operator: str, wanted: str) -> bool:
    a = [int(x) for x in found.split(".")]
    b = [int(x) for x in wanted.split(".")]
    width = max(len(a), len(b))
    left = tuple(a + [0] * (width - len(a)))
    right = tuple(b + [0] * (width - len(b)))
    return {
        ">=": left >= right,
        "<=": left <= right,
        ">": left > right,
        "<": left < right,
        "==": left == right,
        "!=": left != right,
    }[operator]


def version_argv(tool: ToolCheck) -> list[str]:
    """The command used to print ``tool``'s version."""
    if tool.command:
        if os.name != "nt":
            return shlex.split(tool.command)
        # Windows: split without POSIX escapes (keeps backslashes), then drop quotes.
        return [_unquote(part) for part in shlex.split(tool.command, posix=False)]
    return VERSION_COMMANDS.get(tool.name, [tool.name, "--version"])


def _unquote(part: str) -> str:
    if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'":
        return part[1:-1]
    return part


def detect_version(tool: ToolCheck, timeout: float = 15.0) -> str | None:
    argv = version_argv(tool)
    executable = shutil.which(argv[0]) if argv else None
    if executable is None:
        return None
    try:
        proc = subprocess.run(
            [executable, *argv[1:]],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_version(f"{proc.stdout}\n{proc.stderr}")


def check_tool(tool: ToolCheck) -> CheckResult:
    constraint = tool.constraint
    suffix = f" ({constraint})" if constraint else ""
    argv = version_argv(tool)
    if not argv or shutil.which(argv[0]) is None:
        missing = argv[0] if argv else tool.name
        return CheckResult(tool.name, False, f"{missing} not found on PATH{suffix}")
    version = detect_version(tool)
    if tool.operator and tool.version:
        if version is None:
            return CheckResult(tool.name, False, f"could not determine version{suffix}")
        if not compare(version, tool.operator, tool.version):
            return CheckResult(tool.name, False, f"{version} does not satisfy {constraint}")
    return CheckResult(tool.name, True, (version or "installed") + suffix)


def check_env(name: str) -> CheckResult:
    if os.environ.get(name):
        return CheckResult(f"${name}", True, "is set")
    return CheckResult(f"${name}", False, "is not set")


def run_checks(tools: Sequence[ToolCheck], env: Sequence[str]) -> list[CheckResult]:
    return [*(check_tool(t) for t in tools), *(check_env(e) for e in env)]

"""Detect project types and generate a starter ``devflow.toml``."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from devflow import versionfiles
from devflow.config import TASK_NAME_RE

_NPM_LIFECYCLE = frozenset(
    {"preinstall", "install", "postinstall", "prepare", "prepublishOnly", "prepack", "postpack"}
)


@dataclass
class Starter:
    kind: str
    tasks: dict[str, dict[str, object]] = field(default_factory=dict)
    tools: list[str] = field(default_factory=lambda: ["git"])


def detect(root: Path) -> Starter:
    """Inspect ``root`` and propose tasks for the detected ecosystem."""
    if (root / "package.json").is_file():
        return _node(root)
    if (root / "pyproject.toml").is_file() or (root / "setup.py").is_file():
        return _python(root)
    if (root / "go.mod").is_file():
        return Starter(
            "go",
            {
                "fmt": {"cmd": "gofmt -l -w .", "description": "Format Go sources"},
                "lint": {"cmd": "go vet ./...", "description": "Run go vet"},
                "test": {"cmd": "go test ./...", "description": "Run the test suite"},
                "build": {"cmd": "go build ./...", "description": "Compile all packages"},
                "check": {"depends": ["lint", "test"], "description": "Everything CI runs"},
            },
            ["git", "go"],
        )
    if (root / "Cargo.toml").is_file():
        return Starter(
            "rust",
            {
                "fmt": {"cmd": "cargo fmt", "description": "Format Rust sources"},
                "lint": {"cmd": "cargo clippy -- -D warnings", "description": "Run clippy"},
                "test": {"cmd": "cargo test", "description": "Run the test suite"},
                "build": {"cmd": "cargo build --release", "description": "Release build"},
                "check": {"depends": ["lint", "test"], "description": "Everything CI runs"},
            },
            ["git", "cargo"],
        )
    return Starter(
        "generic",
        {
            "hello": {"cmd": "echo Hello from DevFlow!", "description": "An example task"},
            "check": {"depends": ["hello"], "description": "Everything CI runs"},
        },
    )


def _python(root: Path) -> Starter:
    return Starter(
        "python",
        {
            "fmt": {"cmd": "ruff format .", "description": "Format code with ruff"},
            "lint": {"cmd": "ruff check .", "description": "Lint with ruff"},
            "test": {"cmd": "pytest", "description": "Run the test suite"},
            "check": {"depends": ["lint", "test"], "description": "Everything CI runs"},
        },
        ["git", "python3>=3.11"] if (root / "pyproject.toml").is_file() else ["git", "python3"],
    )


def _node(root: Path) -> Starter:
    runner = "npm"
    if (root / "pnpm-lock.yaml").is_file():
        runner = "pnpm"
    elif (root / "yarn.lock").is_file():
        runner = "yarn"
    elif (root / "bun.lockb").is_file() or (root / "bun.lock").is_file():
        runner = "bun"
    try:
        scripts = json.loads((root / "package.json").read_text(encoding="utf-8")).get("scripts", {})
    except (OSError, ValueError, AttributeError):
        scripts = {}
    tasks: dict[str, dict[str, object]] = {
        "install": {"cmd": f"{runner} install", "description": "Install dependencies"}
    }
    for name in scripts if isinstance(scripts, dict) else {}:
        if name in tasks or name in _NPM_LIFECYCLE or not TASK_NAME_RE.match(name):
            continue
        tasks[name] = {
            "cmd": f"{runner} run {name}",
            "description": f"package.json script '{name}'",
        }
    checks = [t for t in ("lint", "typecheck", "test") if t in tasks]
    if checks:
        tasks["check"] = {"depends": checks, "description": "Everything CI runs"}
    return Starter("node", tasks, ["git", "node>=20", runner])


def project_name(root: Path) -> str:
    """The project's own name from its manifest, falling back to the directory name."""
    try:
        if (root / "package.json").is_file():
            name = json.loads((root / "package.json").read_text(encoding="utf-8")).get("name")
            if isinstance(name, str) and name:
                return name
        for manifest, table in (("pyproject.toml", "project"), ("Cargo.toml", "package")):
            if (root / manifest).is_file():
                data = tomllib.loads((root / manifest).read_text(encoding="utf-8"))
                name = data.get(table, {}).get("name")
                if isinstance(name, str) and name:
                    return name
        if (root / "go.mod").is_file():
            for line in (root / "go.mod").read_text(encoding="utf-8").splitlines():
                if line.startswith("module "):
                    return line.split()[1].rstrip("/").rsplit("/", 1)[-1]
    except (OSError, ValueError, AttributeError, IndexError):
        pass
    return root.resolve().name


def render_config(root: Path, starter: Starter) -> str:
    lines = [
        "# DevFlow configuration — https://github.com/yug0209/devflow/blob/main/docs/configuration.md",
        "",
        "[project]",
        f"name = {_toml_str(project_name(root))}",
        "",
        f"# Tasks detected for a {starter.kind} project. Run them with `devflow run <task>`.",
    ]
    for name, spec in starter.tasks.items():
        lines.append("")
        lines.append(f"[tasks.{_toml_key(name)}]")
        for key in ("cmd", "description", "depends"):
            if key in spec:
                lines.append(f"{key} = {_toml_value(spec[key])}")

    hooks_tasks = [t for t in ("lint", "test") if t in starter.tasks]
    lines += ["", "# Git hooks. Install with `devflow hooks install`.", "[hooks]"]
    if "lint" in starter.tasks:
        lines.append('pre-commit = ["lint"]')
    if "test" in starter.tasks:
        lines.append('pre-push = ["test"]')
    if not hooks_tasks:
        lines.append(f"# pre-commit = [{_toml_str(next(iter(starter.tasks)))}]")

    files = [f.path for f in versionfiles.detect(root)]
    lines += ["", "# `devflow bump` updates the version in these files.", "[bump]"]
    lines.append(f"files = {_toml_value(files)}" if files else '# files = ["VERSION"]')
    lines.append('tag_prefix = "v"')

    lines += [
        "",
        "# `devflow doctor` verifies these tools and environment variables.",
        "[doctor]",
        f"tools = {_toml_value(starter.tools)}",
        "env = []",
        "",
        "# `devflow todo` settings.",
        "[todo]",
        'tags = ["TODO", "FIXME", "HACK", "XXX"]',
        "exclude = []",
        "",
    ]
    return "\n".join(lines)


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _toml_key(value: str) -> str:
    if value and all(c.isalnum() or c in "-_" for c in value):
        return value
    return _toml_str(value)


def _toml_value(value: object) -> str:
    if isinstance(value, str):
        return _toml_str(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    raise TypeError(f"unsupported TOML value: {value!r}")

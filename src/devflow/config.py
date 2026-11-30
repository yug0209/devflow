"""Loading and validating DevFlow configuration.

DevFlow looks for configuration in the current directory and its parents:

1. ``devflow.toml``
2. ``pyproject.toml`` containing a ``[tool.devflow]`` table

The directory containing the configuration file is the *project root*. All
relative paths in the configuration are resolved against it.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from devflow.errors import ConfigError

CONFIG_FILENAME = "devflow.toml"

GIT_HOOKS = frozenset(
    {
        "applypatch-msg",
        "commit-msg",
        "post-checkout",
        "post-commit",
        "post-merge",
        "post-rewrite",
        "pre-applypatch",
        "pre-commit",
        "pre-merge-commit",
        "pre-push",
        "pre-rebase",
        "prepare-commit-msg",
    }
)

DEFAULT_TODO_TAGS = ("TODO", "FIXME", "HACK", "XXX")
DEFAULT_DOCTOR_TOOLS = ("git",)

_TOOL_SPEC = re.compile(
    r"^(?P<name>[A-Za-z0-9_.+-]+?)\s*(?:(?P<op>>=|<=|==|!=|>|<)\s*(?P<version>\d+(?:\.\d+)*))?$"
)
TASK_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")


@dataclass(frozen=True)
class Task:
    """A named unit of work made of one or more shell commands."""

    name: str
    commands: tuple[str, ...] = ()
    description: str = ""
    depends: tuple[str, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)
    cwd: str | None = None


@dataclass(frozen=True)
class VersionFile:
    """A file that contains the project version. ``pattern`` must contain ``{version}``."""

    path: str
    pattern: str | None = None


@dataclass(frozen=True)
class ToolCheck:
    """A command-line tool that ``devflow doctor`` should verify."""

    name: str
    operator: str | None = None
    version: str | None = None
    command: str | None = None

    @property
    def constraint(self) -> str | None:
        if self.operator and self.version:
            return f"{self.operator}{self.version}"
        return None


@dataclass
class Config:
    root: Path
    path: Path | None = None
    project_name: str = ""
    tasks: dict[str, Task] = field(default_factory=dict)
    hooks: dict[str, tuple[str, ...]] = field(default_factory=dict)
    version_files: tuple[VersionFile, ...] = ()
    tag_prefix: str = "v"
    release_message: str = "chore(release): {tag}"
    changelog_file: str = "CHANGELOG.md"
    doctor_tools: tuple[ToolCheck, ...] = tuple(ToolCheck(t) for t in DEFAULT_DOCTOR_TOOLS)
    doctor_env: tuple[str, ...] = ()
    todo_tags: tuple[str, ...] = DEFAULT_TODO_TAGS
    todo_exclude: tuple[str, ...] = ()

    @property
    def found(self) -> bool:
        return self.path is not None

    def require_file(self) -> Path:
        if self.path is None:
            raise ConfigError(
                f"no {CONFIG_FILENAME} found in {self.root} or its parents. "
                "Run `devflow init` to create one."
            )
        return self.path


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


def find_config(start: Path) -> Path | None:
    """Return the nearest config file at or above ``start``, or ``None``."""
    start = start.resolve()
    for directory in (start, *start.parents):
        candidate = directory / CONFIG_FILENAME
        if candidate.is_file():
            return candidate
        pyproject = directory / "pyproject.toml"
        if pyproject.is_file() and _has_tool_devflow(pyproject):
            return pyproject
    return None


def _has_tool_devflow(pyproject: Path) -> bool:
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    tool = data.get("tool")
    return isinstance(tool, dict) and "devflow" in tool


def load_config(start: Path, explicit: Path | None = None) -> Config:
    """Load configuration for the project containing ``start``.

    When no configuration file exists, a default :class:`Config` rooted at
    ``start`` is returned (``config.found`` is ``False``).
    """
    path = explicit.resolve() if explicit else find_config(start)
    if path is None:
        return Config(root=start.resolve(), project_name=start.resolve().name)
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: invalid TOML: {exc}") from exc
    if path.name == "pyproject.toml":
        data = raw.get("tool", {}).get("devflow", {})
        if not isinstance(data, dict):
            raise ConfigError(f"{path}: [tool.devflow] must be a table")
    else:
        data = raw
    return parse_config(data, root=path.parent, path=path)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

_TOP_LEVEL_KEYS = {"project", "tasks", "hooks", "bump", "changelog", "doctor", "todo"}


def parse_config(data: Mapping[str, Any], root: Path, path: Path | None = None) -> Config:
    """Validate a decoded TOML mapping and build a :class:`Config`."""
    where = str(path) if path else "config"
    _check_keys(data, _TOP_LEVEL_KEYS, where)

    project = _table(data, "project", where)
    _check_keys(project, {"name"}, f"{where} [project]")
    name = _str(project.get("name", root.name), f"{where} [project].name")

    tasks = _parse_tasks(_table(data, "tasks", where), where)
    hooks = _parse_hooks(_table(data, "hooks", where), tasks, where)

    bump = _table(data, "bump", where)
    _check_keys(bump, {"files", "tag_prefix", "message"}, f"{where} [bump]")
    version_files = _parse_version_files(bump.get("files", []), where)
    tag_prefix = _str(bump.get("tag_prefix", "v"), f"{where} [bump].tag_prefix")
    message = _str(bump.get("message", "chore(release): {tag}"), f"{where} [bump].message")

    changelog = _table(data, "changelog", where)
    _check_keys(changelog, {"file"}, f"{where} [changelog]")
    changelog_file = _str(changelog.get("file", "CHANGELOG.md"), f"{where} [changelog].file")

    doctor = _table(data, "doctor", where)
    _check_keys(doctor, {"tools", "env"}, f"{where} [doctor]")
    tools = tuple(
        parse_tool_check(item, f"{where} [doctor].tools")
        for item in _list(
            doctor.get("tools", list(DEFAULT_DOCTOR_TOOLS)), f"{where} [doctor].tools"
        )
    )
    env = tuple(_str_list(doctor.get("env", []), f"{where} [doctor].env"))

    todo = _table(data, "todo", where)
    _check_keys(todo, {"tags", "exclude"}, f"{where} [todo]")
    tags = tuple(_str_list(todo.get("tags", list(DEFAULT_TODO_TAGS)), f"{where} [todo].tags"))
    if not tags:
        raise ConfigError(f"{where} [todo].tags must not be empty")
    exclude = tuple(_str_list(todo.get("exclude", []), f"{where} [todo].exclude"))

    return Config(
        root=root.resolve(),
        path=path,
        project_name=name,
        tasks=tasks,
        hooks=hooks,
        version_files=version_files,
        tag_prefix=tag_prefix,
        release_message=message,
        changelog_file=changelog_file,
        doctor_tools=tools,
        doctor_env=env,
        todo_tags=tags,
        todo_exclude=exclude,
    )


def _parse_tasks(raw: Mapping[str, Any], where: str) -> dict[str, Task]:
    tasks: dict[str, Task] = {}
    for name, value in raw.items():
        ctx = f"{where} [tasks.{name}]"
        if not TASK_NAME_RE.match(name):
            raise ConfigError(f"{ctx}: invalid task name (use letters, digits, '-', '_', '.', ':')")
        if isinstance(value, str):
            tasks[name] = Task(name=name, commands=(value,))
            continue
        if isinstance(value, list):
            tasks[name] = Task(name=name, commands=tuple(_str_list(value, ctx)))
            continue
        if not isinstance(value, dict):
            raise ConfigError(f"{ctx}: expected a string, list of strings, or table")
        _check_keys(value, {"cmd", "description", "depends", "env", "cwd"}, ctx)
        cmd = value.get("cmd", [])
        commands = (
            (_str(cmd, f"{ctx}.cmd"),)
            if isinstance(cmd, str)
            else tuple(_str_list(cmd, f"{ctx}.cmd"))
        )
        depends = tuple(_str_list(value.get("depends", []), f"{ctx}.depends"))
        if not commands and not depends:
            raise ConfigError(f"{ctx}: a task needs a `cmd`, `depends`, or both")
        env_raw = value.get("env", {})
        if not isinstance(env_raw, dict):
            raise ConfigError(f"{ctx}.env must be a table of strings")
        env = {str(k): _str(v, f"{ctx}.env.{k}") for k, v in env_raw.items()}
        cwd = value.get("cwd")
        tasks[name] = Task(
            name=name,
            commands=commands,
            description=_str(value.get("description", ""), f"{ctx}.description"),
            depends=depends,
            env=env,
            cwd=_str(cwd, f"{ctx}.cwd") if cwd is not None else None,
        )
    for task in tasks.values():
        for dep in task.depends:
            if dep not in tasks:
                raise ConfigError(
                    f"{where} [tasks.{task.name}]: depends on unknown task '{dep}'"
                    + _suggest(dep, tasks)
                )
    return tasks


def _parse_hooks(
    raw: Mapping[str, Any], tasks: Mapping[str, Task], where: str
) -> dict[str, tuple[str, ...]]:
    hooks: dict[str, tuple[str, ...]] = {}
    for hook, value in raw.items():
        ctx = f"{where} [hooks].{hook}"
        if hook not in GIT_HOOKS:
            raise ConfigError(f"{ctx}: unknown git hook" + _suggest(hook, GIT_HOOKS))
        names = [value] if isinstance(value, str) else _str_list(value, ctx)
        for task in names:
            if task not in tasks:
                raise ConfigError(f"{ctx}: unknown task '{task}'" + _suggest(task, tasks))
        hooks[hook] = tuple(names)
    return hooks


def _parse_version_files(raw: Any, where: str) -> tuple[VersionFile, ...]:
    ctx = f"{where} [bump].files"
    files: list[VersionFile] = []
    for item in _list(raw, ctx):
        if isinstance(item, str):
            files.append(VersionFile(path=item))
        elif isinstance(item, dict):
            _check_keys(item, {"path", "pattern"}, ctx)
            path = _str(item.get("path"), f"{ctx}.path")
            pattern = item.get("pattern")
            if pattern is not None:
                pattern = _str(pattern, f"{ctx}.pattern")
                if "{version}" not in pattern:
                    raise ConfigError(f"{ctx}: pattern for {path} must contain '{{version}}'")
            files.append(VersionFile(path=path, pattern=pattern))
        else:
            raise ConfigError(f"{ctx}: entries must be strings or {{ path, pattern }} tables")
    return tuple(files)


def parse_tool_check(item: Any, ctx: str = "tool") -> ToolCheck:
    """Parse ``"node>=18"`` or ``{ name = "node", version = ">=18", command = "..." }``."""
    if isinstance(item, str):
        match = _TOOL_SPEC.match(item.strip())
        if not match:
            raise ConfigError(f"{ctx}: invalid tool spec {item!r} (expected e.g. 'node>=18')")
        return ToolCheck(match["name"], match["op"], match["version"])
    if isinstance(item, dict):
        _check_keys(item, {"name", "version", "command"}, ctx)
        name = _str(item.get("name"), f"{ctx}.name")
        spec = name + _str(item.get("version", ""), f"{ctx}.version").replace(" ", "")
        parsed = parse_tool_check(spec, ctx)
        command = item.get("command")
        return ToolCheck(
            parsed.name,
            parsed.operator,
            parsed.version,
            _str(command, f"{ctx}.command") if command is not None else None,
        )
    raise ConfigError(f"{ctx}: entries must be strings or tables")


# ---------------------------------------------------------------------------
# Small validation helpers
# ---------------------------------------------------------------------------


def _check_keys(table: Mapping[str, Any], allowed: set[str], ctx: str) -> None:
    for key in table:
        if key not in allowed:
            raise ConfigError(
                f"{ctx}: unknown key '{key}' (expected one of: {', '.join(sorted(allowed))})"
            )


def _table(data: Mapping[str, Any], key: str, where: str) -> Mapping[str, Any]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ConfigError(f"{where}: [{key}] must be a table")
    return value


def _str(value: Any, ctx: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{ctx} must be a string")
    return value


def _list(value: Any, ctx: str) -> list[Any]:
    if not isinstance(value, list):
        raise ConfigError(f"{ctx} must be a list")
    return value


def _str_list(value: Any, ctx: str) -> list[str]:
    items = _list(value, ctx)
    for item in items:
        if not isinstance(item, str):
            raise ConfigError(f"{ctx} must be a list of strings")
    return items


def _suggest(word: str, choices: Any) -> str:
    import difflib

    matches = difflib.get_close_matches(word, list(choices), n=1)
    return f" (did you mean '{matches[0]}'?)" if matches else ""

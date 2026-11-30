"""Dependency-aware task runner."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from devflow.config import Config, Task
from devflow.console import Console
from devflow.errors import DevFlowError


@dataclass(frozen=True)
class TaskResult:
    name: str
    exit_code: int
    seconds: float


def resolve_order(
    tasks: Mapping[str, Task], targets: Sequence[str], with_deps: bool = True
) -> list[Task]:
    """Return tasks to run in dependency order; each task appears once.

    Raises :class:`DevFlowError` for unknown tasks or dependency cycles.
    """
    for name in targets:
        if name not in tasks:
            import difflib

            close = difflib.get_close_matches(name, list(tasks), n=1)
            hint = f" (did you mean '{close[0]}'?)" if close else ""
            raise DevFlowError(f"unknown task '{name}'{hint}. Run `devflow tasks` to list tasks.")

    if not with_deps:
        seen: dict[str, None] = dict.fromkeys(targets)
        return [tasks[name] for name in seen]

    order: list[Task] = []
    done: set[str] = set()
    visiting: list[str] = []

    def visit(name: str) -> None:
        if name in done:
            return
        if name in visiting:
            cycle = [*visiting[visiting.index(name) :], name]
            raise DevFlowError(f"dependency cycle detected: {' -> '.join(cycle)}")
        visiting.append(name)
        for dep in tasks[name].depends:
            visit(dep)
        visiting.pop()
        done.add(name)
        order.append(tasks[name])

    for name in targets:
        visit(name)
    return order


def join_args(args: Sequence[str]) -> str:
    """Quote extra CLI arguments for the platform shell."""
    if os.name == "nt":
        return subprocess.list2cmdline(list(args))
    return shlex.join(args)


def run_tasks(
    config: Config,
    targets: Sequence[str],
    console: Console,
    extra_args: Sequence[str] = (),
    with_deps: bool = True,
    dry_run: bool = False,
) -> int:
    """Run ``targets`` (and their dependencies). Returns the first non-zero exit code, or 0."""
    if not targets:
        raise DevFlowError("no task given. Run `devflow tasks` to list tasks.")
    if extra_args and len(targets) != 1:
        raise DevFlowError("extra arguments after `--` can only be used with a single task")

    plan = resolve_order(config.tasks, targets, with_deps=with_deps)
    target = targets[-1]
    results: list[TaskResult] = []

    for task in plan:
        commands = list(task.commands)
        if extra_args and task.name == target and commands:
            commands[-1] = f"{commands[-1]} {join_args(extra_args)}"
        cwd = (config.root / task.cwd).resolve() if task.cwd else config.root

        if not commands:  # aggregate task that only has dependencies
            if dry_run:
                console.print(
                    f"{console.style(task.name, 'bold')}: (depends on {', '.join(task.depends)})"
                )
            continue

        started = time.perf_counter()
        exit_code = 0
        for command in commands:
            prefix = console.style(f"{console.arrow} {task.name}", "cyan", "bold")
            console.print(f"{prefix} {console.style(command, 'dim')}")
            if dry_run:
                continue
            exit_code = _run_shell(command, cwd, task, config)
            if exit_code != 0:
                break
        elapsed = time.perf_counter() - started
        results.append(TaskResult(task.name, exit_code, elapsed))

        if dry_run:
            continue
        if exit_code != 0:
            console.print(
                f"{console.style(console.fail_mark, 'red', 'bold')} {task.name} "
                f"failed with exit code {exit_code} ({elapsed:.2f}s)"
            )
            return exit_code
        console.print(
            f"{console.style(console.ok_mark, 'green', 'bold')} {task.name} "
            + console.style(f"({elapsed:.2f}s)", "dim")
        )

    return 0


def _run_shell(command: str, cwd: Path, task: Task, config: Config) -> int:
    if not cwd.is_dir():
        raise DevFlowError(f"task '{task.name}': working directory does not exist: {cwd}")
    env = os.environ.copy()
    env.update(task.env)
    env["DEVFLOW_ROOT"] = str(config.root)
    env["DEVFLOW_TASK"] = task.name
    try:
        return subprocess.run(command, shell=True, cwd=cwd, env=env, check=False).returncode
    except KeyboardInterrupt:
        return 130

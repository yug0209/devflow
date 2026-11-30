import os
from pathlib import Path

import pytest

from devflow.config import parse_config
from devflow.console import Console
from devflow.errors import DevFlowError
from devflow.tasks import join_args, resolve_order, run_tasks


def config_for(tmp_path: Path, tasks: dict):
    return parse_config({"tasks": tasks}, root=tmp_path)


def names(tasks) -> list[str]:
    return [t.name for t in tasks]


def test_resolve_order_runs_dependencies_once(tmp_path: Path) -> None:
    config = config_for(
        tmp_path,
        {
            "install": "echo i",
            "lint": {"cmd": "echo l", "depends": ["install"]},
            "test": {"cmd": "echo t", "depends": ["install"]},
            "check": {"depends": ["lint", "test"]},
        },
    )
    assert names(resolve_order(config.tasks, ["check"])) == ["install", "lint", "test", "check"]
    assert names(resolve_order(config.tasks, ["test", "lint"])) == ["install", "test", "lint"]
    assert names(resolve_order(config.tasks, ["check"], with_deps=False)) == ["check"]


def test_resolve_order_detects_cycles(tmp_path: Path) -> None:
    config = config_for(
        tmp_path,
        {
            "a": {"cmd": "x", "depends": ["b"]},
            "b": {"cmd": "x", "depends": ["c"]},
            "c": {"cmd": "x", "depends": ["a"]},
        },
    )
    with pytest.raises(DevFlowError, match="cycle detected: a -> b -> c -> a"):
        resolve_order(config.tasks, ["a"])


def test_unknown_task_suggests(tmp_path: Path) -> None:
    config = config_for(tmp_path, {"test": "x"})
    with pytest.raises(DevFlowError, match="did you mean 'test'"):
        resolve_order(config.tasks, ["tset"])


def test_run_tasks_streams_output_in_order(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    config = config_for(
        tmp_path,
        {
            "first": "echo first-output",
            "second": {"cmd": "echo second-output", "depends": ["first"]},
        },
    )
    assert run_tasks(config, ["second"], Console(color=False)) == 0
    out = capfd.readouterr().out
    assert out.index("first-output") < out.index("second-output")


def test_run_tasks_stops_at_first_failure(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    config = config_for(
        tmp_path,
        {
            "bad": "exit 3",
            "after": {"cmd": "echo should-not-run", "depends": ["bad"]},
        },
    )
    assert run_tasks(config, ["after"], Console(color=False)) == 3
    out = capfd.readouterr().out
    assert "should-not-run" not in out
    assert "bad failed with exit code 3" in out


def test_dry_run_executes_nothing(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    marker = tmp_path / "marker"
    config = config_for(tmp_path, {"touch": f"echo hi > {marker.name}"})
    assert run_tasks(config, ["touch"], Console(color=False), dry_run=True) == 0
    assert not marker.exists()
    assert "echo hi" in capfd.readouterr().out


def test_env_and_cwd(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "sub").mkdir()
    show = "echo %GREETING% %DEVFLOW_TASK%" if os.name == "nt" else "echo $GREETING $DEVFLOW_TASK"
    config = config_for(
        tmp_path,
        {
            "env": {"cmd": show, "env": {"GREETING": "hello-env"}},
            "where": {"cmd": "cd" if os.name == "nt" else "pwd", "cwd": "sub"},
        },
    )
    assert run_tasks(config, ["env", "where"], Console(color=False), with_deps=False) == 0
    out = capfd.readouterr().out
    assert "hello-env env" in out
    assert str(Path("sub")) in out


def test_missing_cwd_is_an_error(tmp_path: Path) -> None:
    config = config_for(tmp_path, {"t": {"cmd": "echo x", "cwd": "nope"}})
    with pytest.raises(DevFlowError, match="working directory does not exist"):
        run_tasks(config, ["t"], Console(color=False))


def test_extra_args_need_single_task(tmp_path: Path) -> None:
    config = config_for(tmp_path, {"a": "echo a", "b": "echo b"})
    with pytest.raises(DevFlowError, match="single task"):
        run_tasks(config, ["a", "b"], Console(color=False), extra_args=["-x"])


def test_extra_args_appended(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    config = config_for(tmp_path, {"say": ["echo one", "echo two"]})
    assert run_tasks(config, ["say"], Console(color=False), extra_args=["extra-arg"]) == 0
    out = capfd.readouterr().out
    assert "two extra-arg" in out
    assert "one extra-arg" not in out


@pytest.mark.skipif(os.name == "nt", reason="POSIX quoting")
def test_join_args_posix() -> None:
    assert join_args(["-k", "a and b", "it's"]) == "-k 'a and b' 'it'\"'\"'s'"

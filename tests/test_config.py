from pathlib import Path

import pytest

from devflow.config import find_config, load_config, parse_config, parse_tool_check
from devflow.errors import ConfigError


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_when_no_config(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    assert not config.found
    assert config.root == tmp_path.resolve()
    assert config.tasks == {}
    assert [t.name for t in config.doctor_tools] == ["git"]
    with pytest.raises(ConfigError, match="devflow init"):
        config.require_file()


def test_find_config_walks_up(tmp_path: Path) -> None:
    cfg = write(tmp_path / "devflow.toml", "")
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert find_config(nested) == cfg.resolve()
    assert load_config(nested).root == tmp_path.resolve()


def test_pyproject_tool_table(tmp_path: Path) -> None:
    write(
        tmp_path / "pyproject.toml", '[project]\nname="x"\n\n[tool.devflow.tasks]\nhi = "echo hi"\n'
    )
    config = load_config(tmp_path)
    assert config.path == (tmp_path / "pyproject.toml").resolve()
    assert config.tasks["hi"].commands == ("echo hi",)


def test_pyproject_without_tool_table_is_ignored(tmp_path: Path) -> None:
    write(tmp_path / "pyproject.toml", '[project]\nname="x"\n')
    assert not load_config(tmp_path).found


def test_task_forms(tmp_path: Path) -> None:
    config = parse_config(
        {
            "tasks": {
                "a": "echo a",
                "b": ["echo b1", "echo b2"],
                "c": {
                    "cmd": "echo c",
                    "description": "C",
                    "depends": ["a", "b"],
                    "env": {"X": "1"},
                    "cwd": "sub",
                },
                "all": {"depends": ["c"]},
            }
        },
        root=tmp_path,
    )
    assert config.tasks["a"].commands == ("echo a",)
    assert config.tasks["b"].commands == ("echo b1", "echo b2")
    c = config.tasks["c"]
    assert (c.description, c.depends, dict(c.env), c.cwd) == ("C", ("a", "b"), {"X": "1"}, "sub")
    assert config.tasks["all"].commands == ()


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"taks": {}}, "unknown key 'taks'"),
        ({"tasks": {"t": {"cmd": "x", "depnds": []}}}, "unknown key 'depnds'"),
        ({"tasks": {"t": {"description": "nothing"}}}, "needs a `cmd`"),
        ({"tasks": {"t": {"cmd": "x", "depends": ["tset"]}, "test": "y"}}, "did you mean 'test'"),
        ({"tasks": {"t": 5}}, "expected a string"),
        ({"tasks": {"bad name": "x"}}, "invalid task name"),
        ({"tasks": {"lint": "x"}, "hooks": {"pre-comit": ["lint"]}}, "did you mean 'pre-commit'"),
        ({"tasks": {"lint": "x"}, "hooks": {"pre-commit": ["lnt"]}}, "unknown task 'lnt'"),
        ({"bump": {"files": [{"path": "x", "pattern": "no placeholder"}]}}, "must contain"),
        ({"todo": {"tags": []}}, "must not be empty"),
        ({"doctor": {"tools": ["node >= abc"]}}, "invalid tool spec"),
        ({"project": "x"}, "must be a table"),
    ],
)
def test_validation_errors(tmp_path: Path, data: dict, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        parse_config(data, root=tmp_path)


def test_invalid_toml(tmp_path: Path) -> None:
    write(tmp_path / "devflow.toml", "[tasks\n")
    with pytest.raises(ConfigError, match="invalid TOML"):
        load_config(tmp_path)


def test_hook_accepts_single_string(tmp_path: Path) -> None:
    config = parse_config({"tasks": {"lint": "x"}, "hooks": {"pre-commit": "lint"}}, root=tmp_path)
    assert config.hooks == {"pre-commit": ("lint",)}


@pytest.mark.parametrize(
    ("spec", "expected"),
    [
        ("git", ("git", None, None)),
        ("node>=18", ("node", ">=", "18")),
        ("python3 >= 3.11", ("python3", ">=", "3.11")),
        ("docker-compose==2.1.0", ("docker-compose", "==", "2.1.0")),
    ],
)
def test_parse_tool_check(spec: str, expected: tuple) -> None:
    tool = parse_tool_check(spec)
    assert (tool.name, tool.operator, tool.version) == expected


def test_parse_tool_check_table() -> None:
    tool = parse_tool_check({"name": "go", "version": ">= 1.22", "command": "go version"})
    assert (tool.name, tool.constraint, tool.command) == ("go", ">=1.22", "go version")

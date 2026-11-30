import sys

import pytest

from devflow import doctor
from devflow.config import ToolCheck, parse_tool_check


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("git version 2.43.0", "2.43.0"),
        ("Python 3.12.1", "3.12.1"),
        ("v20.11.0", "20.11.0"),
        ('openjdk version "21.0.2" 2024-01-16', "21.0.2"),
        ("no digits here", None),
    ],
)
def test_parse_version(text: str, expected: str | None) -> None:
    assert doctor.parse_version(text) == expected


@pytest.mark.parametrize(
    ("found", "op", "wanted", "ok"),
    [
        ("3.12.1", ">=", "3.11", True),
        ("3.10.9", ">=", "3.11", False),
        ("18.0", "==", "18", True),
        ("2.0", "<", "2.0.1", True),
        ("2.0.1", ">", "2.0.1", False),
        ("1.2", "!=", "1.2.0", False),
        ("1.2", "<=", "1.2", True),
    ],
)
def test_compare(found: str, op: str, wanted: str, ok: bool) -> None:
    assert doctor.compare(found, op, wanted) is ok


def test_check_tool_found_and_constraint() -> None:
    py = f"{sys.version_info.major}.{sys.version_info.minor}"
    command = f'"{sys.executable}" --version'
    ok = doctor.check_tool(
        parse_tool_check({"name": "py", "version": f">={py}", "command": command})
    )
    assert ok.ok, ok.detail
    too_new = doctor.check_tool(
        parse_tool_check({"name": "py", "version": ">=99", "command": command})
    )
    assert not too_new.ok
    assert "does not satisfy >=99" in too_new.detail


def test_check_tool_missing() -> None:
    result = doctor.check_tool(ToolCheck("definitely-not-a-real-tool-xyz"))
    assert not result.ok
    assert "not found" in result.detail
    custom = doctor.check_tool(
        ToolCheck("thing", command="definitely-not-a-real-tool-xyz --version")
    )
    assert not custom.ok


def test_check_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEVFLOW_TEST_VAR", "1")
    monkeypatch.delenv("DEVFLOW_MISSING_VAR", raising=False)
    results = doctor.run_checks([], ["DEVFLOW_TEST_VAR", "DEVFLOW_MISSING_VAR"])
    assert [(r.label, r.ok) for r in results] == [
        ("$DEVFLOW_TEST_VAR", True),
        ("$DEVFLOW_MISSING_VAR", False),
    ]

import pytest

from devflow.errors import DevFlowError
from devflow.semver import Version


@pytest.mark.parametrize(
    "text",
    [
        "0.0.0",
        "1.2.3",
        "10.20.30",
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-rc.1+build.5",
        "1.0.0+meta",
    ],
)
def test_parse_roundtrip(text: str) -> None:
    assert str(Version.parse(text)) == text


@pytest.mark.parametrize("text", ["1", "1.2", "01.2.3", "1.2.3-", "v1.2.3", "1.2.3.4", ""])
def test_parse_rejects_invalid(text: str) -> None:
    with pytest.raises(DevFlowError):
        Version.parse(text)


def test_precedence_follows_spec() -> None:
    ordered = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
        "1.0.1",
        "1.1.0",
        "2.0.0",
    ]
    versions = [Version.parse(v) for v in ordered]
    assert sorted(reversed(versions)) == versions


def test_build_metadata_ignored_for_equality() -> None:
    assert Version.parse("1.0.0+a") == Version.parse("1.0.0+b")


@pytest.mark.parametrize(
    ("current", "part", "pre", "expected"),
    [
        ("1.2.3", "patch", None, "1.2.4"),
        ("1.2.3", "minor", None, "1.3.0"),
        ("1.2.3", "major", None, "2.0.0"),
        ("1.2.3+build", "patch", None, "1.2.4"),
        # Finalising pre-releases (npm semantics)
        ("1.2.4-rc.1", "patch", None, "1.2.4"),
        ("1.3.0-rc.1", "minor", None, "1.3.0"),
        ("1.2.3-rc.1", "minor", None, "1.3.0"),
        ("2.0.0-rc.1", "major", None, "2.0.0"),
        ("2.1.0-rc.1", "major", None, "3.0.0"),
        # Starting and continuing pre-releases
        ("1.2.3", "minor", "rc", "1.3.0-rc.1"),
        ("1.2.3", "major", "beta", "2.0.0-beta.1"),
        ("1.3.0-rc.1", "minor", "rc", "1.3.0-rc.2"),
        ("2.0.0-beta.2", "major", "rc", "2.0.0-rc.1"),
        ("1.2.3", "prerelease", None, "1.2.4-rc.1"),
        ("1.2.3", "prerelease", "alpha", "1.2.4-alpha.1"),
        ("1.2.4-rc.1", "prerelease", None, "1.2.4-rc.2"),
        ("1.2.4-beta.3", "prerelease", "rc", "1.2.4-rc.1"),
    ],
)
def test_bump(current: str, part: str, pre: str | None, expected: str) -> None:
    assert str(Version.parse(current).bump(part, pre=pre)) == expected


def test_bump_unknown_part() -> None:
    with pytest.raises(DevFlowError):
        Version.parse("1.0.0").bump("huge")

from pathlib import Path

import pytest

from devflow import versionfiles
from devflow.config import VersionFile
from devflow.errors import DevFlowError


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


@pytest.mark.parametrize(
    ("name", "content"),
    [
        (
            "package.json",
            '{\n  "name": "x",\n  "version": "1.2.3",\n  "dependencies": {"a": "4.5.6"}\n}\n',
        ),
        (
            "pyproject.toml",
            '[project]\nname = "x"\nversion = "1.2.3"\n\n[tool.ruff]\ntarget-version = "py311"\n',
        ),
        ("Cargo.toml", '[package]\nname = "x"\nversion = "1.2.3"\n'),
        ("setup.cfg", "[metadata]\nname = x\nversion = 1.2.3\n"),
        ("VERSION", "1.2.3\n"),
        ("pkg/__init__.py", '"""Doc."""\n__version__ = "1.2.3"\n'),
        ("Chart.yaml", "apiVersion: v2\nversion: 1.2.3\nappVersion: 9.9.9\n"),
    ],
)
def test_locate_and_write(tmp_path: Path, name: str, content: str) -> None:
    write(tmp_path, name, content)
    version, located = versionfiles.current_version(tmp_path, [VersionFile(name)])
    assert version == "1.2.3"
    versionfiles.write_version(located, "2.0.0")
    updated = (tmp_path / name).read_text(encoding="utf-8")
    assert updated == content.replace("1.2.3", "2.0.0", 1)


def test_custom_pattern(tmp_path: Path) -> None:
    write(tmp_path, "app.go", 'package main\n\nconst Version = "0.9.1"\n')
    file = VersionFile("app.go", pattern='const Version = "{version}"')
    version, located = versionfiles.current_version(tmp_path, [file])
    assert version == "0.9.1"
    versionfiles.write_version(located, "0.10.0")
    assert 'const Version = "0.10.0"' in (tmp_path / "app.go").read_text()


def test_preserves_crlf_line_endings(tmp_path: Path) -> None:
    write(tmp_path, "VERSION", "1.0.0\r\n")
    _, located = versionfiles.current_version(tmp_path, [VersionFile("VERSION")])
    versionfiles.write_version(located, "1.0.1")
    assert (tmp_path / "VERSION").read_bytes() == b"1.0.1\r\n"


def test_files_must_agree(tmp_path: Path) -> None:
    write(tmp_path, "VERSION", "1.0.0\n")
    write(tmp_path, "pkg/__init__.py", '__version__ = "1.0.1"\n')
    with pytest.raises(DevFlowError, match="disagree"):
        versionfiles.current_version(
            tmp_path, [VersionFile("VERSION"), VersionFile("pkg/__init__.py")]
        )


def test_errors(tmp_path: Path) -> None:
    with pytest.raises(DevFlowError, match="no version files"):
        versionfiles.current_version(tmp_path, [])
    with pytest.raises(DevFlowError, match="not found"):
        versionfiles.current_version(tmp_path, [VersionFile("missing.toml")])
    write(tmp_path, "pyproject.toml", '[project]\nname = "x"\ndynamic = ["version"]\n')
    with pytest.raises(DevFlowError, match="no version string"):
        versionfiles.current_version(tmp_path, [VersionFile("pyproject.toml")])


def test_detect(tmp_path: Path) -> None:
    write(tmp_path, "package.json", '{"version": "1.0.0"}')
    write(tmp_path, "pyproject.toml", '[project]\ndynamic = ["version"]\n')
    assert [f.path for f in versionfiles.detect(tmp_path)] == ["package.json"]

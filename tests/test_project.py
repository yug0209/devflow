import json
import tomllib
from pathlib import Path

from devflow import project
from devflow.config import parse_config


def roundtrip(root: Path) -> dict:
    starter = project.detect(root)
    text = project.render_config(root, starter)
    data = tomllib.loads(text)
    parse_config(data, root=root)  # generated config must be valid
    return data


def test_python_project(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "snake"\nversion = "0.1.0"\n')
    data = roundtrip(tmp_path)
    assert data["project"]["name"] == "snake"
    assert set(data["tasks"]) >= {"lint", "test", "check"}
    assert data["hooks"] == {"pre-commit": ["lint"], "pre-push": ["test"]}
    assert data["bump"]["files"] == ["pyproject.toml"]


def test_node_project_maps_scripts(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "name": "web",
                "version": "2.0.0",
                "scripts": {
                    "test": "vitest",
                    "lint": "eslint .",
                    "build:prod": "vite build",
                    "postinstall": "x",
                },
            }
        )
    )
    (tmp_path / "pnpm-lock.yaml").write_text("")
    data = roundtrip(tmp_path)
    assert data["project"]["name"] == "web"
    assert data["tasks"]["test"]["cmd"] == "pnpm run test"
    assert data["tasks"]["build:prod"]["cmd"] == "pnpm run build:prod"
    assert "postinstall" not in data["tasks"]
    assert data["tasks"]["check"]["depends"] == ["lint", "test"]
    assert "pnpm" in data["doctor"]["tools"]


def test_go_and_rust_and_generic(tmp_path: Path) -> None:
    go = tmp_path / "go"
    go.mkdir()
    (go / "go.mod").write_text("module github.com/acme/gopher\n\ngo 1.22\n")
    assert roundtrip(go)["project"]["name"] == "gopher"

    rust = tmp_path / "rust"
    rust.mkdir()
    (rust / "Cargo.toml").write_text('[package]\nname = "crab"\nversion = "0.3.0"\n')
    data = roundtrip(rust)
    assert data["project"]["name"] == "crab"
    assert data["bump"]["files"] == ["Cargo.toml"]

    generic = tmp_path / "plain"
    generic.mkdir()
    data = roundtrip(generic)
    assert data["project"]["name"] == "plain"
    assert "hello" in data["tasks"]

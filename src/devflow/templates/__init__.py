"""Built-in project file templates.

Each template is a file in ``files/``. Placeholders use ``%%name%%`` so they do
not collide with GitHub Actions (``${{ }}``) or other templating syntaxes.
"""

from __future__ import annotations

import datetime as _dt
import re
from collections.abc import Mapping
from dataclasses import dataclass
from importlib import resources

from devflow.errors import DevFlowError


@dataclass(frozen=True)
class Template:
    name: str
    source: str
    target: str
    description: str


TEMPLATES: dict[str, Template] = {
    t.name: t
    for t in (
        Template("gitignore-python", "gitignore-python", ".gitignore", "Python .gitignore"),
        Template("gitignore-node", "gitignore-node", ".gitignore", "Node.js .gitignore"),
        Template("gitignore-go", "gitignore-go", ".gitignore", "Go .gitignore"),
        Template("editorconfig", "editorconfig", ".editorconfig", "Consistent editor settings"),
        Template("license-mit", "license-mit", "LICENSE", "MIT License"),
        Template("contributing", "contributing.md", "CONTRIBUTING.md", "Contributor guide"),
        Template(
            "code-of-conduct",
            "code-of-conduct.md",
            "CODE_OF_CONDUCT.md",
            "Short community code of conduct",
        ),
        Template(
            "github-ci-python",
            "github-ci-python.yml",
            ".github/workflows/ci.yml",
            "GitHub Actions CI for Python (ruff + pytest)",
        ),
        Template(
            "github-ci-node",
            "github-ci-node.yml",
            ".github/workflows/ci.yml",
            "GitHub Actions CI for Node.js (npm ci + test)",
        ),
        Template(
            "github-pr-template",
            "pull-request-template.md",
            ".github/PULL_REQUEST_TEMPLATE.md",
            "GitHub pull request template",
        ),
        Template(
            "github-bug-report",
            "bug-report.md",
            ".github/ISSUE_TEMPLATE/bug_report.md",
            "GitHub bug report issue template",
        ),
        Template(
            "github-dependabot",
            "dependabot.yml",
            ".github/dependabot.yml",
            "Dependabot updates for GitHub Actions",
        ),
    )
}

_PLACEHOLDER = re.compile(r"%%([a-z_]+)%%")


def get(name: str) -> Template:
    try:
        return TEMPLATES[name]
    except KeyError:
        import difflib

        close = difflib.get_close_matches(name, list(TEMPLATES), n=1)
        hint = f" (did you mean '{close[0]}'?)" if close else ""
        raise DevFlowError(
            f"unknown template '{name}'{hint}. Run `devflow template list`."
        ) from None


def read_source(template: Template) -> str:
    return (
        resources.files(__package__).joinpath("files", template.source).read_text(encoding="utf-8")
    )


def default_variables(project: str, author: str | None) -> dict[str, str]:
    return {
        "project": project,
        "author": author or f"The {project} contributors",
        "year": str(_dt.date.today().year),
    }


def render(template: Template, variables: Mapping[str, str]) -> str:
    def substitute(match: re.Match[str]) -> str:
        key = match.group(1)
        return variables.get(key, match.group(0))

    return _PLACEHOLDER.sub(substitute, read_source(template))

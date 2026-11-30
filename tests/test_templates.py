import pytest

from devflow import templates
from devflow.errors import DevFlowError


@pytest.mark.parametrize("name", sorted(templates.TEMPLATES))
def test_every_template_renders(name: str) -> None:
    template = templates.get(name)
    content = templates.render(template, templates.default_variables("demo", "Ada"))
    assert content.strip()
    assert (
        "%%project%%" not in content and "%%author%%" not in content and "%%year%%" not in content
    )


def test_variables_substituted() -> None:
    content = templates.render(
        templates.get("license-mit"), {"year": "2030", "author": "Ada Lovelace", "project": "x"}
    )
    assert "Copyright (c) 2030 Ada Lovelace" in content


def test_github_expressions_untouched() -> None:
    content = templates.render(templates.get("github-ci-python"), {"project": "x"})
    assert "${{ matrix.python-version }}" in content


def test_unknown_template_suggests() -> None:
    with pytest.raises(DevFlowError, match="did you mean 'license-mit'"):
        templates.get("licence-mit")


def test_default_author_fallback() -> None:
    assert templates.default_variables("demo", None)["author"] == "The demo contributors"

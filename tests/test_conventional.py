from devflow import conventional
from devflow.git import Commit


def c(subject: str, body: str = "", sha: str = "a" * 40) -> Commit:
    return Commit(sha=sha, subject=subject, body=body)


def test_parse_basic() -> None:
    parsed = conventional.parse(c("feat(api): add search endpoint"))
    assert parsed is not None
    assert (parsed.type, parsed.scope, parsed.description) == ("feat", "api", "add search endpoint")
    assert not parsed.breaking


def test_parse_breaking_bang_and_footer() -> None:
    bang = conventional.parse(c("refactor!: drop python 3.10"))
    assert bang is not None and bang.breaking
    footer = conventional.parse(
        c("feat: new config", "BREAKING CHANGE: `foo` was renamed to `bar`")
    )
    assert footer is not None and footer.breaking
    assert footer.breaking_note == "`foo` was renamed to `bar`"


def test_parse_non_conventional() -> None:
    assert conventional.parse(c("Update README")) is None
    assert conventional.parse(c("feat:missing space")) is None


def test_recommend_bump() -> None:
    assert conventional.recommend_bump([]) is None
    assert conventional.recommend_bump([c("docs: typo")]) == "patch"
    assert conventional.recommend_bump([c("Random commit")]) == "patch"
    assert conventional.recommend_bump([c("fix: x"), c("feat: y")]) == "minor"
    assert conventional.recommend_bump([c("feat: y"), c("fix!: z")]) == "major"


def test_render_groups_sections_in_order() -> None:
    commits = [
        c("fix: handle empty input", sha="1" * 40),
        c("feat(cli): add --json", sha="2" * 40),
        c("chore: bump deps", sha="3" * 40),
        c("feat!: new config format", sha="4" * 40),
        c("Merge stuff", sha="5" * 40),
    ]
    out = conventional.render_changelog(commits, version="2.0.0", date="2026-01-01")
    assert out.startswith("## [2.0.0] - 2026-01-01")
    assert (
        out.index("### Breaking Changes") < out.index("### Features") < out.index("### Bug Fixes")
    )
    assert "- **cli:** add --json (2222222)" in out
    assert "bump deps" not in out  # maintenance hidden by default
    assert "Merge stuff" not in out


def test_render_include_all() -> None:
    commits = [c("chore: bump deps"), c("Tweak things"), c("wip: experiments")]
    out = conventional.render_changelog(commits, include_all=True)
    assert "### Maintenance" in out and "bump deps" in out
    assert "### Other Changes" in out and "Tweak things" in out and "experiments" in out


def test_render_links_for_github() -> None:
    out = conventional.render_changelog([c("fix: crash (#42)", sha="b" * 40)], github_slug="o/r")
    assert "[#42](https://github.com/o/r/issues/42)" in out
    assert f"[bbbbbbb](https://github.com/o/r/commit/{'b' * 40})" in out


def test_render_empty() -> None:
    assert "_No notable changes._" in conventional.render_changelog([])


def test_prepend_to_changelog() -> None:
    section = "## [1.1.0] - 2026-02-01\n\n### Features\n\n- new\n"
    created = conventional.prepend_to_changelog(None, section)
    assert created.startswith("# Changelog")
    assert section.strip() in created

    existing = "# Changelog\n\nIntro.\n\n## [1.0.0] - 2026-01-01\n\n- old\n"
    updated = conventional.prepend_to_changelog(existing, section)
    assert updated.index("## [1.1.0]") < updated.index("## [1.0.0]")
    assert updated.startswith("# Changelog\n\nIntro.\n\n")

    no_releases = conventional.prepend_to_changelog("# Changelog\n", section)
    assert no_releases.endswith(section)

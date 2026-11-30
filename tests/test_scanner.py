from pathlib import Path

from devflow import scanner

TAGS = ("TODO", "FIXME", "HACK", "XXX")


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_pattern_variants() -> None:
    pattern = scanner.build_pattern(TAGS)
    cases = {
        "# TODO: tidy up": ("TODO", "tidy up", None),
        "// FIXME(alice): off by one": ("FIXME", "off by one", "alice"),
        "/* HACK work around bug */": ("HACK", "work around bug", None),
        "<!-- TODO: docs -->": ("TODO", "docs", None),
        "x = 1  # XXX": ("XXX", "", None),
        " * TODO: inside a JSDoc block": ("TODO", "inside a JSDoc block", None),
        "-- FIXME: sql comment": ("FIXME", "sql comment", None),
        "TODO write the docs": ("TODO", "write the docs", None),
        "    TODO: indented docstring line": ("TODO", "indented docstring line", None),
    }
    for line, (tag, text, author) in cases.items():
        found = list(scanner.scan_file_text(line, pattern))
        assert len(found) == 1, line
        assert (found[0].tag, found[0].text, found[0].author) == (tag, text, author)


def test_pattern_ignores_lookalikes() -> None:
    pattern = scanner.build_pattern(TAGS)
    for line in ["TODOS = []", "mastodon_TODO = 1", 'tags = ["TODO", "FIXME"]', "autodo: x"]:
        assert not list(scanner.scan_file_text(line, pattern)), line


def test_scan_plain_directory(tmp_path: Path) -> None:
    write(tmp_path, "src/app.py", "a = 1\n# TODO: first\n# FIXME: second\n")
    write(tmp_path, "node_modules/lib/index.js", "// TODO: vendored, ignore\n")
    write(tmp_path, "image.bin", "TODO: \0binary")
    findings = scanner.scan(tmp_path, TAGS)
    assert [(f.path, f.line, f.tag) for f in findings] == [
        ("src/app.py", 2, "TODO"),
        ("src/app.py", 3, "FIXME"),
    ]


def test_scan_respects_gitignore_and_excludes(repo: Path) -> None:
    write(repo, ".gitignore", "ignored/\n")
    write(repo, "ignored/x.py", "# TODO: ignored by git\n")
    write(repo, "vendor/lib.py", "# TODO: excluded by config\n")
    write(repo, "app.min.js", "// TODO: excluded by glob\n")
    write(repo, "src/keep.py", "# TODO: keep me\n")
    findings = scanner.scan(repo, TAGS, exclude=["vendor/**", "*.min.js"])
    assert [f.path for f in findings] == ["src/keep.py"]


def test_scan_limited_to_paths(tmp_path: Path) -> None:
    write(tmp_path, "a/one.py", "# TODO: a\n")
    write(tmp_path, "b/two.py", "# TODO: b\n")
    findings = scanner.scan(tmp_path, TAGS, paths=[tmp_path / "b"])
    assert [f.path for f in findings] == ["b/two.py"]


def test_custom_tags(tmp_path: Path) -> None:
    write(tmp_path, "x.py", "# NOTE: hi\n# TODO: not requested\n")
    findings = scanner.scan(tmp_path, ("NOTE",))
    assert [f.tag for f in findings] == ["NOTE"]

# Contributing to DevFlow

Thanks for your interest in improving DevFlow! Bug reports, documentation fixes,
new templates, and new commands are all welcome — no contribution is too small.

## Ways to contribute

- **Report a bug** — open an issue with steps to reproduce, what you expected, and what
  happened. Include your OS, Python version, and `devflow --version`.
- **Suggest a feature** — describe the repetitive task you want automated. Example
  commands or config snippets help a lot.
- **Improve the docs** — typos, unclear explanations, and missing examples are great
  first contributions.
- **Add a template** — see [Adding a template](docs/architecture.md#adding-a-template).
- **Add a command** — see [Adding a command](docs/architecture.md#adding-a-command).
  Please open an issue first for larger features so we can agree on the design.

Issues labelled `good first issue` are a good place to start.

## Development setup

DevFlow needs Python 3.11+ and git.

```bash
git clone https://github.com/yug0209/devflow.git
cd devflow
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

DevFlow manages its own workflow, so once installed:

```bash
devflow doctor          # check your toolchain
devflow tasks           # see the available tasks
devflow hooks install   # lint on commit, full check on push
devflow run check       # lint + type-check + tests — what CI runs
```

Other handy tasks: `devflow run fmt` (auto-format) and `devflow run cov` (coverage report).

## Guidelines

- **Zero runtime dependencies.** DevFlow only uses the Python standard library. Dev
  tools (pytest, ruff, mypy) are fine.
- **Tests for behaviour changes.** Bug fixes should include a test that fails without
  the fix. Tests must pass on Linux, macOS, and Windows.
- **Types and style.** Code is type-checked with `mypy --strict` and formatted with ruff.
- **User-facing errors** should raise `DevFlowError` with a message that says what went
  wrong *and* how to fix it.
- **Safe by default.** Commands must not delete or overwrite anything without an
  explicit flag.
- **Docs.** Update `docs/` and the README when you change behaviour or add options.

## Commit messages

We use [Conventional Commits](https://www.conventionalcommits.org) — DevFlow generates
its own changelog from them:

```
feat(todo): add --format csv
fix(bump): keep CRLF line endings in version files
docs: explain hook backups
```

Use `!` or a `BREAKING CHANGE:` footer for breaking changes.

## Pull requests

1. Fork the repo and create a branch from `main`.
2. Make your change with tests and docs.
3. Run `devflow run check`.
4. Open a pull request and fill in the template.

A maintainer will review it as soon as possible. Thank you! 💙

## Releasing (maintainers)

```bash
devflow bump auto --changelog --tag
git push --follow-tags
```

## Code of conduct

Everyone participating in this project is expected to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

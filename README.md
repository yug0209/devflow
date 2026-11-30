<div align="center">

# DevFlow

**Automate the repetitive parts of your development workflow.**

A free, open-source, zero-dependency toolkit for individual developers, small teams,
and open-source maintainers.

[![CI](https://github.com/yug0209/devflow/actions/workflows/ci.yml/badge.svg)](https://github.com/yug0209/devflow/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

</div>

---

Every project accumulates the same chores: remembering the right lint and test
commands, writing release notes, bumping version numbers in three files, cleaning
up merged branches, wiring up git hooks, copying a `.gitignore` from the last
project. DevFlow puts all of that behind one small CLI, configured by one
readable file.

```console
$ devflow init
✓ created devflow.toml for a python project

$ devflow run check
▶ lint ruff check .
All checks passed!
✓ lint (0.08s)
▶ test pytest
........................................ [100%]
✓ test (1.92s)

$ devflow bump auto --changelog --tag
Conventional Commits since v0.3.1 suggest: minor
0.3.1 → 0.4.0
✓ updated pyproject.toml
✓ updated CHANGELOG.md
✓ committed: chore(release): v0.4.0
✓ tagged v0.4.0
Push with: git push --follow-tags
```

## Features

| Command | What it does |
| --- | --- |
| `devflow init` | Detects your stack (Python, Node.js, Go, Rust) and writes a starter `devflow.toml`. |
| `devflow run` / `tasks` | A dependency-aware task runner: define `lint`, `test`, `check` once and run them anywhere. |
| `devflow changelog` | Generates Markdown release notes from [Conventional Commits](https://www.conventionalcommits.org), with GitHub links. |
| `devflow bump` | Bumps the [semantic version](https://semver.org) in every file that holds it; optionally updates the changelog, commits, and tags. |
| `devflow hooks` | Installs git hooks that run your tasks (`pre-commit = ["lint"]`), without clobbering existing hooks. |
| `devflow todo` | Finds `TODO` / `FIXME` / `HACK` notes, respects `.gitignore`, outputs text, JSON or Markdown, and can fail CI. |
| `devflow doctor` | Checks that required tools (with versions) and environment variables are present. Great for onboarding. |
| `devflow branches` | Lists and cleans up branches that were merged, or whose pull request branch was deleted. |
| `devflow template` | Adds common files: `.gitignore`s, `LICENSE`, `.editorconfig`, GitHub Actions CI, issue/PR templates. |

**Design principles**

- **Zero runtime dependencies.** Pure Python standard library — nothing to audit, nothing to break.
- **One readable config file.** `devflow.toml`, or a `[tool.devflow]` table in `pyproject.toml`.
- **Safe by default.** Nothing is deleted or overwritten without an explicit flag; `--dry-run` everywhere it matters.
- **Works with your stack.** Tasks are plain shell commands, so DevFlow fits Python, JavaScript, Go, Rust, or anything else.
- **Cross-platform.** Tested on Linux, macOS, and Windows.

## Installation

DevFlow requires Python 3.11 or newer.

```bash
pipx install git+https://github.com/yug0209/devflow.git
```

Or with pip, into the current environment:

```bash
pip install git+https://github.com/yug0209/devflow.git
```

You can also run it as a module: `python -m devflow --help`.

> A PyPI release is on the roadmap. Until then, install from GitHub as shown above.

## Quick start

```bash
cd your-project
devflow init            # create devflow.toml (detects your stack)
devflow tasks           # see what's available
devflow run check       # run lint + tests
devflow doctor          # verify your toolchain
devflow hooks install   # lint on commit, test on push
```

## Configuration

Everything lives in `devflow.toml` at the root of your project (DevFlow searches the
current directory and its parents). Every section is optional.

```toml
[project]
name = "my-app"

[tasks]
# The short forms: a single command, or a list of commands run in order.
fmt = "ruff format ."
build = ["python -m build", "twine check dist/*"]

# The full form.
[tasks.lint]
cmd = "ruff check ."
description = "Lint the codebase"

[tasks.test]
cmd = "pytest"
description = "Run the test suite"
env = { PYTHONWARNINGS = "error" }

[tasks.check]
depends = ["lint", "test"]      # dependencies run first, once each
description = "Everything CI runs"

[hooks]
pre-commit = ["lint"]
pre-push = ["test"]

[bump]
files = ["pyproject.toml", "src/my_app/__init__.py"]
tag_prefix = "v"

[doctor]
tools = ["git", "python3>=3.11", "node>=20"]
env = ["DATABASE_URL"]

[todo]
tags = ["TODO", "FIXME", "HACK", "XXX"]
exclude = ["vendor/**", "*.min.js"]
```

See **[docs/configuration.md](docs/configuration.md)** for every option.

## Usage highlights

**Pass extra arguments to a task**

```bash
devflow run test -- -k "smoke and not slow"
```

**Preview a release before cutting it**

```bash
devflow changelog                  # unreleased changes, printed to stdout
devflow bump auto --dry-run        # which version would be next?
devflow bump minor --pre rc        # 1.4.2 -> 1.5.0-rc.1
devflow bump prerelease            # 1.5.0-rc.1 -> 1.5.0-rc.2
devflow bump minor                 # 1.5.0-rc.2 -> 1.5.0
```

**Keep CI honest**

```bash
devflow todo --fail-on FIXME       # exit 1 if any FIXME is present
devflow todo --format markdown     # paste a TODO report into an issue
devflow doctor --json              # machine-readable environment report
```

**Tidy up after merged pull requests**

```bash
devflow branches                   # list branches merged into main
devflow branches --gone            # include branches whose remote was deleted
devflow branches --delete          # delete the merged ones
```

**Bootstrap a new repository**

```bash
devflow template list
devflow template add gitignore-python license-mit editorconfig github-ci-python
```

Full reference: **[docs/commands.md](docs/commands.md)**.

## Documentation

- [Getting started](docs/getting-started.md)
- [Configuration reference](docs/configuration.md)
- [Command reference](docs/commands.md)
- [Architecture & extending DevFlow](docs/architecture.md)

## Roadmap

- [ ] Publish to PyPI
- [ ] `devflow release` — push tags and create GitHub releases via the GitHub API
- [ ] Parallel task execution (`depends` that can run concurrently)
- [ ] Watch mode (`devflow run test --watch`)
- [ ] Plugin entry points for third-party commands
- [ ] Monorepo support (per-package configs and versions)

Have an idea? [Open an issue](https://github.com/yug0209/devflow/issues) — feedback shapes the roadmap.

## Contributing

Contributions of all sizes are welcome: bug reports, docs fixes, new templates, and
new commands. Start with **[CONTRIBUTING.md](CONTRIBUTING.md)** — DevFlow uses itself
for its own workflow, so `devflow run check` is all you need before opening a PR.

Please follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE) © DevFlow contributors

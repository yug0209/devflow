# Getting started

This guide takes you from zero to an automated workflow in about five minutes.

## 1. Install

DevFlow needs **Python 3.11+** and **git**.

```bash
pipx install git+https://github.com/yug0209/devflow.git
devflow --version
```

No pipx? `pip install git+https://github.com/yug0209/devflow.git` works too, and
`python -m devflow` is always available as an alternative to the `devflow` command.

## 2. Create a config

From the root of your project:

```bash
devflow init
```

DevFlow looks at your project and writes a `devflow.toml` tailored to it:

| Detected file | Project type | Example tasks |
| --- | --- | --- |
| `package.json` | Node.js | one task per `package.json` script, run with npm / pnpm / yarn / bun |
| `pyproject.toml`, `setup.py` | Python | `fmt`, `lint` (ruff), `test` (pytest) |
| `go.mod` | Go | `fmt`, `lint` (go vet), `test`, `build` |
| `Cargo.toml` | Rust | `fmt`, `lint` (clippy), `test`, `build` |
| anything else | generic | an example `hello` task |

Every project also gets a `check` task that runs everything CI should run. Open
`devflow.toml` and adjust the commands to match how your project actually works —
it's designed to be read and edited by humans.

Prefer not to add a file? Put the same settings in `pyproject.toml` under
`[tool.devflow]` (e.g. `[tool.devflow.tasks]`).

## 3. Run tasks

```bash
devflow tasks              # list tasks
devflow run lint           # run one task
devflow run check          # run a task and its dependencies, in order, once each
devflow run test -- -x     # pass extra arguments to the task's last command
devflow run check -n       # dry run: show what would run
```

Tasks run from the project root (the directory containing `devflow.toml`), so they
behave the same no matter which sub-directory you call them from.

## 4. Automate with git hooks

```bash
devflow hooks install
```

With the default config, `lint` now runs before every commit and `test` before every
push. Need to skip once? `git commit --no-verify`. DevFlow never overwrites hooks it
didn't create unless you pass `--force` (and then it keeps a backup).

## 5. Check your environment

```bash
devflow doctor
```

List the tools your project needs under `[doctor]` — with minimum versions — and new
contributors get a one-command answer to "why doesn't this build on my machine?".

## 6. Release

Write commits using [Conventional Commits](https://www.conventionalcommits.org)
(`feat: ...`, `fix: ...`) and releases become one command:

```bash
devflow changelog                     # preview the release notes
devflow bump auto --changelog --tag   # bump version, update CHANGELOG.md, commit, tag
git push --follow-tags
```

## Next steps

- [Configuration reference](configuration.md)
- [Command reference](commands.md)
- Add standard files to a project: `devflow template list`

# Configuration reference

DevFlow is configured with [TOML](https://toml.io). It searches the current directory
and then each parent directory for:

1. `devflow.toml`, or
2. `pyproject.toml` containing a `[tool.devflow]` table (all tables below are then
   nested under it, e.g. `[tool.devflow.tasks]`).

The directory holding that file is the **project root**. Relative paths are resolved
against it, and tasks run there by default. Use `devflow -c path/to/file.toml ...` to
pick a config explicitly.

Every section is optional. Unknown keys are rejected with a helpful message, so typos
like `depnds` are caught immediately.

## `[project]`

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `name` | string | directory name | Used by templates (`%%project%%`). |

## `[tasks]`

Each task has a name (letters, digits, `-`, `_`, `.`, `:`) and can be written in three
ways:

```toml
[tasks]
lint = "ruff check ."                       # a single command
build = ["npm run clean", "npm run build"]  # several commands, run in order

[tasks.test]                                # the full form
cmd = "pytest"
description = "Run the test suite"
depends = ["lint"]
env = { PYTHONWARNINGS = "error" }
cwd = "backend"
```

| Key | Type | Description |
| --- | --- | --- |
| `cmd` | string or list of strings | Shell command(s). Execution stops at the first failing command. |
| `description` | string | Shown by `devflow tasks`. |
| `depends` | list of task names | Run before this task. Each task runs at most once per invocation; cycles are an error. |
| `env` | table of strings | Extra environment variables for this task. |
| `cwd` | string | Working directory, relative to the project root. |

A task needs at least one of `cmd` or `depends`. A task with only `depends` is an
*aggregate* — handy for `check` or `ci` tasks.

Commands run through your platform's shell (`/bin/sh` on Linux/macOS, `cmd.exe` on
Windows), so pipes, `&&`, and variable expansion work as usual. Every task also gets
two environment variables:

- `DEVFLOW_ROOT` — absolute path of the project root
- `DEVFLOW_TASK` — name of the running task

## `[hooks]`

Map [git hook](https://git-scm.com/docs/githooks) names to the tasks they should run:

```toml
[hooks]
pre-commit = ["lint"]
pre-push = ["test"]
commit-msg = "check-message"   # a single task can be a plain string
```

Supported hooks: `applypatch-msg`, `commit-msg`, `post-checkout`, `post-commit`,
`post-merge`, `post-rewrite`, `pre-applypatch`, `pre-commit`, `pre-merge-commit`,
`pre-push`, `pre-rebase`, `prepare-commit-msg`.

After editing this table, run `devflow hooks install` again (`devflow hooks status`
tells you when hooks are outdated).

## `[bump]`

```toml
[bump]
files = [
  "pyproject.toml",
  "package.json",
  "src/app/__init__.py",
  { path = "cmd/version.go", pattern = 'const Version = "{version}"' },
]
tag_prefix = "v"
message = "chore(release): {tag}"
```

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `files` | list | auto-detected | Files containing the version. All must agree. |
| `tag_prefix` | string | `"v"` | Tags look like `v1.2.3`. Also used to find the previous release. |
| `message` | string | `"chore(release): {tag}"` | Commit message for `--commit`. Placeholders: `{tag}`, `{version}`, `{previous}`. |

Only the **first** version string in each file is changed. DevFlow knows these files:

| File | What it matches |
| --- | --- |
| `package.json` | `"version": "1.2.3"` |
| `pyproject.toml`, `Cargo.toml` | `version = "1.2.3"` at the start of a line |
| `setup.cfg` | `version = 1.2.3` |
| `VERSION`, `version.txt` | a line containing only the version |
| `*.py` | `__version__ = "1.2.3"` |
| anything else | `version: 1.2.3`, `version = "1.2.3"`, … (case-insensitive) |

For anything else, give a `pattern` containing `{version}`. If `files` is omitted,
DevFlow uses whichever of `package.json`, `pyproject.toml`, `Cargo.toml`, `setup.cfg`,
and `VERSION` exist in the project root and contain a static version.

## `[changelog]`

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `file` | string | `"CHANGELOG.md"` | File updated by `changelog --write` and `bump --changelog`. |

## `[doctor]`

```toml
[doctor]
tools = [
  "git",
  "node>=20",
  "python3>=3.11",
  { name = "go", version = ">=1.22" },
  { name = "psql", command = "psql --version" },
]
env = ["DATABASE_URL", "GITHUB_TOKEN"]
```

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `tools` | list | `["git"]` | Executables to check. Version operators: `>=`, `>`, `<=`, `<`, `==`, `!=`. |
| `env` | list of strings | `[]` | Environment variables that must be set and non-empty. |

The version is read from `<tool> --version` (or a built-in alternative for tools such as
`go`, `java`, and `terraform`). Use the table form with `command` for anything unusual.

## `[todo]`

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `tags` | list of strings | `["TODO", "FIXME", "HACK", "XXX"]` | Annotations to search for. |
| `exclude` | list of globs | `[]` | Paths to skip, e.g. `"vendor/**"`, `"*.min.js"`, `"docs"`. |

Inside a git repository, only tracked and untracked-but-not-ignored files are scanned,
so `.gitignore` is respected automatically. Outside git, common dependency and build
directories (`node_modules`, `.venv`, `dist`, …) are skipped. Binary files and files
over 1 MB are always skipped.

## A complete example

```toml
[project]
name = "acme-web"

[tasks.install]
cmd = "pnpm install"

[tasks.lint]
cmd = "pnpm run lint"
depends = ["install"]

[tasks.test]
cmd = "pnpm run test"
depends = ["install"]
env = { CI = "true" }

[tasks.check]
depends = ["lint", "test"]
description = "Everything CI runs"

[hooks]
pre-commit = ["lint"]
pre-push = ["check"]

[bump]
files = ["package.json"]

[doctor]
tools = ["git", "node>=20", "pnpm>=9"]
env = ["DATABASE_URL"]

[todo]
exclude = ["public/vendor/**"]
```

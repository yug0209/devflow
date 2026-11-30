# Architecture & extending DevFlow

DevFlow is a small, dependency-free Python package. This page explains how it is put
together so you can find your way around and add features confidently.

## Layout

```
src/devflow/
├── cli.py            # argument parsing, error handling, entry point
├── context.py        # Context: cwd, console, lazily-loaded config
├── config.py         # find, parse, and validate devflow.toml
├── console.py        # colour/unicode-aware output (NO_COLOR, FORCE_COLOR)
├── errors.py         # DevFlowError, ConfigError, GitError
├── commands/         # one module per CLI command — thin wrappers
│   ├── __init__.py   # COMMANDS registry
│   ├── run.py, bump.py, changelog.py, ...
├── tasks.py          # dependency resolution and task execution
├── conventional.py   # Conventional Commit parsing + changelog rendering
├── semver.py         # Semantic Versioning parse/compare/bump
├── versionfiles.py   # find and rewrite versions inside files
├── git.py            # thin wrappers around the git CLI
├── hooks.py          # git hook install/uninstall/status
├── scanner.py        # TODO/FIXME scanning
├── doctor.py         # tool/version/env checks
├── branches.py       # stale-branch detection
├── project.py        # project detection for `devflow init`
└── templates/        # built-in file templates (files/ + registry)
```

## Design rules

1. **Commands are thin.** `commands/*.py` parse arguments, call library modules, and
   print results. Logic lives in the library modules, which never print and are
   tested directly.
2. **Errors are values with advice.** Anything the user can fix raises
   `DevFlowError` (or a subclass) with a message that says how to fix it. `cli.main`
   prints it and exits with `exit_code`. Unexpected exceptions are bugs and keep their
   traceback.
3. **No runtime dependencies.** TOML parsing uses `tomllib`, the CLI uses `argparse`,
   git is driven through its command line.
4. **Config is validated up front.** `config.parse_config` rejects unknown keys and
   dangling references (unknown tasks in `depends` or `[hooks]`) with suggestions.
5. **Safe by default.** Destructive operations need explicit flags.

## Request flow

```
devflow run check
   │
   ├─ cli.main ─ splits off args after "--", parses options
   ├─ Context(cwd, console)      config is loaded on first access
   ├─ commands/run.handle_run
   │     └─ tasks.run_tasks
   │          ├─ tasks.resolve_order   depth-first, de-duplicated, cycle detection
   │          └─ subprocess.run(cmd, shell=True, cwd=root, env=...)
   └─ exit code returned to the shell
```

## Adding a command

1. Create `src/devflow/commands/mycommand.py`:

   ```python
   """``devflow mycommand`` — one-line summary."""

   from __future__ import annotations

   import argparse

   from devflow.context import Context


   def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
       p = sub.add_parser("mycommand", help="short help shown in `devflow --help`")
       p.add_argument("--flag", action="store_true")
       p.set_defaults(handler=handle)


   def handle(args: argparse.Namespace, ctx: Context) -> int:
       config = ctx.config  # devflow.toml, already validated
       ctx.console.success("done")
       return 0  # exit code
   ```

2. Add it to `COMMANDS` in `src/devflow/commands/__init__.py`.
3. Put the real logic in a library module and unit-test it; add an end-to-end test
   in `tests/test_cli.py` using the `cli` fixture.
4. If it needs configuration, add a table in `config.py` (`_TOP_LEVEL_KEYS`, a field on
   `Config`, validation in `parse_config`) and document it in `docs/configuration.md`.
5. Document the command in `docs/commands.md` and the README table.

## Adding a template

1. Add the file to `src/devflow/templates/files/`. Use `%%project%%`, `%%author%%`, and
   `%%year%%` for substitutions — this syntax never clashes with GitHub Actions
   (`${{ }}`), Jinja, or shell variables.
2. Register it in `TEMPLATES` in `src/devflow/templates/__init__.py` with a name,
   target path, and description.
3. `tests/test_templates.py` automatically checks that every registered template
   renders.

## Testing

```bash
devflow run test     # or: pytest
devflow run cov      # with coverage
```

Useful fixtures in `tests/conftest.py`:

- `repo` — a fresh git repository on `main` with an identity configured
- `commit(message, files=None)` — create a commit, optionally writing files
- `git(path, *args)` — run git in a directory
- `cli(*args, cwd=...)` — run DevFlow in-process; returns `(exit_code, stdout, stderr)`

Tests run on Linux, macOS, and Windows in CI. When a test runs shell commands, stick to
ones that behave the same in `sh` and `cmd.exe` (like `echo` and `exit N`), or branch on
`os.name`.

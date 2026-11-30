# Command reference

Global options go **before** the command:

| Option | Description |
| --- | --- |
| `-C DIR` | Run as if DevFlow was started in `DIR` (like `git -C`). |
| `-c FILE`, `--config FILE` | Use a specific config file instead of searching for one. |
| `--no-color` | Disable colours. DevFlow also honours `NO_COLOR` and `FORCE_COLOR`. |
| `-V`, `--version` | Print the version. |

Exit codes: `0` success, `1` a check failed or an error occurred, `2` invalid usage.
`devflow run` exits with the failing command's own exit code.

---

## `devflow init`

Create a starter `devflow.toml` for the current directory.

```
devflow init [--force] [--stdout]
```

| Option | Description |
| --- | --- |
| `--force` | Overwrite an existing `devflow.toml`. |
| `--stdout` | Print the generated config instead of writing it. |

---

## `devflow run`

Run tasks and their dependencies.

```
devflow run [TASK ...] [-n] [--no-deps] [-- ARGS ...]
```

| Option | Description |
| --- | --- |
| `TASK ...` | One or more tasks. Without any, lists the available tasks. |
| `-n`, `--dry-run` | Print the commands without running them. |
| `--no-deps` | Run only the named tasks, skipping their dependencies. |
| `-- ARGS ...` | Append arguments to the last command of the (single) named task. |

```bash
devflow run check
devflow run lint test --no-deps
devflow run test -- -k "login and not slow"
```

## `devflow tasks`

List configured tasks with their descriptions and dependencies.

```
devflow tasks [--json]
```

---

## `devflow changelog`

Render release notes from [Conventional Commits](https://www.conventionalcommits.org).

```
devflow changelog [--from REF] [--to REF] [--version VERSION] [--all] [--write] [--no-links]
```

| Option | Description |
| --- | --- |
| `--from REF` | Start after this ref. Default: the latest tag matching `tag_prefix`. |
| `--to REF` | End at this ref. Default: `HEAD`. |
| `--version VERSION` | Heading for the section (e.g. `1.4.0`); adds today's date. Default: `Unreleased`. |
| `--all` | Also include maintenance commits (`build`, `chore`, `ci`, `style`, `test`) and non-conventional commits. |
| `--write` | Prepend to the changelog file instead of printing. |
| `--no-links` | Don't link commits and `#123` references to GitHub. |

Commits are grouped into **Breaking Changes**, **Features**, **Bug Fixes**,
**Performance**, **Refactoring**, **Documentation**, and **Reverts**. A commit is
breaking if its type has a `!` (`feat!: ...`) or its body has a `BREAKING CHANGE:`
footer. Merge commits are skipped. When `origin` points to GitHub, short SHAs and
`#123` references become links.

---

## `devflow bump`

Bump the [semantic version](https://semver.org) in every configured file.

```
devflow bump {major,minor,patch,prerelease,auto} [--pre LABEL] [-n] [--changelog] [--commit] [--tag]
```

| Option | Description |
| --- | --- |
| `major` / `minor` / `patch` | Bump that component. Bumping a pre-release finalises it when possible (`2.0.0-rc.1` → `major` → `2.0.0`). |
| `prerelease` | Increment the pre-release counter (`1.3.0-rc.1` → `1.3.0-rc.2`), or start one on the next patch. |
| `auto` | Choose from commits since the last tag: breaking → `major`, `feat` → `minor`, otherwise `patch`. |
| `--pre LABEL` | Produce a pre-release, e.g. `--pre rc` → `1.3.0-rc.1`. |
| `-n`, `--dry-run` | Show the next version and the files that would change. |
| `--changelog` | Prepend release notes for the new version to the changelog file. |
| `--commit` | Commit the changed files (only those files) using `[bump].message`. |
| `--tag` | Create an annotated tag `<tag_prefix><version>`. Implies `--commit`. |

```bash
devflow bump patch                    # 1.4.2 -> 1.4.3
devflow bump minor --pre beta         # 1.4.3 -> 1.5.0-beta.1
devflow bump prerelease               # 1.5.0-beta.1 -> 1.5.0-beta.2
devflow bump auto --changelog --tag   # full release
```

DevFlow refuses to continue if the version files disagree or if the tag already
exists, before changing anything.

---

## `devflow hooks`

```
devflow hooks install [--force]
devflow hooks status
devflow hooks uninstall
```

- **install** writes a small shell script for each hook in `[hooks]`. It runs
  `devflow run <tasks>` and falls back to `python -m devflow` if `devflow` isn't on
  `PATH` (e.g. in GUI git clients). Existing hooks that DevFlow didn't create are
  skipped; with `--force` they're moved to `<hook>.devflow-backup`.
- **status** shows each configured hook as *installed*, *not installed*, *outdated*,
  or *conflict*.
- **uninstall** removes DevFlow-managed hooks and restores any backups.

Hooks are written to the directory git actually uses, so `core.hooksPath` and
worktrees are respected.

---

## `devflow todo`

Find annotations such as `TODO`, `FIXME`, `HACK`, and `XXX`.

```
devflow todo [PATH ...] [-t TAG]... [-f {text,json,markdown}] [--fail-on TAGS]
```

| Option | Description |
| --- | --- |
| `PATH ...` | Limit the scan to these files or directories. |
| `-t TAG`, `--tag TAG` | Tag to search for (repeatable). Overrides `[todo].tags`. |
| `-f`, `--format` | `text` (default), `json`, or `markdown` (a table to paste into an issue). |
| `--fail-on TAGS` | Comma-separated tags that make the command exit with `1` — use it in CI. |

Recognised forms include `TODO: text`, `TODO(alice): text`, and `FIXME text`. A tag
counts when it starts a line or directly follows a comment marker (`#`, `//`, `/*`, `*`,
`<!--`, `--`, `;`, `%`), so prose that merely mentions "TODO" and look-alikes such as
`TODOS` are ignored.

---

## `devflow doctor`

Check the tools and environment variables listed in `[doctor]`.

```
devflow doctor [--json]
```

Exits with `1` if any check fails, so it works as a CI step or an onboarding script.

---

## `devflow branches`

List local branches that are safe to clean up.

```
devflow branches [--base BRANCH] [--gone] [--delete [--force]]
```

| Option | Description |
| --- | --- |
| `--base BRANCH` | Branch to compare against. Default: `origin/HEAD`, else `main`, `master`, `trunk`, or `develop`. |
| `--gone` | Also list branches whose upstream was deleted — typical after a squash-merged pull request. Run `git fetch --prune` first. |
| `--delete` | Delete the listed *merged* branches (`git branch -d`). |
| `--force` | With `--delete`, also delete *gone* branches, which git considers unmerged (`git branch -D`). |

The current branch and `main`, `master`, `develop`, `development`, `trunk`, and
`release` are never listed.

---

## `devflow template`

```
devflow template list
devflow template add NAME [NAME ...] [--force] [--stdout] [--var KEY=VALUE]...
```

| Template | Writes |
| --- | --- |
| `gitignore-python`, `gitignore-node`, `gitignore-go` | `.gitignore` |
| `editorconfig` | `.editorconfig` |
| `license-mit` | `LICENSE` |
| `contributing` | `CONTRIBUTING.md` |
| `code-of-conduct` | `CODE_OF_CONDUCT.md` |
| `github-ci-python`, `github-ci-node` | `.github/workflows/ci.yml` |
| `github-pr-template` | `.github/PULL_REQUEST_TEMPLATE.md` |
| `github-bug-report` | `.github/ISSUE_TEMPLATE/bug_report.md` |
| `github-dependabot` | `.github/dependabot.yml` |

Variables: `project` (from `[project].name`), `author` (from `git config user.name`),
and `year`. Override any of them with `--var author="Jane Doe"`. Existing files are
never overwritten without `--force`.

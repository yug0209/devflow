# Security Policy

## Supported versions

Security fixes are released for the latest minor version of DevFlow.

| Version | Supported |
| ------- | --------- |
| 0.1.x   | ✅        |

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

Instead, report it privately through GitHub's
[private vulnerability reporting](https://github.com/yug0209/devflow/security/advisories/new)
("Report a vulnerability" on the repository's **Security** tab). Include:

- a description of the issue and its impact,
- steps to reproduce or a proof of concept,
- the DevFlow version and your platform.

You can expect an acknowledgement within a few days. We'll keep you updated on the fix
and credit you in the release notes unless you prefer otherwise.

## A note on tasks and hooks

`devflow run` and the git hooks it installs execute the shell commands written in
`devflow.toml` — just like `make` or npm scripts. Review the configuration of any
project you clone before running its tasks or installing its hooks.

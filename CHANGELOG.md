# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
New entries are generated with `devflow bump <part> --changelog`.

## [0.1.0] - 2026-11-30

### Features

- `devflow init` — detect Python, Node.js, Go, and Rust projects and write a starter `devflow.toml`.
- `devflow run` / `devflow tasks` — dependency-aware task runner with env vars, working
  directories, dry runs, and pass-through arguments.
- `devflow changelog` — Markdown release notes from Conventional Commits with GitHub links.
- `devflow bump` — semantic version bumps across multiple files, including pre-releases and
  automatic level detection, with optional changelog, commit, and tag.
- `devflow hooks` — install, update, inspect, and remove git hooks that run tasks.
- `devflow todo` — TODO/FIXME scanner with text, JSON, and Markdown output and a CI gate.
- `devflow doctor` — verify tools, minimum versions, and environment variables.
- `devflow branches` — list and clean up merged and abandoned branches.
- `devflow template` — 12 built-in templates for `.gitignore`, `LICENSE`, CI, and GitHub
  community files.

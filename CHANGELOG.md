# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project follows
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-05

First public release.

### Added
- Scan source files for Material Symbols icon names (`content` globs, `patterns` regexes,
  `safelist`) and build a subset `woff2` that keeps the font's variable axes.
- Tailwind-style JSON config with `//` and `/* */` comments and trailing commas.
- Bundled Material Symbols Outlined font and codepoints files in `extra/` (Apache-2.0,
  unmodified, with license text).
- Relative path handling: `font` and `codepoints` are located relative to the config file,
  the project root or the script, and are auto-detected (also in `extra/`, `src/`, `font/`,
  `fonts/`, `source/`) when not configured. A leading `/` in a path means "from the base folder".
- `root` config field and `--root` option; `--config` and `--version` options.
- Ligature subtable merge and optional HarfBuzz verification of every icon after the build.
- `+ New icons` / `- Removed icons` report between runs.
- Configuration reference in English and Persian (`docs/`).

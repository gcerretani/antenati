# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `antenati search FOLDER SURNAME...` looks for surnames in the pages of a downloaded register, using AI models that read handwriting: through OpenRouter, the user's own Claude Code or Codex, or Ollama on the same computer (`--with SERVICE[:MODEL]`). Flagged pages are read again by a model that does not know the surnames, and results are divided into confirmed, similar readings and to check. Nothing is sent without confirmation or `--yes`
- `antenati models SERVICE` lists the models a service offers, and `antenati check` tells which services are ready
- `antenati register list|add|complete|relocate|forget` manages the list of the registers on this computer. A moved download is recognised by itself, and results follow a folder that is found again
- The list of registers follows the hierarchy of the portal, archive, collection and place, or only the place; it can be narrowed to what is still to judge, never searched or read in part. On the command line, `register list --archive --place --to-judge --never-searched --partly-read`
- `antenati register search SURNAME...` and **Search here** in the desktop app look for the same surnames in many registers, with one consent and one spending limit. In the app downloads and searches queue up, and only the pages shown before the consent can be sent
- `antenati surnames [SURNAME]` and the screen **Surnames** tell in which registers a surname was found, not seen or never searched for
- `antenati results FOLDER` and `antenati mark FOLDER yes|no|later ID...` show what was found in a register, and the judgement of the user or of an AI agent, kept apart
- `--pages 20-40` downloads a range of pages counted from 1
- `antenati key save|delete` keeps the API key in the credential store of the operating system, only if the user asks; so does the desktop app
- An interrupted search is remembered and can be continued, and results tell which pages were not read yet for each surname
- Pages keep the number they have in the whole register, also after a partial download
- Installers for Windows, macOS, Debian and Ubuntu, and an AppImage for other Linux distributions. They hold the new desktop app and the `antenati` command, and replace the `antenati_gui_*.zip` files; `antenati-gui` is still installed by pip
- A guide in English and Italian, with example prompts for AI agents and legal notes: where the images come from and what the terms of the portal allow
- Two skills for AI agents, `antenati` for the commands and `genealogy-research` for the method, installable as a Claude Code plugin
- `antenati mark --person NAME` tells which people a judgement is about, when a page has more than one with the surname; the desktop app asks it too
- The desktop app has a dark theme, its own guide, a choice of language, and single-key commands that can be turned off
- The desktop app highlights where each surname is written on the page, approximately. It can be turned off, or asked for one page with **Find the name**; on the command line, `--locate` adds `places` to the JSON output
- After a search that confirmed something, the desktop app shows the name cut out of its page and invites to leave a tip: at most once a day, never again if the user prefers, and nothing depends on it
- A quick search, `--quick` or in the desktop app, only flags the pages to look at. Searching again in full reuses its answers
- `antenati-desktop`, a new desktop app in preview (`pip install "antenati[desktop]"`): the registers on this computer, downloads, the surname search, and each result beside the image of its page, to judge from a list or one at a time. The page is served only to its own window, and `antenati-gui` is unchanged
- Pillow is now a runtime dependency
- The desktop app and the command line check GitHub for a newer release in the background and show an unobtrusive notice with a link to it; **File > Check for updates** in the desktop app runs the same check on demand. The command line skips the check outside an interactive terminal and with `--format json`. Nothing is downloaded or installed automatically, and `ANTENATI_NO_UPDATE_CHECK=1` disables the automatic check

### Changed
- With `--format json`, errors are also reported as JSON on stdout, and the output is indented only in a terminal

## [7.2] - 2026-12-23

### Changed
- The macOS standalone executable is now built on macOS 15 (Apple Silicon) and named `antenati_gui_macos-15.zip`, because GitHub Actions retired its macOS 14 runners (#100)

### Fixed
- Images that the portal returns empty or truncated behind an HTTP 200 are now retried automatically, up to 8 attempts with increasing delays, and reported as truncated by the server if they never complete (#100)

### Security
- Updated pinned GitHub Actions (`actions/setup-python`, `actions/upload-artifact`, `actions/download-artifact`, `pypa/gh-action-pypi-publish`) and dev/build tooling (`mypy`, `pytest`, `ruff`, `cyclonedx-bom`) to their latest supported releases (#94, #98, #99)

## [7.1] - 2026-09-28

### Added
- PyPI trove classifiers for genealogy/history topics and general utilities, to improve discoverability

### Fixed
- Standalone GUI executables no longer crash with `No module named 'text_unidecode'` while generating filenames: `python-slugify` resolves its transliteration backend at runtime via `importlib.import_module()`, which is invisible to PyInstaller's static import analysis, so the fallback module is now bundled explicitly (#90)

### Security
- Updated pinned GitHub Actions (`actions/checkout`, `actions/setup-python`) and dev/build tooling (`mypy`, `pytest`, `responses`, `ruff`) to their latest supported releases (#83, #89)

## [7.0] - 2026-09-25

### Added
- Verified resume support that reuses existing files only when provenance, requested resolution, byte size and SHA-256 still match (#59)
- Structured `DownloadReport` shared by CLI and GUI, with expected, attempted, completed, skipped, failed and cancelled state (#60)
- Persistent `.antenati-manifest.json` and `.antenati-index.json` provenance with per-image canvas/source mapping, requested size, byte size, SHA-256 and timestamp (#61)
- Explicit output selection and `ask`, `error`, `overwrite`, `skip` and `resume` existing-output policies in CLI and GUI; `ask` is the shared interactive default and recommends verified resume (#62)
- CLI `--dry-run` preview of the exact planned pages, filenames and image URLs without image writes (#63)
- Shared CLI/GUI configuration model, including worker-count and descriptive-filename controls in the GUI (#64)
- Resource ceilings for metadata, image size, canvas count, total bytes and bounded in-flight work (#50)
- Explicit Antenati HTTPS trust chain: public portal input validation plus public-network validation for discovered manifest/image backends and every redirect, without hardcoding current internal CDN hostnames (#48)
- Optional `strict=True` programmatic download mode that raises `DownloadFailedError` while retaining the structured report on the exception (#75)
- Modern Typer/Rich command-line interface with a TTY-only guided wizard, cleaned metadata cards, loading status, structured progress/report panels and focused debug diagnostics (#79)
- Versioned machine-readable `--format json` output for both downloads and dry-run plans, with stdout kept free of Rich/progress rendering (#79)
- GUI and CLI interface localised in English, Italian, French and Spanish, following the system language, with an `ANTENATI_LANG` override; option names, policy keywords, JSON output and core error messages stay in English
- Explicit **Maximum size** checkbox in the GUI instead of the implicit `0` size value
- GUI register preview: leaving the URL field (or pressing Enter) loads the register metadata in the background and shows the same card as the CLI (title, type, dates, archive, clickable links, page count) in a fixed-size side panel that never resizes the window, fills in the register folder name before downloading, and reports invalid URLs inline
- Ko-fi support link with a ♥ in the GUI (button and File menu), in the CLI wizard banner and in `--help`; the CLI falls back to ASCII (`<3`, `OK`, `--`) for ♥/✓/■ on consoles whose encoding cannot represent them (e.g. cp1252), instead of crashing
- `antenati-gui --version` / `python -m antenati.gui --version` print the version and exit without opening a window, enabling headless smoke tests of the packaged executable (#57)

### Changed
- **Breaking:** `Downloader.run()` no longer raises automatically for partial page failures; it returns `DownloadReport` and callers must inspect `report.successful`/`report.failed`, or opt in to `strict=True` for exception-based handling (#60, #75)
- Split downloader construction, source loading, planning and execution into explicit phases; constructing a `Downloader` no longer performs network I/O (#67)
- Numeric page labels are zero-padded from the complete gallery size so lexicographic filename order matches page order and remains stable across subsets (#73)
- Image bodies are streamed instead of buffered in memory, and queued work is bounded relative to worker count (#50)
- CLI, GUI and programmatic execution now share preflight validation for page ranges, image size and worker count (#52)
- CLI parsing/presentation migrated from argparse, direct Click, `tqdm` and `humanize` to Typer + Rich; `--workers`/`-n` is the worker option while the legacy `--nthreads` alias remains as a deprecated alias for v6 script compatibility; following GNU convention `-v`/`--verbose` now controls logging verbosity (repeat for DEBUG logging and full tracebacks, replacing the separate `--debug` flag) and `-V`/`--version` prints the version; `-h` is also accepted as a `--help` alias (#79)
- README now documents standalone GitHub Release executables as the recommended path for non-Python users, alongside PyPI and source/development installation, and describes the actual single-gallery/register scope and integrity guarantees (#68)
- GUI progress now distinguishes manifest/planning phases with an indeterminate animation before switching to determinate per-page progress (#79)
- The GUI destination model now separates a fixed absolute base directory from the metadata-derived register folder: automatic per-register subfolders never replace the base path, preventing confusing apparent nesting between consecutive downloads; direct-to-folder mode and Open folder remain available (#79)
- GUI status text and register-folder display are width-stable: long destination paths no longer resize the application window between downloads (#79)
- Package description, About box and CLI help now read "Download image galleries from the Portale Antenati"; the copyright year is aligned to 2018 everywhere
- Runtime dependency constraints (`rich`, `python-slugify`, `requests`) now allow currently supported patch/minor releases instead of pinning to a single already-superseded line (#58)

### Security
- Third-party GitHub Actions are pinned to immutable commit SHAs (with the corresponding release tag as a comment) instead of mutable version tags (#58)
- Dependabot keeps GitHub Actions and Python dependencies (runtime, dev and release tooling) up to date with weekly, grouped pull requests (#58)
- CI runs `pip-audit` against runtime and release-tooling dependencies on every push/PR and on a weekly schedule (#58)
- Release builds pin their build/packaging tooling (`build`, `pyinstaller`, `cyclonedx-bom`) to exact versions and attach a CycloneDX SBOM alongside each PyInstaller executable in GitHub releases (#58)
- Pull requests to `master` require the offline lint/test CI job to pass before merging (#55)
- Release publication now runs the full offline test suite and dependency audit before building, builds the sdist/wheel and the three PyInstaller executables from that single verified commit, and only proceeds to PyPI/GitHub Release publication if everything succeeded; the GitHub release is created as a draft and made public only after PyPI publication succeeds, and a final check fails loudly if the two ever end up out of sync (#56)
- Linux/macOS PyInstaller executables are zipped (preserving the executable permission bit) before upload instead of after download, and each archive is extracted and its `--version` output verified in CI before being published, so the distributed binaries are known to run rather than merely known to exist (#57)

### Fixed
- Reject unsupported media types, HTML/text responses, corrupt image data and MIME/signature mismatches before a final image file is committed (#47)
- Missing or invalid response metadata and malformed selections now fail with controlled domain errors instead of late technical exceptions (#52)
- Existing files are never silently treated as valid by resume/skip semantics without matching provenance and integrity checks (#59, #62)
- Restored interactive handling of non-empty output directories through the explicit `ask` policy instead of failing by default (#62)
- Verified resume/skip now reconciles an already-verified file to the filename produced by the current naming mode, without silently overwriting an unrelated target (#76)
- Portal metadata rendered by the CLI no longer exposes raw HTML anchor tags.
- Atomic file promotion retries transient Windows access-denied/sharing locks before reporting a real write failure.

### Testing
- Expanded offline regression coverage for cancellation side effects, filename collisions and padding, atomic/integrity guarantees, report/file consistency, provenance, verified resume, output policies, resource limits and shared configuration (#66)
- Added offline CLI/GUI acceptance coverage for the TTY wizard, JSON-only stdout, dry-run plans, concise/debug error modes, Windows atomic-replace retries, GUI loading phases, destination handling and width-stable status rendering across Linux, macOS and Windows (#79)

## [6.2] - 2026-09-06

### Fixed
- Prevent silent overwrites when multiple canvases normalize to same default filename; later collisions now receive deterministic suffixes
- Add bounded HTTP connect/read timeouts and ensure a cancellation already requested before `run()` performs no image requests
- Write downloads through temporary files and atomically replace the destination only after a complete write, preserving existing good files on write failures and avoiding symlink-following writes
- Fix a Tk GUI race where the terminal `Done`/`Failed`/`Cancelled` event could remain unprocessed after the worker exited
- Parse Antenati archive IDs and `manifestId` assignments structurally, including URLs with explicit ports
- Rewrite the IIIF size component structurally so valid source forms such as `max` are handled correctly
- Make the scheduled live-download canary report failures at workflow-run level instead of appearing green
- Preserve executable permissions in packaged macOS/Linux release archives

### Added
- Regression tests for duplicate canvas labels, preset cancellation, archive URLs with explicit ports, `manifestId` binding, and IIIF `max` size rewriting

## [6.1] - 2026-06-12

### Added
- Automated GitHub release creation in CI/CD pipeline: the release workflow now packages the PyInstaller binaries as zip assets and publishes the GitHub release automatically on tag push

### Changed
- Relicensed from MIT to GPL-3.0-or-later; all source files carry SPDX-FileCopyrightText / SPDX-License-Identifier headers
- Rewrote README for PyPI-first presentation: `pip install antenati` as the primary installation method, highlights section, CLI options table, fixed screenshot URL for PyPI rendering
- Removed `PRINCIPIANTI.md` (superseded by the updated README)

## [6.0] - 2026-06-11

### Added
- Comprehensive test suite (15+ test modules) covering IIIF parsing, HTTP handling, download orchestration, filesystem operations, and end-to-end flows with mocked HTTP
- Typed exception hierarchy (`ManifestError`, `WafChallengeError`, `ThreadError`) replacing generic `RuntimeError`
- `--verbose` / `-vv` flags to control log verbosity (WARNING → INFO → DEBUG)
- Automatic exponential backoff retry policy for transient 5xx and rate-limit (429) responses

### Changed
- Dropped Intel macOS (macOS 13) binary artifacts: GitHub Actions no longer provides Intel macOS runners; only Apple Silicon (macOS 14, arm64) is now built
- Refactored monolithic `antenati.py` into a modular package structure under `src/antenati/`:
  - `downloader.py`: core `Downloader` class with thread-pool orchestration
  - `iiif.py`: pure IIIF manifest parsing helpers (no I/O, offline-testable)
  - `http.py`: HTTP session building and request handling
  - `errors.py`: typed exception hierarchy
  - `cli.py`: CLI entry point with logging configuration
- CI/CD pipeline updated with linting (ruff), type checking (mypy), and offline test runs

## [5.0] - 2025-11-01

### Added
- Restored support for full/resolution image size downloads

### Changed
- Default requested size is now `0` (maximum available size) instead of 1000 pixels; use `--size N` to limit size

### Fixed
- Graceful handling of server denials (403 or WAF challenge)

## [4.0] - 2025-07-27

### Changed
- Updated implementation to comply with recent SAN server filter requirements:
  - Full-resolution downloads are no longer supported; this may be revisited in future releases
  - Users must now specify the maximum image size using the `-s/--size` option (default: 1000 px); requests for larger images will result in a 403 error
  - Download logic now detects AWS WAF challenges and provides a clear error message, replacing the previous generic 202 error; no workaround is currently available
  - Reduced default number of threads and connections to minimize server load
  - Updated the user agent string to a modern value
- Replaced the use of the `urllib3` Python module with the more flexible `requests` library
- Removed the `-c/--nconn` parameter; connection management now relies on the defaults provided by the `requests` library

## [3.2] - 2025-07-14

### Fixed
- Access to IIIF manifest with proper HTTP headers to address recent changes in SAN server filters that broke v3.1

### Changed
- Download size now reported in binary format (MiB rather than MB)
- Update Python dependencies

## [3.1] - 2025-02-08

### Added
- Pyinstaller artifacts now built with Python 3.12
- Support for multiple platforms:
  - Ubuntu 22.04 (x86_64)
  - macOS 13 (Intel)
  - macOS 14 (arm64)
  - Windows 2022

### Changed
- Minimum Python version moved to 3.9
- Improved README documentation

## [3.0] - 2024-10-14

### Added
- New GUI available with `antenati_gui.py`
- GUI standalone executables generated by pyinstaller
- Support for Windows, macOS and Linux standalone executables

## [2.5] - 2023-01-22

### Fixed
- Support for new URL [antenati.cultura.gov.it](https://antenati.cultura.gov.it/)

## [2.4] - 2022-12-28

### Added
- Possibility to set range of pages to download using `-f` and `-l` options
- Type hints throughout the codebase

### Fixed
- Removed usage of deprecated `cgi.parse_header`

## [2.3] - 2022-05-21

### Added
- HTTP headers to get around SAN server filters

## [2.2] - 2022-02-16

### Changed
- Several minor improvements

## [2.1] - 2021-11-20

### Changed
- Code restyle with argument parsing to specify number of threads and number of connections

## [2.0] - 2021-11-19

### Added
- Support for new Portale Antenati (Fall 2021)

## [1.1] - 2019-10-12

### Changed
- Upgraded to Python 3 using 2to3 tool

## [1.0] - 2019-04-14

### Added
- First stable release

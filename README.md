# antenati

[![PyPI version](https://img.shields.io/pypi/v/antenati)](https://pypi.org/project/antenati/)
[![Python versions](https://img.shields.io/pypi/pyversions/antenati)](https://pypi.org/project/antenati/)
[![License: GPL-3.0-or-later](https://img.shields.io/pypi/l/antenati)](https://github.com/gcerretani/antenati/blob/master/LICENSE)
[![CI](https://github.com/gcerretani/antenati/actions/workflows/ci.yml/badge.svg)](https://github.com/gcerretani/antenati/actions/workflows/ci.yml)
[![ko-fi](https://img.shields.io/badge/support-ko--fi-ff5e5b)](https://ko-fi.com/gcerretani)

`antenati` downloads the digitised pages of a register from the Italian [Portale Antenati](https://antenati.cultura.gov.it/) — the state civil/parish record archive — as a folder of image files on your computer.

Point it at the URL of a register you found on the portal, and it downloads that register: full resolution or a smaller size, with a desktop app or a command line. Then it finds your surnames in the handwritten pages. It covers the registers you choose, one at a time: it never searches the portal, crawls an archive, or mirrors search results.

**Guide:** [English](https://gcerretani.github.io/antenati/en/) · [Italiano](https://gcerretani.github.io/antenati/it/)

![A register open in the app: the results on the left, the page with the surname highlighted on the right](https://raw.githubusercontent.com/gcerretani/antenati/master/docs/en/images/register.png)

## Install

### 1. Installer — recommended for most users

Open the project's [GitHub Releases](https://github.com/gcerretani/antenati/releases), choose the latest release and download the file for your operating system from **Assets**. It installs the desktop app and the `antenati` command, and does not need Python:

- **Windows 10 and 11** — `Antenati-…-windows-x64-setup.exe`. No administrator password is needed.
- **macOS 13 or later, Apple Silicon** — `Antenati-…-macos-arm64.dmg`: drag Antenati to Applications.
- **Debian, Ubuntu, Mint** — `antenati_…_amd64.deb`; **other Linux distributions** — `Antenati-…-linux-x86_64.AppImage`.

The files are not signed yet, so Windows and macOS ask for a confirmation the first time: see [the guide](https://gcerretani.github.io/antenati/en/install/).

The app tells you when a newer release is available: download it and install it over the old one: registers and results stay. The check contacts GitHub at startup; set the environment variable `ANTENATI_NO_UPDATE_CHECK=1` to disable it.

### 2. Install from PyPI — recommended for Python/command-line users

Python **3.10 or newer** is required:

```text
pip install antenati
```

This installs both:

- `antenati` — command-line interface;
- `antenati-gui` — Tk desktop interface.
- `antenati-desktop` — new desktop app, in preview: your registers, the surname search and the page images in one window. It needs `pip install "antenati[desktop]"` and, on macOS, Safari 16 or later.

To upgrade an existing PyPI installation:

```text
pip install --upgrade antenati
```

In an interactive terminal, `antenati` tells you when a newer release is available. The check runs in the background and never delays a download; `ANTENATI_NO_UPDATE_CHECK=1` disables it here too.

### 3. Run/install from the source repository — for developers

Clone the repository and install it in a virtual environment. For an editable development installation:

```text
git clone https://github.com/gcerretani/antenati.git
cd antenati
python -m venv .venv
pip install -e ".[dev]"
```

Activate the virtual environment using the command appropriate for your operating system, then run `antenati` or `antenati-gui`. This method is intended for development and testing; normal users should prefer an installer or PyPI.

Pull requests to `master` require the **CI passed** check (offline lint and test matrix) before they can be merged. The live-download canary and dependency security scan run on every push too, but are informational and don't block merging.

## Quick start

### 1. Find the register on the portal

Browse or search [antenati.cultura.gov.it](https://antenati.cultura.gov.it/) for the register you need, open its gallery, and copy the URL from your browser's address bar. It looks like this:

```text
https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x
```

(A direct IIIF manifest URL, such as one under `dam-antenati.cultura.gov.it/.../manifest`, also works and can be handy if the gallery page itself is unreachable — see [TROUBLESHOOTING.md](https://github.com/gcerretani/antenati/blob/master/TROUBLESHOOTING.md).)

### 2. Download it

- **Desktop app** — paste the URL into **Gallery or manifest URL** and click **Download**.
- **Command line**:

  ```text
  antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x
  ```

  Running `antenati` with no URL in an interactive terminal starts a guided wizard instead.

### 3. What you get

A folder named after the register's own portal metadata, containing one image per page plus two hidden files used to verify and resume the download:

```text
archivio-di-stato-di-lucca-stato-civile-napoleonico-viareggio-1807-matrimoni-19944535/
├── pag-001.jpg
├── pag-002.jpg
├── ...
├── .antenati-manifest.json
└── .antenati-index.json
```

By default the folder is created in the current directory; use `-o`/`--output` (or the GUI's **Save in**) to choose an exact destination. See "Output files and resume" below for what the two hidden files are for.

## Everyday use

| I want to... | Do this |
|---|---|
| Download only some pages | `--pages 20-40` — counted from 1 |
| Save time/disk with smaller images | `-s 2000` — longest side in pixels; `0` requests full resolution |
| Resume an interrupted download | `--existing resume` |
| See what would be downloaded before committing | `--dry-run` |
| Drive it from another program or script | `--format json` |

## Options

| Option | Description |
|---|---|
| `-s`, `--size N` | Maximum image size in pixels; `0` requests full resolution. |
| `-n`, `--workers N` | Maximum number of image workers. Deprecated `--nthreads` alias kept for v6 script compatibility. |
| `--pages RANGE` | One range of pages counted from 1, such as `20-40`, `20` or `20-`. |
| `-f`, `--first N` | Zero-based index of the first page to include. |
| `-l`, `--last N` | Zero-based exclusive end index. |
| `-d`, `--descriptive-names` | Include archive/image identifiers in filenames. |
| `-o`, `--output PATH` | Exact output directory. |
| `--existing {ask,error,overwrite,skip,resume}` | Policy when the output already exists. Default: `ask`. |
| `--dry-run` | Resolve the source and print the planned pages/filenames without downloading image bodies or creating the output directory. |
| `--format {text,json}` | Human-readable Rich output (default) or stable machine-readable JSON. |
| `-v`, `--verbose` | Increase logging verbosity; repeat (`-vv`) for DEBUG logging, full tracebacks and a linear diagnostic log instead of the animated UI. |
| `-V`, `--version` | Print the version and exit. |

Run `antenati -h` for the authoritative option list.

### If the destination already contains files

| Policy | Behavior |
|---|---|
| `ask` (default) | Interactively asks what to do; the recommended answer is `resume`. |
| `resume` | Verifies existing files and redownloads only missing, stale or corrupt pages. |
| `skip` | Reuses only verified files; refuses to overwrite an unverified file already at a planned path. |
| `overwrite` | Downloads again and replaces every planned file. |
| `error` | Refuses to proceed if the destination is non-empty. |

`ask` needs an interactive terminal, so scripts and `--format json` runs must select an explicit policy such as `resume` or `error`.

### Scripting

Use `--format json` for a stable, versioned JSON result on stdout; logging and diagnostics stay on stderr. Failures are reported on stdout too, as `{"error": {"code", "message", "hint"}}`:

```text
antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x --existing resume --format json
```

`--dry-run --format json` returns the planned filenames, canvas IDs and IIIF source URLs instead of downloading anything.

## Search surnames

`antenati search` looks for surnames in the pages you downloaded, using AI models that read old handwriting:

```text
antenati search ./viareggio-1836 Rossi "De Luca"
antenati search ./viareggio-1836 Rossi --with claude --pages 18,40-45 -o results.csv
```

**Step-by-step guide:** [English](https://gcerretani.github.io/antenati/en/) · [Italiano](https://gcerretani.github.io/antenati/it/)

Before sending anything it shows how many pages will leave your computer, who receives them and what it may cost, then asks for confirmation. Add `--dry-run` to see only that.

| `--with` | Needs | Cost |
|---|---|---|
| `openrouter` (default) | An [OpenRouter](https://openrouter.ai/) API key, in `OPENROUTER_API_KEY` or saved with `antenati key save`, or typed when asked | Per page, up to `--max-cost` (0.50 USD unless changed) |
| `claude` | Claude Code installed and signed in | Quota of your subscription |
| `codex` | Codex installed and signed in | Quota of your subscription |
| `ollama:MODEL` | [Ollama](https://ollama.com/) with a model that reads images | Free, on your computer |

With a subscription, the search pauses when 85% of the quota of any time window is used, and goes on by itself when the window is renewed; `ANTENATI_QUOTA_MAX=0.5` lowers the threshold to 50%.

To choose the model, write it after a colon, as in `--with codex:gpt-6.2-sol`; `antenati models codex` lists those available.

Every page flagged by the first look is read again by a model that is not told which surnames you want. The results are divided into:

- **Confirmed** — the second reading found the surname, in the same or an equivalent spelling (`Rofsi` for `Rossi`).
- **Similar readings** — it found a surname one letter away: a misreading, or another family.
- **To check by eye** — only the first look saw it.

Models make mistakes: always check the image, and do not take a surname that was not found as proof that it is absent. Pages that could not be read are listed separately.

Results are kept on your computer: `antenati register list` shows your registers, `antenati results FOLDER` shows again what was found, `antenati mark FOLDER yes ID` writes down that a result is the right person, and `antenati check` tells which services are ready. For AI agents there are two skills, one for the commands and one for the method of a genealogical research; in Claude Code install them with:

```text
/plugin install antenati --marketplace gcerretani/antenati
```

The guide has [workflows and example prompts](https://gcerretani.github.io/antenati/en/agents/).

Press Ctrl+C to stop. The same command later continues from there, because answers already received are kept on your computer and not paid for again. The exit code is `0` if every page was read, `1` if some were not, `130` if you stopped it. Scripts need `--yes`, and can use `--format json`. See [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md) for where images, keys and answers go.

## Classic desktop app

The installers contain the new app, described in the [guide](https://gcerretani.github.io/antenati/en/app/). The previous one, only for downloading, comes with `pip install antenati`:

```text
antenati-gui
```

![GUI Screenshot](https://raw.githubusercontent.com/gcerretani/antenati/master/docs/gui_screenshot.png)

Paste a gallery or manifest URL. When you leave the field (or press Enter), the **Register** panel on the right shows the register's metadata and page count, so you can check it is the right one before downloading. Then set:

- **Size (px)** / **Maximum size** — keep **Maximum size** checked (the default) for full resolution, or clear it to choose a pixel size.
- **First page** / **Last page** — zero-based; **Last page** is excluded.
- **Workers** — concurrent image downloads.
- **Filenames** — include archive/image IDs.
- **Existing files** — `ask`, `error`, `overwrite`, `skip` or `resume`.

The **Destination** panel keeps a fixed **Save in** base folder. With **Create a separate folder for each register** enabled (the default), each register gets its own metadata-derived subfolder without the base path ever changing, so consecutive downloads land side by side instead of nesting into each other. Use **Change…** to pick another base folder, or clear the checkbox to save directly into the selected folder.

The desktop app runs the same download engine, validation and reporting as the command line, except for the `--dry-run` preview, which is CLI-only for now.

## Language

The desktop app and the command line follow your system language: English, Italian, French or Spanish, with English for any other language. To force a language, set `ANTENATI_LANG` (for example `ANTENATI_LANG=it`). Option names, policy keywords such as `resume`, `--format json` output and technical error messages always stay in English.

## Output files and resume

The output folder name is derived from the register's own portal metadata (archival context, title, typology) plus its archive ID, so it stays meaningful and unique across registers.

Image filenames follow the register's own page labels, zero-padded to the size of the full register (`pag-001.jpg`, `pag-002.jpg`, ...), so a partial download uses the same names as a full one. Add `-d`/`--descriptive-names` to also include the archive and image IDs, for example `pag-001+an_ua19944535+5gGAbBp.jpg`.

Two hidden files travel alongside the images:

- `.antenati-manifest.json` — the IIIF manifest for this register, as fetched.
- `.antenati-index.json` — one entry per downloaded image, with its source URL, requested size, byte size and SHA-256.

These are what make `resume`/`skip` reliable: a file is reused only when the manifest, the requested size, and the on-disk byte size and hash all still match; anything stale, mismatched or corrupt is redownloaded instead of silently accepted. See [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md) for what these checks do and don't guarantee.

## Using antenati from Python

`antenati` can also be used as a library:

```python
from antenati import Downloader, ProgressBar

downloader = Downloader(url, first=0, last=None)
progress = ProgressBar(set_total=lambda total: None, update=lambda: None)
report = downloader.run(n_workers=2, size=0, progress=progress)
if not report.successful:
    for failure in report.failed:
        print(f'{failure.label}: {failure.reason}')
```

Pass `strict=True` to `run()` to raise `DownloadFailedError` on any failure instead of returning a partial report; the full report remains available as `exc.report`.

## Troubleshooting

Getting a WAF/HTTP 403 error on the gallery page, an "incomplete" download, or a resource-limit message? See [TROUBLESHOOTING.md](https://github.com/gcerretani/antenati/blob/master/TROUBLESHOOTING.md).

## Disclaimer

`antenati` is an independent, unofficial tool. It is not affiliated with, endorsed by, or sponsored by the Direzione Generale Archivi, the Ministero della Cultura, or the Portale Antenati.

The program runs on your computer: images come directly from the portal, at your request. They do not pass through any server of this project, which does not receive, keep or redistribute them. If you search for surnames with an external service, pages are sent to that service only after you confirm.

Finding a register still requires browsing the portal yourself, exactly as when viewing it in a web browser: the tool takes the URL of a register you already located and downloads its pages, it does not search, index or crawl the portal. Downloaded images remain subject to the Portale Antenati's own [terms of use](https://antenati.cultura.gov.it/note-legali/), including their personal/non-commercial use restriction and the prohibition on republishing or mirroring them elsewhere; using this tool does not change or waive those terms, and users remain solely responsible for complying with them.

## License

Released under the [GNU General Public License v3 or later](https://www.gnu.org/licenses/gpl-3.0.html).

See the [changelog](https://github.com/gcerretani/antenati/blob/master/CHANGELOG.md) for release history, [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md) for the network trust model and how to report a vulnerability, and the [issue tracker](https://github.com/gcerretani/antenati/issues) for known limitations and planned work.

## Support

If `antenati` saved you time, consider [supporting it on Ko-fi](https://ko-fi.com/gcerretani).

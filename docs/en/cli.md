---
description: "Command line reference of Antenati: download registers of the Portale Antenati, search surnames, export JSON and CSV."
---

# Command line

The `antenati` command does the same things as the app. It is meant for the terminal, for scripts and for [AI agents](agents.md).

## Download

```bash
antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x -o viareggio-1807
antenati URL --pages 20-40
antenati URL --existing resume
antenati URL --dry-run
```

`--pages` chooses the pages, counted from 1. `--existing resume` goes on with an interrupted download. `--dry-run` shows what would be downloaded. All the options are in `antenati --help`.

## Search options

| Option | Effect | Default |
|---|---|---|
| `--with SERVICE[:MODEL]` | who reads the pages | `openrouter` |
| `--pages 18,40-45` | only these pages, counted from 1 | all |
| `--quick` | flag the pages without reading them again | full search |
| `--locate` | find where the surname is written; not with `--quick` | |
| `--max-cost USD` | spending limit; pointless with subscriptions and Ollama, and it does not work if Codex uses an API key | 0.50 |
| `--key-env NAME` | environment variable with the key | the service's own |
| `-o`, `--output FILE` | save to `.csv` or `.json` | screen only |
| `--dry-run` | show pages, recipient and cost without sending | |
| `-y`, `--yes` | do not ask for confirmation | |
| `-n`, `--workers N` | pages read at the same time | 4 |
| `--no-wait` | stop, instead of waiting, when the subscription quota is almost used up | wait |
| `--format json` | result for other programs | text |
| `--progress` | with `--format json`, report each page on stderr | |

The CSV has one row for each person found, so a record may take more than one. Pages that were not read have a `not_read` row.

## Use it from a script or an assistant

```text
antenati search viareggio-1807 Puccinelli --with claude --yes --format json
```

Every command takes `--format json`, for errors too. For Claude Code, Codex and other assistants there is a [ready-made skill](https://github.com/gcerretani/antenati/blob/master/skills/antenati/SKILL.md): their judgements, saved with `mark --by agent`, stay separate from yours.

`--yes` skips the confirmation, but the spending limit still applies. The exit code is `0` if every page was read, even with no results; `1` if some were not or there was an error; `2` if the command is written wrongly; `130` if you stopped it.

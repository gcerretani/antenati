# Search surnames in a register

[Versione italiana](ricerca.md)

`antenati search` looks for one or more surnames in the pages of a register you have already downloaded, using AI models that can read old handwriting. It tells you **which pages to look at**: the final reading is yours.

For now the search runs from the command line. You need `antenati` [installed from PyPI](https://github.com/gcerretani/antenati#2-install-from-pypi--recommended-for-pythoncommand-line-users).

## In short

```text
antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x -o viareggio-1807
antenati search viareggio-1807 Puccinelli Convalle --dry-run
antenati search viareggio-1807 Puccinelli Convalle -o results.csv
```

1. The first command downloads the register.
2. The second shows how many pages would be sent, to whom and at what cost. It sends nothing.
3. The third asks for confirmation, searches and saves the results.

It also works on a folder of your own photos or scans: JPEG, PNG, TIFF or WebP, read in name order. Quote surnames that contain a space: `"De Luca"`.

## Choose who reads the pages

Choose with `--with`.

| | What you need | Cost | Where the images go |
|---|---|---|---|
| `openrouter` (default) | an API key with some credit | pay per use | OpenRouter and the companies running the models |
| `claude` | Claude Code and a subscription | subscription quota | Anthropic |
| `codex` | Codex and a ChatGPT subscription | subscription quota | OpenAI |
| `ollama:MODEL` | a suitable computer | none | they stay on your computer |

If you already have one of the two subscriptions, start there. Otherwise use OpenRouter. Choose Ollama if the images must not leave your computer.

### OpenRouter

1. Create an account on [openrouter.ai](https://openrouter.ai/) and add a few dollars of credit.
2. Create a key on the [keys page](https://openrouter.ai/settings/keys).
3. Run the search. You are asked for the key, which is neither shown nor saved.

To avoid typing it every time, save it in the safe place where the system keeps passwords (Windows Credential Manager, macOS Keychain, Secret Service on Linux):

```text
antenati key save
antenati key delete
```

Or put it in the environment variable `OPENROUTER_API_KEY`, which comes first. Set this way, it lasts until you close the terminal:

```text
$env:OPENROUTER_API_KEY = "your-key"     (Windows, PowerShell)
export OPENROUTER_API_KEY="your-key"     (macOS and Linux)
```

If you keep it in another variable, name it with `--key-env NAME`. Do not share the key: whoever has it can spend your credit.

### Claude

[Install Claude Code](https://code.claude.com/docs/en/setup), run `claude` once to sign in, then:

```text
antenati search viareggio-1807 Puccinelli --with claude
```

### Codex

[Install Codex](https://developers.openai.com/codex/cli), sign in with `codex login`, then:

```text
antenati search viareggio-1807 Puccinelli --with codex
```

### Ollama

[Install Ollama](https://ollama.com/download), download a [model that reads images](https://ollama.com/search?c=vision) and give its name:

```text
antenati search viareggio-1807 Puccinelli --with ollama:MODEL
```

No local model has been measured for this use yet: try it first on a few pages you know.

### Change model

`antenati models claude` lists the available models; the same goes for `codex`, `openrouter` and `ollama`. Write the model after a colon, as in `--with codex:gpt-6.2-sol`. Without one, the search uses the combination tried on annotated registers. If you choose another, the command warns you that it was not measured.

## Costs and limits

**With OpenRouter** you pay in two steps: about 1.40 USD per 1000 pages for the first look, plus about 0.01 USD for each flagged page, which is read again. `--locate` adds about 0.002 USD for each flagged page; with `--quick` you pay only for the first look. These are estimates: model prices change. The search stops when it reaches `--max-cost`, 0.50 USD unless you change it. Requests already sent may exceed it slightly.

**With Claude and Codex** there is no price per page. The search pauses when 85% of the quota of a time window is used, and resumes by itself when the window is renewed. `ANTENATI_QUOTA_MAX=0.5` lowers the threshold to 50%. If you configured an API key for those programs, usage is charged there: the command tells you before starting.

**Stopping loses nothing.** Press Ctrl+C and run the same command later: answers already received are not paid for twice.

## Read the results

Each page is first looked at for your surnames. Flagged pages are then transcribed from scratch **without telling the model which surnames you want**, so it cannot see them by suggestion.

| Result | Meaning | What to do |
|---|---|---|
| **Confirmed** | the second reading found the surname, or an equivalent spelling (`Rofsi` for `Rossi`) | open the page and check the record |
| **Similar readings** | it found a surname one letter away | it may be a variant of the time, a misreading or another family |
| **To check by eye** | only the first look saw it | look at the page, especially if the surname is rare |
| **Pages NOT read** | the service did not answer | run the same command again |

Page numbers are those of the whole register, starting from 1: if you downloaded only pages 40-60, the first one is 40. The ID, such as `pag-06:puccinelli`, contains the name of the file to open.

**A record may continue on the next page.** If the date or some names are missing, look at the pages around it too: two results may be the same record.

**A surname that was not found may still be there.** Models skip names and misread them, especially with faded ink or difficult handwriting. If the register matters, try another service, or search for the spouse's surname too.

## Quick or full search

With `--quick` the search stops after the first look: it flags the same pages, but every result stays **to check by eye**, without person, role and date. Use it for a first pass over many registers. If you then run the same command without `--quick`, the first look is not paid for again.

The type of search decides how many steps are made; the model, chosen with `--with`, decides how well it reads.

`--locate` also finds where on the page the surname is written. You do not see it in the terminal: it is for the app, which highlights the names, and for programs that read the JSON (`places`). The position is approximate, and takes about 10 more seconds for each flagged page, up to 40 with Codex.

## Find results again and annotate them

Results stay on your computer, even after you close the terminal:

```text
antenati register list
antenati results viareggio-1807
antenati results viareggio-1807 Puccinelli --unmarked -o to-see.csv
antenati mark viareggio-1807 yes pag-06:puccinelli --note "grandfather of Bernardo"
```

- `register list` shows the registers downloaded or searched, with surnames and number of results.
- `results` brings together all the searches made in the register, even with different services. `--status` chooses the kind: `confirmed`, `similar` or `to_check`.
- `results` also tells which pages are still to be read for each surname, and whether the last search was interrupted.
- `mark` annotates a result: `yes` is the right person, `no` is not, `later` to see again, `clear` removes the mark.

### Manage the list of registers

```text
antenati register add archive-photos
antenati register complete viareggio-1807
antenati register relocate viareggio-1807 D:\archive\viareggio-1807
antenati register forget viareggio-1807
```

- `add` adds a folder of images.
- `complete` downloads the pages missing from a register taken from the portal.
- `relocate` tells where a moved or renamed register is now: results and marks follow it. Registers downloaded with `antenati` usually do not need it, because they are recognised as soon as you use the new folder.
- `forget` takes a register off the list without touching its images. Results and marks come back if you add it again; with `--delete-results` they are deleted for good.

### Many registers together

`register list` also gives archive, collection, place, kind and year, in the same hierarchy as the portal, and can be narrowed down:

```bash
antenati register list --archive Lucca --place Viareggio
antenati register list --to-judge
```

`register search` looks for the same surnames in all the registers of the list, or in those chosen, one after the other. You confirm once, and `--max-cost` is for all of them together. Pages already read are skipped, so the same command continues an interrupted search. If the folder of a register is missing, or its images cannot be read, that register is skipped and listed apart.

```bash
antenati register search Rossi "De Luca" --place Viareggio --with claude --dry-run
antenati register search Rossi "De Luca" --place Viareggio --with claude
```

`surnames` starts from the surname instead: in which registers it was found, in which it was not seen, which were read only in part, and in which it was never searched for.

```bash
antenati surnames
antenati surnames Rossi
```

In the app these are the choice **Group by** and the filters at the top of **My registers**, the buttons **Search here** and **Choose several**, and the screen **Surnames**. Downloads queue up too: while one is running you can add others.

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

## Privacy

- Images are sent only after you confirm, and only to the service shown.
- Before searching recent or private documents, read the terms of that service. For OpenRouter, see also its [privacy settings](https://openrouter.ai/settings/privacy).
- Answers contain transcriptions and stay on your computer, in the `antenati/search` folder under `%LOCALAPPDATA%` (Windows), `~/Library/Application Support` (macOS) or `~/.local/share` (Linux). You can delete it at any time; repeating those searches will cost again.
- Results and annotations are in `antenati/registers`, next to that folder. If you delete it, you lose them.
- Images from the Portale Antenati remain subject to its [terms of use](https://antenati.cultura.gov.it/note-legali/).

Details are in [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md).

## Common problems

| Message or symptom | What to do |
|---|---|
| Not sure a service is ready | `antenati check` says what is missing, without sending pages |
| The API key is missing | save it with `antenati key save`, set `OPENROUTER_API_KEY`, or run the command in an interactive terminal |
| Spending limit reached | run it again with a higher `--max-cost`: it continues from there |
| Search paused because of the quota | wait for the renewal, or press Ctrl+C and resume later |
| Codex starts slowly | the first quota request may take about half a minute |
| Some pages not read | run the same command again; if it still happens, lower `-n` |

For other problems open an [issue](https://github.com/gcerretani/antenati/issues), without including API keys.

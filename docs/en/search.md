---
description: "How to search handwritten Italian civil records for a surname with Antenati, and what confirmed, similar and to check mean."
---

# Search surnames

`antenati` looks for one or more surnames in the pages of a register you have already downloaded, and tells you **which pages to look at**: the final reading is yours. In the app start from **Search for surnames**; here are the equivalent commands.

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

`--locate` also finds where on the page the surname is written. You do not see it in the terminal: it is for the app, which highlights the names, and for programs that read the JSON (`places`). The position is approximate, and takes about 10 more seconds for each flagged page.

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

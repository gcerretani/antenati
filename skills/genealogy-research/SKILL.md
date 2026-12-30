---
name: genealogy-research
description: Carry out genealogical research in Italian civil and parish registers with the `antenati` command, from a question ("who were the parents of…", "find the siblings of…") to a documented answer. Use when the user wants an ancestor traced, a family reconstructed, or many registers searched on their own. For the commands themselves see the `antenati` skill.
---

# Genealogical research with antenati

The aim is an answer that the user can check, not a plausible one. Every statement leads to an image; whatever does not is a hypothesis and is written as such.

## Start

1. Ask what is already known, and how: names, dates, places, documents. One certain act is worth more than a family story.
2. Put it in one question with a clear end: "the parents of Maria Puccinelli, married in Viareggio in 1836".
3. Agree on the limits before anything leaves the computer: which service reads the pages, the most to spend or how much of the subscription, and which registers. Then you can go on by yourself inside those limits, and ask again to go beyond them.
4. Keep a log in the user's folder, `research.md`: question, registers searched, findings, open points. Read it first when you resume.

## Which register

Reason backwards from the act you have. It narrows the next register to a place and a few years.

| From | You learn | Look next at |
|---|---|---|
| Marriage | ages, parents, birthplaces, sometimes the parents' death | births: year of marriage minus age, two years on each side |
| Birth | parents, their age and trade | the parents' marriage: from the first child backwards, usually within ten years |
| Death | age, spouse, parents; often imprecise | the birth, with a margin of five years or more |
| Census | the whole household, ages | births of everyone; the family ten years before |

- Marriage attachments (*allegati*, *processetti*) hold copies of the birth and death acts of the couple and their parents: where they exist, one of them saves several searches.
- Civil records begin with Napoleon, about 1806-1815, and in most places start again between 1861 and 1866; Tuscany and the South also have records in between. Before and beside them there are parish registers, seldom on the portal.
- Annual indexes at the end of a register are quick to read: search those pages first (`--pages`).

`antenati` does not search the portal, and you must not crawl it. Tell the user exactly what to look for (archive, town, kind of act, years); they open the register in the browser and give you its address. Download one register at a time, and stop at a 403 or 429.

## Search

1. Before each search look at what was already read: `antenati surnames SURNAME --format json`.
2. Search the family by more than one surname: the wife kept her own, and an act with both surnames is almost certainly the right family.
3. Expect variants: double letters, `j`/`i`, long s (`Rofsi`), `De Luca`/`Deluca`, surnames given to foundlings. The search accepts one letter of difference by itself; ask separately for the rest.
4. Many registers: a `--quick` pass on all of them, then the full search on those that answered.

## Judge

Open each image and read the act yourself. A surname is not a person. Compare at least three independent things: name, father's name, spouse, age, trade, address, witnesses.

| Level | When |
|---|---|
| Proven | the act names the person with details that match other acts |
| Probable | nothing contradicts it, but one link is missing |
| Possible | same name and place only |

- Ages in deaths and marriages are often off by some years; fathers' names seldom are.
- Children were often given the name of a dead sibling: check for a death before choosing the first birth found.
- Two people with the same name in a town are common: look for the act that separates them.
- "Not found" means "not seen by this reader in these pages". Say which pages, and try another service or surname before concluding anything.
- If two acts disagree, report both.

Record it: `antenati mark FOLDER yes|no|later ID --by agent --note "why" --format json`.

## Report

For each statement: what, level, register, page, link (`url`), and the words of the act that prove it, copied as they are written with `[...]` for what cannot be read. Then what is missing and the next register to find. Close with the credit line described in the `antenati` skill. Do not fill gaps with what is usual.

Acts of the last hundred years may concern living people: do not search or share them unless the user asks and has the right to.

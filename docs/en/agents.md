---
description: "Genealogical research in Italian civil records with Claude Code, Codex or another AI agent: skills, example prompts, costs and limits."
---

# Research with an AI agent

An agent such as Claude Code or Codex can use `antenati` by itself: it downloads the registers you point at, searches for surnames, opens the images, compares the acts and gives you a report with its sources. You set the question and the limits.

## Getting ready

1. [Install Antenati](install.md) with the command for the terminal, and check that `antenati check` says at least one service is ready.
2. Install the skills. There are two: `antenati` teaches the commands, `genealogy-research` the method.

    === "Claude Code"

        ```text
        /plugin marketplace add gcerretani/antenati
        /plugin install antenati@antenati
        ```

    === "Codex and other agents"

        Copy the two folders inside [`skills`](https://github.com/gcerretani/antenati/tree/master/skills) to the `.agents/skills` folder of the project, or to the one in your home folder.

3. Open the agent in a folder made for the research, such as `puccinelli-family`: registers and notes will stay there.

## What it can do, and what it cannot

| The agent | You |
|---|---|
| says which register is needed: archive, town, kind of act, years | find it on the portal and give the address |
| downloads it, searches, goes on after an interruption | decide who reads the pages and how much to spend |
| reads the acts and compares them | have the last word on the people |
| records its judgement with the reason | correct it: your judgements stay apart from its own |

`antenati` does not search the portal, and an agent must not crawl it.

## Example prompts

Change the names to yours. They work best with a single question, the facts you are sure of, and a limit.

### Find an act

```text
In the register https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x
look for the marriage between somebody named Puccinelli and somebody named Convalle.
Use my Claude subscription. First tell me how many pages you would send.
When you find it, open the image and transcribe the act, with [...] for what you cannot read.
```

### Go back one generation

```text
This is the marriage act of my great-great-grandparents: folder viareggio-1836, page 42.
Read it, work out ages, parents and birthplaces, and tell me which registers I need
to find the two births: archive, town and years. I will look for them on the portal and
give you the addresses, then you go on. No more than 100 pages a register without asking.
```

### Reconstruct a family

```text
In the birth registers of Viareggio I have already downloaded, find all the children of
Giuseppe Puccinelli and Maria Convalle. Search for both surnames: I want the acts where
both appear. Make a table with name, date, page, link and how sure you are, and point out
the years that are missing.
```

### Check the doubtful results

```text
Use "antenati results" to see the results of viareggio-1807 that nobody has judged.
For each one open the image, read the act and record your judgement with the reason.
Do not send any more pages. At the end show me only those you are in doubt about.
```

### A long search, without you

```text
Search for Puccinelli and Convalle in all my registers of the province of Lucca.
Make a quick pass first, then the full search only where it is worth it.
Use Codex and stop if the quota is about to run out: go on when it is renewed.
Keep research.md up to date. Tomorrow morning I want to read what you found,
what you ruled out and why, and what is missing.
```

### Put a conclusion to the test

```text
I think that the Giovanni Puccinelli born in 1809 is the one who marries in 1836.
Try to prove me wrong: namesakes, ages that do not fit, a death act.
Tell me what supports it, what contradicts it, and which act would settle the doubt.
```

## Costs and consent

Pages leave your computer only when the agent runs a search. The skills ask it to tell you first the recipient, the number of pages and the cost; to let it work alone, give it a precise limit, as in the examples. With OpenRouter the `--max-cost` ceiling is always on. Besides the searches, the agent uses its own subscription when it opens the images.

Never write an API key in the conversation: save it yourself with `antenati key save`.

## Trust, but check

- Open the links: every statement must lead to a page.
- Be wary of answers without doubts: a good report tells what is proven, what is probable and what is only possible.
- "Not found" means not seen in those pages, not that the person is not there.

## For those who write programs

Every command takes `--format json` and answers with a single object, errors included. Exit codes and fields are in [Command line](cli.md) and in the [`antenati` skill](https://github.com/gcerretani/antenati/blob/master/skills/antenati/SKILL.md).

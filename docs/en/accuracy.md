---
description: "How accurate is AI surname search in handwritten Italian civil records: method, test on 80 registers from 1808-1905, results for Claude, Codex and OpenRouter, limits."
---

# How the search works, and how accurate it is

*Technical report, December 2026. Giovanni Cerretani, author of Antenati. Not a peer-reviewed paper.*

## Summary

Antenati looks for a surname in handwritten pages in two steps: an artificial intelligence model flags the pages where it seems to see it, then a reader that is **not told which surname is wanted** transcribes them from scratch. Surnames are compared on your computer.

Test on 80 pages from 80 Italian registers of 1808-1905, with 141 surnames cited in an existing family tree:

- **when a surname is confirmed, it is almost always written there:** 97.6% to 100% of the confirmations, depending on the service;
- **not every surname is found:** 70% to 79% are confirmed, and 83% to 88% are flagged in some way. These figures are on the low side, because about 17 of the 141 do not seem to be written on that page;
- **a surname that was not found may still be there.**

On an easier public sample, 57 photos of a marriage register of 1892-1929, [84% to 93%](#on-a-public-sample) are confirmed.

## The problem

Most civil registers are images without an index of names. Transcribing them in full with AI is not enough: surnames are what models get wrong most, because they tend to replace a rare spelling with a more common one. Asking "is Rossi on this page?" finds more, but has the opposite flaw: the model tends to say yes.

A preliminary test on 340 pages of 1808-1854 had 89 matches already known to be false. A second model that was told the surname to verify confirmed 7 of them again. A reader that was not told confirmed 1. Hence the choice of a blind second reading.

## The method

1. **First look.** Each page is sent whole with the list of surnames. The model answers only with those it sees, sure or doubtful. With OpenRouter two inexpensive models look at it, since they miss different names.
2. **Decoy surnames.** With OpenRouter the wanted surnames are mixed with others. Searching for a single surname then gives far fewer useless flags.
3. **Blind reading.** Only the flagged pages are transcribed, act by act: people, roles, dates. The model is not given the wanted surnames. With OpenRouter, if the surname does not come out, the page is read again in three bands.
4. **Comparison on your computer.** Equivalent spellings count as equal: double letters, `j` and `i`, long s (`Rofsi` for `Rossi`), final vowel.
5. **Three outcomes.** *Confirmed* if the blind reading has the surname. *Similar reading* if the difference is small, usually one letter. *To check* if only the first look saw it. No flag is thrown away, and pages that were not read are listed apart.

![With decoy surnames, flagged pages fall from 188 to 71 in four registers](images/decoys.svg)

| Birth register | Flagged without decoys | With decoys | Right pages flagged |
|---|---|---|---|
| 1854 | 39 | 14 | 2 of 2 |
| 1862 | 26 | 7 | 3 of 3 |
| 1890 | 61 | 22 | 2 of 2 |
| 1902 | 62 | 28 | 2 of 2 |

## The test

- **Pages:** 80, one from each of 80 registers of the Portale Antenati, from 1808 to 1905. An earlier test on the same pages guided the choice of the second reader of OpenRouter, so its result may be slightly optimistic.
- **Surnames present:** 141, which the tree cites with a link to that page.
- **Other surnames:** 960 page-surname pairs, up to 12 a page, taken from the same tree. They serve to count wrong confirmations.
- **Check by eye:** the tree does not record witnesses and godparents, so a confirmation that is not cited may be right. The author looked at all 37 different ones on the images: 33 are really written there, 2 are not, 2 cannot be made out.
- **Date and models:** 26 December 2026. `claude`: Sonnet 5.6. `codex`: gpt-6.2-sol. `openrouter`: Gemini 3.1 Flash-Lite and Muse Ember 1.1 for the first look, Gemini 3.8 Flash for the blind reading. The instructions are the same as in Antenati 8.

## Results

### How many surnames it finds

![Outcome of the 141 cited surnames for each service](images/accuracy.svg)

| Service | Confirmed | Similar | To check | Never flagged | Confirmed, 95% interval |
|---|---|---|---|---|---|
| `claude` | 111 (79%) | 5 | 3 | 22 | 71-85% |
| `codex` | 100 (71%) | 6 | 11 | 24 | 63-78% |
| `openrouter` | 98 (70%) | 10 | 16 | 17 | 61-77% |

When the misses of an earlier test were reviewed, about 17 surnames did not seem to be written on the page: wives listed without a surname, acts that continue elsewhere. For 7 of them this is a deduction, not a check on the image. Without them `claude` would confirm about 90% of the surnames.

`openrouter` misses the fewest, but leaves the most to check by eye. The services complement each other: 117 surnames of 141 are confirmed by at least one of the three, 86 by all.

### How far a confirmation can be trusted

| Service | Confirmations | Written on the page | Precision | 95% interval |
|---|---|---|---|---|
| `claude` | 139 | 139 | 100% | 97.3-100% |
| `codex` | 130 | 128 | 98.5% | 94.6-99.6% |
| `openrouter` | 126 | 123 | 97.6% | 93.2-99.2% |

Cases that cannot be made out count as errors. Confirmations of cited surnames are taken as right without a new check.

**In an ordinary register precision may be lower.** Here almost every page has at least one of the wanted surnames. With a rare surname, errors on the pages without it matter more: at most 3 wrong confirmations in about 930 pairs, or 0.3%. In a register of 200 pages that means, on average, less than one wrong confirmation for each surname.

### On whole registers

Five birth registers between 1850 and 1902, 791 pages, a single surname, 11 pages with births of that family. `claude` confirmed them all; an earlier version of the `openrouter` combination, without decoys and without the second reader, 9 of 11. Neither confirmed a wrong birth.

### On a public sample

57 photos of the marriage register 1892-1929 of the parish of Cerasomma (Lucca), published with an index of the spouses by [ItalianParishRecords.org](https://www.italianparishrecords.org/search-by-region/toscana/lucca/cerasomma). They are phone photos of double pages, in a legible hand. On each one the search was for the spouses in the index, 295 in all, and for 12 common Italian surnames that are not in the index, 684 in all. The test was run on 30 December 2026.

| Service | Confirmed | Similar | To check | Never flagged | Confirmed, 95% interval | Absent surnames confirmed |
|---|---|---|---|---|---|---|
| `claude` | 273 (93%) | 10 | 2 | 10 | 89-95% | 0 of 684 |
| `openrouter` | 249 (84%) | 20 | 22 | 4 | 80-88% | 1 of 684 |

- The index has some typos, which count here as surnames not found: these figures are on the low side too.
- The wrong confirmation is a given name taken for a surname: `Bruno`, in a register that writes the surname first.
- Precision on the other surnames cannot be computed, because the index does not list witnesses and parents.
- The same sample had already been used to compare models, so the result may be slightly optimistic.

### Time and cost

A page took 12 seconds on average with `claude` and 27 with `openrouter`, which reads more than one at a time. The test with `openrouter` on the 80 pages cost 0.89 USD at the prices of December 2026, because almost every page had to be read again. From 1 January 2027 the model that reads them again costs twice as much: the same test would cost about 1.70 USD. For an ordinary search see [costs and limits](services.md#costs-and-limits).

## Typical errors

- **Faded ink, crowded tables and rotated pages** are the most common cause of missed names.
- **Close surnames:** one letter of difference may be a variant, a misreading or another family. This is why they are kept apart.
- **Given names that are also surnames,** such as `Bruno`: they may be confirmed by mistake.
- **Long s read as t:** `Bassi` may become `Basti`.
- **Ink showing through** from the other side of the sheet, above all on covers.

## Limits of the test

- The registers are mostly Tuscan, and those of the main test come from one family tree. Results may differ in other regions, and in parish registers in Latin.
- 141 surnames are few: the 95% intervals of the three services partly overlap.
- The check by eye was made by one person, the author of the program, who could see what the models had read.
- The test measures whether the surname is written on the page, not whether given name, role and date are transcribed correctly.
- Models change, even under the same name. These figures hold for those listed.
- The main sample comes from a private family tree and is not published. Others can repeat only the test on the public sample, which does not include `codex`.

## Impact on the portal

With the default settings, each page is requested whole and at its original size. According to the [documentation of Cantaloupe](https://cantaloupe-project.github.io/manual/5.0/caching.html), the image server used by the portal, whole unmodified images are streamed without processing. Crops and resized images have to be computed instead, unless they are already cached.

The program downloads two pages at a time, unless the user chooses otherwise, and only the registers it is given. Searches and further readings then use the copy on the computer, with no more requests to the portal. The overall effect on the server was not measured: downloading a whole register may transfer more data than looking at a few of its pages.

## In practice

- Always look at the image: even a confirmation only says that the surname is written there, not that it is the right person.
- Do not skip the *similar* and *to check* results.
- If the surname should be there and does not come out, try another service, or search for the spouse's surname.

How to read the list of results is explained in [Understanding the results](search.md). The code, with the instructions given to the models, is [on GitHub](https://github.com/gcerretani/antenati/tree/master/src/antenati/search).

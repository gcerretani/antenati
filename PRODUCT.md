# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Desktop app: local HTML/CSS/JS in a pywebview window, driven by the existing Python code. Shipped as standalone executables for Windows, macOS and Linux, and through PyPI.

## Users
Primary: genealogists who are not technical. They found a register on the Portale Antenati, use the standalone app, and do not know API keys or zero-based indexes. Secondary: experienced researchers and command-line users.

## Product Purpose
Download a register from the Portale Antenati, find the pages where the wanted surnames appear, and check them against the image. Success: the user reaches the right record without leafing through the whole register.

## Positioning
Flagged pages are transcribed again by a model that is not told the wanted surnames, and the app states how far each result can be trusted. The user chooses who reads the pages: a paid service, their own Claude or Codex subscription, or a model on their computer.

## Operating Context
Registers of handwritten Italian civil and parish records, from a handful to hundreds of pages, or folders of the user's own photos. Downloads and searches last minutes and may be interrupted and resumed.

## Capabilities and Constraints
- The desktop app and the command line offer the same functions, on the same engine.
- Four languages: English, Italian, French, Spanish.
- Nothing is sent to a service without showing recipient, number of pages and cost, and getting consent.
- Results: confirmed, similar readings, to check by eye; pages not read are always reported.
- The app does not search or crawl the portal.
- The API key is kept only if the user asks, in the credential store of the system.
- Open: Linux web engine packaging; acceptance of Anthropic's commercial terms before publishing the Claude option.

## Brand Commitments
Name: Antenati / `antenati`. Independent and unofficial: it must not look like a product of the Portale Antenati or the Ministry.

The look is the familiar one of its category, on purpose: the user chose it over more distinctive directions. MyHeritage and FamilySearch set the level of craft and ease, not an appearance to copy.

## Evidence on Hand
Real public example: Viareggio, Matrimoni 1807 (`ark:/12657/an_ua19944535`). No testimonials or user numbers.

## Product Principles
- The image is the proof: every result leads to its page.
- Never present a reading as certain, nor a missing surname as absent.
- Cost and recipient come before the action, not after.
- Technical options stay available, out of the way.
- Donations are invited at the end of a useful search, beside the name just found, at most once a day, and never unlock anything.

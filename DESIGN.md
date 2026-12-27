---
name: Antenati
description: The desktop app that finds surnames in handwritten registers, and shows the page as proof.
colors:
  registry-blue: "#1a5fd0"
  registry-blue-dark: "#144ca8"
  blue-tint: "#e8f0fd"
  blue-chosen: "#dbe8fd"
  ink: "#16202e"
  soft-ink: "#475264"
  line: "#dde2e9"
  edge: "#7b8796"
  ground: "#f5f7fa"
  white: "#ffffff"
  stage: "#e9edf2"
  confirmed-green: "#15794a"
  green-tint: "#e4f4eb"
  uncertain-amber: "#8a5300"
  amber-tint: "#fdf0d8"
  wrong-red: "#b3261e"
  red-tint: "#fce9e7"
typography:
  headline:
    fontFamily: "system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "26px"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  title:
    fontFamily: "system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "18px"
    fontWeight: 650
    lineHeight: 1.3
  brand:
    fontSize: "21px"
    fontWeight: 700
  name:
    fontSize: "17px"
    fontWeight: 650
  group:
    fontSize: "16px"
    fontWeight: 650
  small:
    fontSize: "13px"
  body:
    fontFamily: "system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "tnum"
  label:
    fontFamily: "system-ui, Segoe UI, Roboto, sans-serif"
    fontSize: "14px"
    fontWeight: 600
rounded:
  image: "4px"
  sm: "6px"
  md: "8px"
  lg: "12px"
  dialog: "14px"
  pill: "20px"
components:
  button:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
    height: "40px"
  button-main:
    backgroundColor: "{colors.registry-blue}"
    textColor: "{colors.white}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-main-hover:
    backgroundColor: "{colors.registry-blue-dark}"
  button-danger:
    backgroundColor: "{colors.wrong-red}"
    textColor: "{colors.white}"
    rounded: "{rounded.md}"
  button-plain:
    textColor: "{colors.registry-blue}"
    rounded: "{rounded.md}"
  panel:
    rounded: "{rounded.lg}"
    padding: "22px 24px"
---

# Design System: Antenati

## Overview

**Creative North Star: "The page is the proof"**

The app is white, tidy and familiar on purpose. Its users look at handwriting two centuries old: everything around the image must be so ordinary that nobody has to learn it. A menu on the left, a list in the middle, the page on the right.

The only warm thing on the screen is the highlighter on a name. The interface never imitates old paper, seals or ministerial forms: the registers are already old, and the app is not an official one.

**Key Characteristics:**
- One blue for what can be done, one highlighter yellow for what was found.
- Plain words before icons, and the icon always beside the word when there is room.
- How sure a result is, is always said in words, not only with a colour.

The values live in `src/antenati/desktop/static/css/`: colours in `theme.css` and nowhere else, text and layout in `base.css`, buttons and boxes in `components.css`, screens in `screens.css`.

## Colors

Cool, quiet neutrals, with one accent and three colours that carry a meaning.

### Primary
- **Registry Blue** (#1a5fd0): the main button, links, the chosen filter, progress, the focus outline. Its tints mark what is chosen (#dbe8fd) and neutral notes (#e8f0fd).

### Secondary
- **Confirmed Green** (#15794a): read twice, right person, ready.
- **Uncertain Amber** (#8a5300): similar readings, not sure yet, warnings.
- **Wrong Red** (#b3261e): wrong person, errors, what cannot be undone.

### Tertiary
- **Highlighter** (rgb(255 208 0 / .75), multiplied over the image): the name on the page. The invitation to leave a tip uses a pale version of it (#fff6dc).

### Neutral
- **Ink** (#16202e) for text, **Soft Ink** (#475264) for what comes second, **Line** (#dde2e9) for borders, **Edge** (#7b8796) for fields, **Ground** (#f5f7fa) for the menu, **Stage** (#e9edf2) behind the page.

### Dark theme
It follows the system, or the choice in **About**. Every name in `theme.css` has a second value there: the ground is a blue almost black, never pure black, and the tints are dark. The page of the register is never changed: it is a document. `tests/test_desktop_theme.py` checks that both themes are complete and readable.

### Named Rules
**The Meaning Rule.** Green, amber and red say how sure or how serious something is. They never decorate.

**The Not Only Colour Rule.** Every state has a word or a shape too: a circle if read twice, a diamond if uncertain, a ring if judged.

**The Highlighter Rule.** Yellow belongs to the page and to what comes from it, never to buttons or menus elsewhere.

## Typography

**All fonts:** the one of the operating system (`system-ui`, then Segoe UI, Roboto). Nothing to download, and it looks at home on each system. Figures have equal widths, so counts do not jump.

### Hierarchy
- **Headline** (650, 26px, 1.2): the title of the screen, one for each. 22px at the top of a register, 24px for the question of a review.
- **Title** (650, 18px, 1.3): the parts of a screen.
- **Name** (650, 16-17px): what a row, a record or a small group is called. The name of the app is 21px.
- **Body** (400, 15px, 1.45): up to 70 characters a line.
- **Label** (600, 14px): labels, tags, secondary lines. The menu of a narrow window and the numbers under the small pages may be 12-13px; nothing else goes below 14px.

## Layout

- The window is a menu of 236px and one screen. Screens are a column of at most 980px, with 24px between parts and 14px inside them.
- A register uses the whole height: 340-380px for results, the rest for the page.
- At 1120px the menu shrinks to 104px, with the words under the icons. At 760px, or below 460px of height, such as with the text at 200%, the register becomes one column that scrolls.
- The viewer adapts to its own width, with container queries.

## Elevation & Depth

Flat: borders and tints separate things. A shadow means that something is above the rest and will go away.

### Shadow Vocabulary
- **List of commands** (`0 10px 30px rgb(22 32 46 / .18)`).
- **Question** (`0 16px 50px rgb(22 32 46 / .3)`), over a darkened window.
- **The page** (`0 2px 40px rgb(22 32 46 / .3)`): the only object on its stage.

## Shapes

Corners of 4px for images and marks, 6px for small parts such as keys and rows, 8px for what is pressed or written in, 12px for boxes, 14px for questions, full rounds for tags and filters. Borders are 1px; the service in use has 2px of blue. Icons are drawn on a 24px grid with a 1.8 line, never filled.

## Components

### Buttons
Calm and large enough: 40px high, 8px corners, 600 weight.
- **Main** (`.b.main`): one for each screen, and it says what will happen: "Send 13 pages to OpenRouter", never "OK".
- **Default** (`.b`): white with a border. **Plain** (`.b.plain`): only blue text, for what matters less. **Danger** (`.b.danger`): what cannot be undone, and it never has the focus first.
- **States:** hover changes the ground, focus has a 3px blue outline, disabled is grey but readable.

### Filters and surnames
Rounds of 36px (`.chips`). The chosen one is solid blue. Each says how many things it would show.

### Tags
Small rounds on a tint (`.tag`): blue "to judge", green "right person", amber "not sure".

### Notes
A tint and no border (`.note`): blue tells, green confirms, amber warns, red explains an error and says what to do.

### Fields
42px high, with the label above. What was typed is kept when the screen changes.

### Navigation
Icon and word. The current screen has a blue tint. What is running has its own box here, on every screen.

### The page (signature)
It opens whole, on its grey stage. The names are highlighted and can be clicked. It moves only when the user asks: by hand, with **Go to the name**, or choosing a result that would be out of sight.

### The review (signature)
One question at a time beside the image, with three answers, their keys 1, 2 and 3, and an undo that is always there.

## Do's and Don'ts

### Do:
- **Do** say recipient, number of pages and cost before the button that sends them.
- **Do** say "not seen, it may have been missed", and how many pages were read.
- **Do** keep each record apart: its people, its date, its number.
- **Do** move the focus to what the user is about to do next, and give it back when something closes.
- **Do** keep a contrast of at least 4.5:1, also on tints, and never fade text with `opacity`.
- **Do** give fingers 44px for each thing to press (`--control`, `--chip`).

### Don't:
- **Don't** use parchment, sepia, seals, serif titles or anything that looks like the Portale Antenati or the Ministry.
- **Don't** let the page scroll, zoom or change by itself while someone is looking at it.
- **Don't** redraw a field while someone may be writing in it.
- **Don't** call a surname absent, or a register read, when some of its pages were not.
- **Don't** put more than one main button on a screen: when a form is open, it is its own.
- **Don't** ask for a tip more than once a day, or before something was found.
- **Don't** show an image of a register beside the invitation: the portal excludes any use of them for profit.

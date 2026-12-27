# How the code is organised

For whoever changes the code. To use the program, start from the [README](../README.md) and the [guide](https://gcerretani.github.io/antenati/en/).

## Three layers

```text
command line  (cli*.py, *_cli.py)        desktop app  (desktop/)
                    \                        /
                     library: download, search, list of registers
```

The library does the work and knows nothing about who calls it: it never prints and never asks. The command line and the desktop app are two ways to use it. A new function goes into the library first, then into both.

| Part | Files |
|---|---|
| Download | `downloader.py`, with `iiif.py`, `http.py`, `image.py`, `validation.py`, `provenance.py`, `filesystem.py` |
| Search | `search/`: `pages.py` which pages, `engines.py` and `cli_tools.py` who reads them, `pipeline.py` the steps, `names.py` comparing surnames, `export.py` the outcome |
| Registers, results, marks | `library.py`: one JSON file for each register, in the user's data folder |
| API keys | `search/keys.py`, in the credential store of the system |
| Command line | `cli.py` the download, `search_cli.py`, `register_cli.py`, `register_search_cli.py`, `key_cli.py`; `search_run.py`, `cli_common.py` and `cli_json.py` what they share |
| Desktop app | `desktop/`, described below |
| Previous desktop app, in Tk | `gui/` |
| Installers | `packaging/`, described in [its README](../packaging/README.md) |
| Guide for the users | `docs/it`, `docs/en`, described in [the README of `docs`](README.md) |
| For AI agents | `skills/`, offered as a plugin by `.claude-plugin/` |

Errors meant for the user have a stable `code` (`errors.py`). The command line prints it in the JSON, and the app uses it to choose a translated text.

## The desktop app, coming from tkinter

The window contains a web page instead of Tk widgets. The page and the program are two separate worlds: the page (HTML, CSS, JavaScript) shows things, and Python does them. They talk through a small server that only that window can use.

| In tkinter | Here | Where |
|---|---|---|
| `Tk()`, `mainloop()` | pywebview opens the window | `window.py` |
| `ttk.Button(parent, text=…)` | `el('button', {}, …)` creates an element | `static/js/dom.js` |
| `pack`, `grid` | CSS rules decide where things go | `static/css/` |
| `ttk.Style` | the colours, light and dark | `static/css/theme.css` |
| `command=callback` | `onclick: callback` | each screen |
| the method that does the work | `await act('mark', {…})` calls `Api.mark` in Python | `api.py` |
| a `Frame` for each page | a class with `open()`, `jobChanged()`, `close()` | `static/js/screen.js` |
| `tkraise()` to change page | the address, such as `#register/ID` | `static/js/main.js` |
| a worker thread and a queue | the same, in Python: jobs that wait for their turn | `queue.py`, `downloads.py`, `searches.py` |
| `after(400, check)` | the page asks how the work goes, on one clock | `poll` in `static/js/state.js` |
| `messagebox.askyesno` | `await ask({…})` | `static/js/widgets.js` |

There is no framework and nothing to compile: the files in `static/` are those the window reads. After changing one, press F5 or reopen the app.

### One click, from start to end

The user presses **Right person**:

1. The button, made in `register/register.js`, calls `toggleMark('yes')`.
2. That calls `act('mark', { register, id, value })`, in `api.js`: a request to `/api/mark`.
3. `server.py` checks that it comes from the window and calls `Api.mark`, in `api.py`. Only methods with `@action` can be called.
4. `Api.mark` calls `library.mark`, the same function used by `antenati mark`.
5. The answer goes back to the page, which draws the button again.

### The page

| Folder or file | Contents |
|---|---|
| `js/screens/` | one file for each screen: `registers`, `surnames`, `search` in several registers, `add`, `readers`, `help`, `about` |
| `js/register/` | the screen of one register: `results` and `review` on the left, `search` how a search goes and ended, `viewer` the image |
| `js/grouping.js` | the list of registers as a tree: archive, collection, place |
| `js/search_form.js` | the form of a search, used for one register and for many |
| `js/registers.js`, `js/services.js`, `js/support.js` | what more than one screen can do with a register; the services that read the pages; the invitation to leave a tip |
| `js/theme.js`, `js/shortcuts.js` | light or dark; the list of the keys |
| `js/dom.js`, `text.js`, `api.js`, `widgets.js`, `state.js` | the tools shared by all |
| `css/` | `theme` every colour, `base` text and layout, `components` buttons and boxes, `screens` the rest |

### What runs in the background

`Downloads` and `Searches` are both a `Queue`: a list of tasks, done one at a time in a thread. The page asks for `jobs` a few times a second while something runs, and gets the job in progress, those that wait and those that ended since the last time. `poll` in `state.js` turns the answer into calls to `jobChanged` on the screen that is open. Nothing is lost if the page misses a moment: what was found is already saved by `library.py`.

A search is sent only from a plan. `Searches.plan` answers what the user reads before agreeing, and keeps the list of the files under an `id`; `Searches.start` takes that `id`, once, and can send only those files. The searches of one plan share the spending limit, and stop together. If a page arrives in the folder later, it needs another consent.

Each screen gets a new, empty part of the window from `screen.js`: an answer that arrives late is drawn where nobody sees it, not over the next screen.

### Adding something

- **A text:** write `t('English text')` in JavaScript and add a line with the four languages to `messages.py`. With a number, `tn(count, 'one', 'many')`. A test fails if a translation is missing or no longer used.
- **A command from the page:** a method with `@action` in `api.py`, then `act('name', {…})`.
- **A screen:** a class in `js/screens/`, and its name in `SCREENS`, in `main.js`.

Colours, sizes and the rules behind them are in `DESIGN.md`; what the app is for, and for whom, in `PRODUCT.md`.

## Tests

`pytest` runs everything without the network. `tests/test_desktop_queue.py` checks the queue and `tests/test_desktop.py` the server, the actions, the translations and that every file of the page exists; how the page looks must be checked by opening the app.

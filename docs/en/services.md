---
description: "Which AI models can read handwritten Italian registers with Antenati: OpenRouter, a Claude or Codex subscription, or Ollama on your computer. Costs and setup."
---

# Who reads the pages

The search uses artificial intelligence models that can read old handwriting. You decide who runs them: in the app on the screen **Who reads the pages**, in the terminal with `--with`.

!!! tip "Not sure which one?"
    If you already have a Claude or ChatGPT subscription, use that. Otherwise start with OpenRouter: a few dollars are enough for many registers. Choose Ollama only if the images must not leave your computer.

## The services

| | What you need | Cost | Where the images go |
|---|---|---|---|
| `openrouter` (default) | an API key with some credit | pay per use | OpenRouter and the companies running the models |
| `claude` | Claude Code and a subscription | subscription quota | Anthropic |
| `codex` | Codex and a ChatGPT subscription | subscription quota | OpenAI |
| `ollama:MODEL` | a suitable computer | none | they stay on your computer |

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

**With OpenRouter** you pay in two steps: about 1.40 USD per 1000 pages for the first look, plus about 0.02 USD for each flagged page, which is read again. `--locate` adds about 0.004 USD for each flagged page; with `--quick` you pay only for the first look. These are estimates, which allow for the doubling of the price of Gemini 3.8 Flash announced by Google for 1 January 2027: model prices change. The search stops when it reaches `--max-cost`, 0.50 USD unless you change it. Requests already sent may exceed it slightly.

**With Claude and Codex** there is no price per page. The search pauses when 85% of the quota of a time window is used, and resumes by itself when the window is renewed. `ANTENATI_QUOTA_MAX=0.5` lowers the threshold to 50%. If you configured an API key for those programs, usage is charged there: the command tells you before starting.

**Stopping loses nothing.** Press Ctrl+C and run the same command later: answers already received are not paid for twice.

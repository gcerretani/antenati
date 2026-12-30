---
description: "Common problems with Antenati and the Portale Antenati, including error 403 and missing pages, and what stays on your computer."
---

# Problems and privacy

## Common problems

| Message or symptom | What to do |
|---|---|
| The window of the app stays empty (Windows) | install [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) and open the app again |
| "Antenati is already open in another window" | look for its window in the taskbar: only one can be open |
| The folder of a register is missing | open it and press **Find the folder**: results and judgements follow it |
| Not sure a service is ready | `antenati check` says what is missing, without sending pages |
| The API key is missing | save it with `antenati key save`, set `OPENROUTER_API_KEY`, or run the command in an interactive terminal |
| Spending limit reached | run it again with a higher `--max-cost`: it continues from there |
| Search paused because of the quota | wait for the renewal, or press Ctrl+C and resume later |
| Some pages not read | run the same command again; if it still happens, lower `-n` |

For other problems open an [issue](https://github.com/gcerretani/antenati/issues), without including API keys.

## Privacy

- Images are sent only after you confirm, and only to the service shown.
- Before searching recent or private documents, read the terms of that service. For OpenRouter, see also its [privacy settings](https://openrouter.ai/settings/privacy).
- Answers contain transcriptions and stay on your computer, in the `antenati/search` folder under `%LOCALAPPDATA%` (Windows), `~/Library/Application Support` (macOS) or `~/.local/share` (Linux). You can delete it at any time; repeating those searches will cost again.
- Results and annotations are in `antenati/registers`, next to that folder. If you delete it, you lose them.
- Images from the Portale Antenati remain subject to its [terms of use](https://antenati.cultura.gov.it/note-legali/).

Details are in [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md).

---
description: "Problemi comuni con Antenati e il Portale Antenati, compresi errore 403 e pagine mancanti, e che cosa resta sul tuo computer."
---

# Problemi e privacy

## Problemi comuni

| Messaggio o sintomo | Che cosa fare |
|---|---|
| La finestra dell'app resta vuota (Windows) | installa [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) e riapri l'app |
| «Antenati è già aperto in un'altra finestra» | cerca la finestra nella barra delle applicazioni: se ne può aprire una sola |
| Un registro ha la cartella mancante | aprilo e premi **Ritrova la cartella**: risultati e giudizi la seguono |
| Non sai se un servizio è pronto | `antenati check` dice che cosa manca, senza inviare pagine |
| Manca la chiave API | salvala con `antenati key save`, imposta `OPENROUTER_API_KEY`, oppure lancia il comando in un terminale interattivo |
| Limite di spesa raggiunto | rilancia con un `--max-cost` più alto: riparte da dove era |
| Ricerca in pausa per la quota | aspetta il rinnovo, oppure premi Ctrl+C e riprendi più tardi |
| Alcune pagine non lette | rilancia lo stesso comando; se succede ancora, abbassa `-n` |

Per altri problemi apri una [segnalazione](https://github.com/gcerretani/antenati/issues), senza includere chiavi API.

## Privacy

- Le immagini vengono inviate solo dopo la tua conferma, e solo al servizio indicato.
- Prima di cercare in documenti recenti o privati, leggi le condizioni di quel servizio. Per OpenRouter vedi anche le [impostazioni sulla privacy](https://openrouter.ai/settings/privacy).
- Le risposte contengono trascrizioni e restano sul tuo computer, nella cartella `antenati/search` sotto `%LOCALAPPDATA%` (Windows), `~/Library/Application Support` (macOS) o `~/.local/share` (Linux). Puoi cancellarla quando vuoi; ripetere le ricerche costerà di nuovo.
- I risultati e le annotazioni sono in `antenati/registers`, accanto a quella cartella. Se la cancelli, li perdi.
- Le immagini del Portale Antenati restano soggette alle sue [condizioni d'uso](https://antenati.cultura.gov.it/note-legali/).

I dettagli sono in [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md).

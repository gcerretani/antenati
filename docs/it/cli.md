---
description: "Riga di comando di Antenati: scaricare i registri del Portale Antenati, cercare cognomi, esportare in JSON e CSV."
---

# Riga di comando

Il comando `antenati` fa le stesse cose dell'app. È pensato per chi usa il terminale, per gli script e per gli [agenti IA](agents.md).

## Scaricare

```bash
antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x -o viareggio-1807
antenati URL --pages 20-40
antenati URL --existing resume
antenati URL --dry-run
```

`--pages` sceglie le pagine, contate da 1. `--existing resume` riprende un download interrotto. `--dry-run` mostra che cosa verrebbe scaricato. Tutte le opzioni sono in `antenati --help`.

## Opzioni della ricerca

| Opzione | Effetto | Predefinito |
|---|---|---|
| `--with SERVIZIO[:MODELLO]` | chi legge le pagine | `openrouter` |
| `--pages 18,40-45` | solo queste pagine, contate da 1 | tutte |
| `--quick` | segnala le pagine senza rileggerle | ricerca completa |
| `--locate` | individua dove è scritto il cognome; non si usa con `--quick` | |
| `--max-cost USD` | tetto di spesa; non serve con gli abbonamenti e con Ollama, e non funziona se Codex usa una chiave API | 0,50 |
| `--key-env NOME` | variabile d'ambiente con la chiave | quella del servizio |
| `-o`, `--output FILE` | salva in `.csv` o `.json` | solo a schermo |
| `--dry-run` | mostra pagine, destinatario e costo, senza inviare | |
| `-y`, `--yes` | non chiede conferma | |
| `-n`, `--workers N` | pagine lette insieme | 4 |
| `--no-wait` | si ferma, invece di aspettare, se la quota dell'abbonamento è quasi finita | aspetta |
| `--format json` | risultato per altri programmi | testo |
| `--progress` | con `--format json`, segnala ogni pagina su stderr | |

Nel CSV c'è una riga per ogni persona trovata, quindi un atto può occuparne più d'una. Le pagine non lette hanno una riga `not_read`.

## Usarla da uno script o con un assistente

```text
antenati search viareggio-1807 Puccinelli --with claude --yes --format json
```

Tutti i comandi accettano `--format json`, anche per gli errori. Per Claude Code, Codex e altri assistenti c'è una [skill già pronta](https://github.com/gcerretani/antenati/blob/master/skills/antenati/SKILL.md): i loro giudizi, salvati con `mark --by agent`, restano distinti dai tuoi.

`--yes` salta la conferma, ma il tetto di spesa resta attivo. Il codice di uscita è `0` se tutte le pagine sono state lette, anche senza risultati; `1` se ne manca qualcuna o c'è un errore; `2` se il comando è scritto male; `130` se hai interrotto.

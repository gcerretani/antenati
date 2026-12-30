---
description: "Quali modelli di intelligenza artificiale leggono i registri manoscritti con Antenati: OpenRouter, abbonamento Claude o Codex, oppure Ollama. Costi e configurazione."
---

# Chi legge le pagine

La ricerca usa modelli di intelligenza artificiale capaci di leggere la grafia antica. Sei tu a decidere chi li fa funzionare: nell'app dalla schermata **Chi legge le pagine**, nel terminale con `--with`.

!!! tip "Non sai quale scegliere?"
    Se hai già un abbonamento a Claude o a ChatGPT, usa quello. Altrimenti parti da OpenRouter: pochi dollari bastano per molti registri. Scegli Ollama solo se le immagini non devono uscire dal tuo computer.

## I servizi

| | Che cosa serve | Costo | Dove vanno le immagini |
|---|---|---|---|
| `openrouter` (predefinito) | una chiave API con del credito | a consumo | OpenRouter e le aziende dei modelli |
| `claude` | Claude Code e un abbonamento | quota dell'abbonamento | Anthropic |
| `codex` | Codex e un abbonamento ChatGPT | quota dell'abbonamento | OpenAI |
| `ollama:MODELLO` | un computer adatto | nessuno | restano sul tuo computer |

### OpenRouter

1. Crea un account su [openrouter.ai](https://openrouter.ai/) e aggiungi qualche dollaro di credito.
2. Crea una chiave nella [pagina delle chiavi](https://openrouter.ai/settings/keys).
3. Lancia la ricerca. La chiave ti viene chiesta senza mostrarla e non viene salvata.

Per non scriverla ogni volta, salvala nel posto sicuro in cui il sistema tiene le password (Gestione credenziali di Windows, Portachiavi di macOS, Secret Service su Linux):

```text
antenati key save
antenati key delete
```

Oppure mettila nella variabile d'ambiente `OPENROUTER_API_KEY`, che ha la precedenza. In questo modo vale fino alla chiusura del terminale:

```text
$env:OPENROUTER_API_KEY = "la-tua-chiave"     (Windows, PowerShell)
export OPENROUTER_API_KEY="la-tua-chiave"     (macOS e Linux)
```

Se la tieni in un'altra variabile, indicala con `--key-env NOME`. Non condividere la chiave: chi la possiede può spendere il tuo credito.

### Claude

[Installa Claude Code](https://code.claude.com/docs/en/setup), lancia `claude` una volta per accedere, poi:

```text
antenati search viareggio-1807 Puccinelli --with claude
```

### Codex

[Installa Codex](https://developers.openai.com/codex/cli), accedi con `codex login`, poi:

```text
antenati search viareggio-1807 Puccinelli --with codex
```

### Ollama

[Installa Ollama](https://ollama.com/download), scarica un [modello che legge le immagini](https://ollama.com/search?c=vision) e indicane il nome:

```text
antenati search viareggio-1807 Puccinelli --with ollama:MODELLO
```

Nessun modello locale è stato ancora misurato per questo uso: provalo prima su poche pagine che conosci.

### Cambiare modello

`antenati models claude` elenca i modelli disponibili; lo stesso vale per `codex`, `openrouter` e `ollama`. Il modello si scrive dopo i due punti, per esempio `--with codex:gpt-6.2-sol`. Senza modello viene usata la combinazione provata su registri già annotati. Se ne scegli un'altra, il comando ti avvisa che non è stata misurata.


## Costi e limiti

**Con OpenRouter** si paga in due momenti: circa 1,40 USD ogni 1000 pagine per la prima lettura, più circa 0,02 USD per ogni pagina segnalata e quindi riletta. Con `--locate` si aggiungono circa 0,004 USD per pagina segnalata; con `--quick` si paga solo la prima lettura. Sono stime, che tengono conto del raddoppio del prezzo di Gemini 3.8 Flash annunciato da Google per il 1° gennaio 2027: i prezzi dei modelli cambiano. La ricerca si ferma quando raggiunge `--max-cost`, cioè 0,50 USD se non lo cambi. Le richieste già partite possono farlo superare di poco.

**Con Claude e Codex** non c'è un prezzo a pagina. La ricerca va in pausa quando hai usato l'85% della quota di una finestra di tempo e riprende da sola al rinnovo. Con `ANTENATI_QUOTA_MAX=0.5` la soglia scende al 50%. Se hai impostato una chiave API per quei programmi, l'uso viene addebitato lì: il comando te lo segnala prima di partire.

**Interrompere non fa perdere nulla.** Premi Ctrl+C e più tardi rilancia lo stesso comando: le risposte già ricevute non si pagano due volte.

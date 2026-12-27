# Cercare cognomi in un registro

[English version](search.md)

`antenati search` cerca uno o più cognomi nelle pagine di un registro che hai già scaricato, usando modelli di intelligenza artificiale capaci di leggere la grafia antica. Ti dice **quali pagine guardare**: la lettura definitiva resta tua.

Per ora la ricerca si usa da riga di comando. Serve `antenati` [installato da PyPI](https://github.com/gcerretani/antenati#2-install-from-pypi--recommended-for-pythoncommand-line-users).

## In breve

```text
antenati https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x -o viareggio-1807
antenati search viareggio-1807 Puccinelli Convalle --dry-run
antenati search viareggio-1807 Puccinelli Convalle -o risultati.csv
```

1. Il primo comando scarica il registro.
2. Il secondo mostra quante pagine verrebbero inviate, a chi e a quale costo. Non invia nulla.
3. Il terzo chiede conferma, cerca e salva i risultati.

Funziona anche con una cartella di foto o scansioni tue: JPEG, PNG, TIFF o WebP, lette in ordine di nome. I cognomi con uno spazio vanno tra virgolette: `"De Luca"`.

## Scegliere chi legge le pagine

Si sceglie con `--with`.

| | Che cosa serve | Costo | Dove vanno le immagini |
|---|---|---|---|
| `openrouter` (predefinito) | una chiave API con del credito | a consumo | OpenRouter e le aziende dei modelli |
| `claude` | Claude Code e un abbonamento | quota dell'abbonamento | Anthropic |
| `codex` | Codex e un abbonamento ChatGPT | quota dell'abbonamento | OpenAI |
| `ollama:MODELLO` | un computer adatto | nessuno | restano sul tuo computer |

Se hai già uno dei due abbonamenti, parti da quello. Altrimenti usa OpenRouter. Scegli Ollama se le immagini non devono uscire dal tuo computer.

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

**Con OpenRouter** si paga in due momenti: circa 1,40 USD ogni 1000 pagine per la prima lettura, più circa 0,01 USD per ogni pagina segnalata e quindi riletta. Con `--locate` si aggiungono circa 0,002 USD per pagina segnalata; con `--quick` si paga solo la prima lettura. Sono stime: i prezzi dei modelli cambiano. La ricerca si ferma quando raggiunge `--max-cost`, cioè 0,50 USD se non lo cambi. Le richieste già partite possono farlo superare di poco.

**Con Claude e Codex** non c'è un prezzo a pagina. La ricerca va in pausa quando hai usato l'85% della quota di una finestra di tempo e riprende da sola al rinnovo. Con `ANTENATI_QUOTA_MAX=0.5` la soglia scende al 50%. Se hai impostato una chiave API per quei programmi, l'uso viene addebitato lì: il comando te lo segnala prima di partire.

**Interrompere non fa perdere nulla.** Premi Ctrl+C e più tardi rilancia lo stesso comando: le risposte già ricevute non si pagano due volte.

## Leggere i risultati

Ogni pagina viene guardata una prima volta cercando i tuoi cognomi. Quelle segnalate vengono poi trascritte da capo **senza dire al modello quali cognomi cerchi**, così non può vederli per suggestione.

| Esito | Significato | Che cosa fare |
|---|---|---|
| **Confermati** | la rilettura ha trovato il cognome, anche in una grafia equivalente (`Rofsi` per `Rossi`) | apri la pagina e verifica l'atto |
| **Letture simili** | ha trovato un cognome diverso per una lettera | può essere una variante dell'epoca, un errore di lettura o un'altra famiglia |
| **Da controllare a occhio** | l'ha visto solo la prima lettura | guarda la pagina, soprattutto se il cognome è raro |
| **Pagine NON lette** | il servizio non ha risposto | rilancia lo stesso comando |

I numeri di pagina sono quelli dell'intero registro, a partire da 1: se hai scaricato solo le pagine 40-60, la prima è la 40. L'ID, per esempio `pag-06:puccinelli`, contiene il nome del file da aprire.

**Un atto può continuare nella pagina seguente.** Se mancano la data o alcuni nomi, guarda anche le pagine vicine: due risultati possono essere lo stesso atto.

**Un cognome non trovato può esserci lo stesso.** I modelli saltano nomi e sbagliano letture, soprattutto con inchiostro sbiadito o grafie difficili. Se il registro è importante, riprova con un altro servizio o cerca anche il cognome dell'altro coniuge.

## Ricerca veloce o completa

Con `--quick` la ricerca si ferma alla prima lettura: segnala le stesse pagine, ma i risultati restano tutti **da controllare a occhio**, senza persona, ruolo e data. Serve a un primo passaggio su molti registri. Se poi rilanci lo stesso comando senza `--quick`, la prima lettura non si paga di nuovo.

Il tipo di ricerca decide quanti passaggi si fanno; il modello, scelto con `--with`, decide quanto bene si legge.

`--locate` individua anche il punto della pagina in cui è scritto il cognome. Nel terminale non si vede: serve all'app, che evidenzia i nomi, e ai programmi che leggono il JSON (`places`). La posizione è approssimativa e allunga la ricerca di circa 10 secondi per pagina segnalata, anche 40 con Codex.

## Ritrovare e annotare i risultati

I risultati restano salvati sul tuo computer, anche dopo aver chiuso il terminale:

```text
antenati register list
antenati results viareggio-1807
antenati results viareggio-1807 Puccinelli --unmarked -o da-vedere.csv
antenati mark viareggio-1807 yes pag-06:puccinelli --note "nonno di Bernardo"
```

- `register list` elenca i registri scaricati o cercati, con i cognomi e il numero di risultati.
- `results` riunisce tutte le ricerche fatte nel registro, anche con servizi diversi. `--status` ne sceglie il tipo: `confirmed`, `similar` o `to_check`.
- `results` dice anche quali pagine restano da leggere per ogni cognome e se l'ultima ricerca è rimasta a metà.
- `mark` annota un risultato: `yes` è la persona giusta, `no` non lo è, `later` da rivedere, `clear` toglie il segno.

### Gestire l'elenco dei registri

```text
antenati register add foto-archivio
antenati register complete viareggio-1807
antenati register relocate viareggio-1807 D:\archivio\viareggio-1807
antenati register forget viareggio-1807
```

- `add` aggiunge una cartella di immagini.
- `complete` scarica le pagine che mancano a un registro preso dal portale.
- `relocate` indica dove si trova ora un registro spostato o rinominato: risultati e giudizi lo seguono. Per i registri scaricati con `antenati` di solito non serve, perché vengono riconosciuti appena usi la nuova cartella.
- `forget` toglie un registro dall'elenco senza toccare le immagini. Risultati e giudizi tornano se lo aggiungi di nuovo; con `--delete-results` vengono cancellati per sempre.

### Molti registri insieme

`register list` riporta anche archivio, fondo, luogo, tipo e anno, con la stessa gerarchia del portale, e si può restringere:

```bash
antenati register list --archive Lucca --place Viareggio
antenati register list --to-judge
```

`register search` cerca gli stessi cognomi in tutti i registri dell'elenco, o in quelli scelti, uno dopo l'altro. La conferma è una sola, e `--max-cost` vale per tutti insieme. Le pagine già lette sono saltate, quindi lo stesso comando riprende una ricerca interrotta. Se la cartella di un registro manca, o le sue immagini non si possono leggere, quel registro è saltato e indicato a parte.

```bash
antenati register search Rossi "De Luca" --place Viareggio --with claude --dry-run
antenati register search Rossi "De Luca" --place Viareggio --with claude
```

`surnames` riparte invece dal cognome: in quali registri è stato trovato, in quali non è stato visto, quali sono letti solo in parte e in quali non è mai stato cercato.

```bash
antenati surnames
antenati surnames Rossi
```

Nell'app sono la scelta **Raggruppa per** e i filtri in cima a **I miei registri**, i pulsanti **Cerca qui** e **Scegline più di uno**, e la schermata **Cognomi**. Anche i download si mettono in coda: mentre uno è in corso puoi aggiungerne altri.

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

## Privacy

- Le immagini vengono inviate solo dopo la tua conferma, e solo al servizio indicato.
- Prima di cercare in documenti recenti o privati, leggi le condizioni di quel servizio. Per OpenRouter vedi anche le [impostazioni sulla privacy](https://openrouter.ai/settings/privacy).
- Le risposte contengono trascrizioni e restano sul tuo computer, nella cartella `antenati/search` sotto `%LOCALAPPDATA%` (Windows), `~/Library/Application Support` (macOS) o `~/.local/share` (Linux). Puoi cancellarla quando vuoi; ripetere le ricerche costerà di nuovo.
- I risultati e le annotazioni sono in `antenati/registers`, accanto a quella cartella. Se la cancelli, li perdi.
- Le immagini del Portale Antenati restano soggette alle sue [condizioni d'uso](https://antenati.cultura.gov.it/note-legali/).

I dettagli sono in [SECURITY.md](https://github.com/gcerretani/antenati/blob/master/SECURITY.md).

## Problemi comuni

| Messaggio o sintomo | Che cosa fare |
|---|---|
| Non sai se un servizio è pronto | `antenati check` dice che cosa manca, senza inviare pagine |
| Manca la chiave API | salvala con `antenati key save`, imposta `OPENROUTER_API_KEY`, oppure lancia il comando in un terminale interattivo |
| Limite di spesa raggiunto | rilancia con un `--max-cost` più alto: riparte da dove era |
| Ricerca in pausa per la quota | aspetta il rinnovo, oppure premi Ctrl+C e riprendi più tardi |
| Codex parte lentamente | la prima richiesta della quota può durare circa mezzo minuto |
| Alcune pagine non lette | rilancia lo stesso comando; se succede ancora, abbassa `-n` |

Per altri problemi apri una [segnalazione](https://github.com/gcerretani/antenati/issues), senza includere chiavi API.

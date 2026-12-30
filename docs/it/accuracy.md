---
description: "Quanto è precisa la ricerca di cognomi con l’IA nei registri manoscritti italiani: metodo, prova su 80 registri del 1808-1905, risultati per Claude, Codex e OpenRouter, limiti."
---

# Come funziona la ricerca e quanto è precisa

*Rapporto tecnico, dicembre 2026. Giovanni Cerretani, autore di Antenati. Non è un articolo sottoposto a revisione scientifica.*

## In sintesi

Antenati cerca un cognome nelle pagine manoscritte in due passaggi: un modello di intelligenza artificiale segnala le pagine in cui gli sembra di vederlo, poi un lettore che **non sa quale cognome si cerca** le trascrive da capo. Il confronto fra i cognomi avviene sul tuo computer.

Prova su 80 pagine di 80 registri italiani del 1808-1905, con 141 cognomi citati in un albero genealogico già compilato:

- **quando un cognome è confermato, è quasi sempre scritto lì:** dal 97,6% al 100% delle conferme, secondo il servizio;
- **non tutti i cognomi vengono trovati:** ne è confermato dal 70% al 79%, e segnalato in qualche modo dall'83% all'88%. Sono valori per difetto, perché circa 17 dei 141 non sembrano scritti su quella pagina;
- **un cognome non trovato può esserci lo stesso.**

Su un campione pubblico più facile, 57 foto di un registro di matrimoni del 1892-1929, ne è confermato [dall'84% al 93%](#su-un-campione-pubblico).

## Il problema

I registri di stato civile sono in gran parte immagini senza indice dei nomi. Trascriverli per intero con l'IA non basta: i cognomi sono la parte che i modelli sbagliano di più, perché tendono a sostituire una grafia rara con una più comune. Chiedere «c'è Rossi in questa pagina?» trova di più, ma ha il difetto opposto: il modello tende a rispondere di sì.

In una prova preliminare su 340 pagine del 1808-1854 c'erano 89 falsi già noti. Un secondo modello a cui veniva detto il cognome da verificare ne ha confermati di nuovo 7. Un lettore a cui non veniva detto ne ha confermato 1. Da qui la scelta della rilettura alla cieca.

## Il metodo

1. **Prima lettura.** Ogni pagina viene inviata intera con l'elenco dei cognomi. Il modello risponde solo con quelli che vede, certi o dubbi. Con OpenRouter la leggono due modelli economici, che si lasciano sfuggire nomi diversi.
2. **Cognomi civetta.** Con OpenRouter i cognomi cercati sono mescolati ad altri. Chi cerca un cognome solo riceve così molte meno segnalazioni inutili.
3. **Rilettura alla cieca.** Le sole pagine segnalate vengono trascritte atto per atto: persone, ruoli, date. Il modello non riceve i cognomi cercati. Con OpenRouter, se il cognome non risulta, la pagina viene riletta divisa in tre fasce.
4. **Confronto sul computer.** Le grafie equivalenti contano come uguali: doppie, `j` e `i`, s lunga (`Rofsi` per `Rossi`), vocale finale.
5. **Tre esiti.** *Confermato* se la rilettura contiene il cognome. *Lettura simile* se la differenza è piccola, di solito una lettera. *Da controllare* se lo ha visto solo la prima lettura. Nessuna segnalazione viene scartata, e le pagine non lette sono elencate a parte.

![Con i cognomi civetta le pagine segnalate scendono da 188 a 71 in quattro registri](images/decoys.svg)

| Registro di nati | Segnalate senza civette | Con le civette | Pagine giuste segnalate |
|---|---|---|---|
| 1854 | 39 | 14 | 2 su 2 |
| 1862 | 26 | 7 | 3 su 3 |
| 1890 | 61 | 22 | 2 su 2 |
| 1902 | 62 | 28 | 2 su 2 |

## La prova

- **Pagine:** 80, una da ciascuno di 80 registri diversi del Portale Antenati, dal 1808 al 1905. Una prova precedente sulle stesse pagine ha guidato la scelta del secondo lettore di OpenRouter, quindi il suo risultato può essere un po’ ottimistico.
- **Cognomi presenti:** 141, che l'albero cita con un collegamento a quella pagina.
- **Altri cognomi:** 960 coppie pagina-cognome, fino a 12 per pagina, prese dallo stesso albero. Servono a contare le conferme sbagliate.
- **Controllo a vista:** l'albero non registra testimoni e padrini, quindi una conferma non citata può essere giusta. L'autore ha guardato sulle immagini tutte le 37 diverse: 33 sono scritte davvero, 2 no, 2 non si capiscono.
- **Data e modelli:** 26 dicembre 2026. `claude`: Sonnet 5.6. `codex`: gpt-6.2-sol. `openrouter`: Gemini 3.1 Flash-Lite e Muse Ember 1.1 per la prima lettura, Gemini 3.8 Flash per la rilettura. Le istruzioni sono le stesse di Antenati 8.

## Risultati

### Quanti cognomi trova

![Esito dei 141 cognomi citati per ciascun servizio](images/accuracy.svg)

| Servizio | Confermati | Simili | Da controllare | Mai segnalati | Confermati, intervallo al 95% |
|---|---|---|---|---|---|
| `claude` | 111 (79%) | 5 | 3 | 22 | 71-85% |
| `codex` | 100 (71%) | 6 | 11 | 24 | 63-78% |
| `openrouter` | 98 (70%) | 10 | 16 | 17 | 61-77% |

Riguardando i mancati di una prova precedente, circa 17 cognomi non sembravano scritti sulla pagina: mogli indicate senza cognome, atti che continuano altrove. Per 7 è una deduzione, non un controllo sull'immagine. Senza di loro `claude` confermerebbe circa il 90% dei cognomi.

`openrouter` è quello che ne perde di meno, ma ne lascia di più da controllare a occhio. I servizi si completano: 117 cognomi su 141 sono confermati da almeno uno dei tre, 86 da tutti.

### Quanto ci si può fidare di una conferma

| Servizio | Conferme | Scritte sulla pagina | Precisione | Intervallo al 95% |
|---|---|---|---|---|
| `claude` | 139 | 139 | 100% | 97,3-100% |
| `codex` | 130 | 128 | 98,5% | 94,6-99,6% |
| `openrouter` | 126 | 123 | 97,6% | 93,2-99,2% |

I casi che non si capiscono sono contati come errori. Le conferme di cognomi citati sono considerate giuste senza un nuovo controllo.

**In un registro qualunque la precisione può essere più bassa.** Qui quasi ogni pagina contiene almeno uno dei cognomi cercati. Se il cognome è raro contano di più gli errori sulle pagine in cui non c'è: al massimo 3 conferme sbagliate su circa 930 coppie, cioè lo 0,3%. Su un registro di 200 pagine vuol dire in media meno di una conferma sbagliata per cognome.

### Su registri interi

Cinque registri di nati fra il 1850 e il 1902, 791 pagine, un solo cognome, 11 pagine con nati di quella famiglia. `claude` le ha confermate tutte; una versione precedente della combinazione `openrouter`, senza civette e senza secondo lettore, 9 su 11. Nessuna delle due ha confermato nati sbagliati.

### Su un campione pubblico

57 foto del registro dei matrimoni 1892-1929 della parrocchia di Cerasomma (Lucca), pubblicate con un indice degli sposi da [ItalianParishRecords.org](https://www.italianparishrecords.org/search-by-region/toscana/lucca/cerasomma). Sono foto fatte con il telefono, a doppia pagina, di una grafia leggibile. Su ognuna sono stati cercati gli sposi dell'indice, 295 in tutto, e 12 cognomi italiani comuni che nell'indice non compaiono, 684 in tutto. La prova è del 30 dicembre 2026.

| Servizio | Confermati | Simili | Da controllare | Mai segnalati | Confermati, intervallo al 95% | Cognomi assenti confermati |
|---|---|---|---|---|---|---|
| `claude` | 273 (93%) | 10 | 2 | 10 | 89-95% | 0 su 684 |
| `openrouter` | 249 (84%) | 20 | 22 | 4 | 80-88% | 1 su 684 |

- L'indice ha qualche refuso, che qui conta come cognome non trovato: anche questi valori sono per difetto.
- La conferma sbagliata è un nome di battesimo preso per cognome: `Bruno`, in un registro che scrive prima il cognome.
- La precisione sugli altri cognomi non si può calcolare, perché l'indice non elenca testimoni e genitori.
- Lo stesso campione era già servito a confrontare i modelli, quindi il risultato può essere un po' ottimistico.

### Tempi e costi

Una pagina ha richiesto in media 12 secondi con `claude` e 27 con `openrouter`, che ne legge più d'una insieme. La prova con `openrouter` sulle 80 pagine è costata 0,89 USD ai prezzi di dicembre 2026, perché quasi tutte erano da rileggere. Dal 1° gennaio 2027 il modello che rilegge costa il doppio: la stessa prova costerebbe circa 1,70 USD. Per una ricerca normale vedi [costi e limiti](services.md#costi-e-limiti).

## Errori tipici

- **Scrittura sbiadita, tabelle fitte e pagine ruotate** sono la causa più comune dei nomi persi.
- **Cognomi vicini:** una lettera di differenza può essere una variante, una lettura sbagliata o un'altra famiglia. Per questo stanno a parte.
- **Nomi di battesimo che sono anche cognomi,** come `Bruno`: possono essere confermati per sbaglio.
- **S lunga letta come t:** `Bassi` può diventare `Basti`.
- **Inchiostro che traspare** dal foglio dietro, soprattutto sulle copertine.

## Limiti della prova

- I registri sono in gran parte toscani, e quelli della prova principale vengono da un solo albero. In altre regioni, e nei registri parrocchiali in latino, i risultati possono essere diversi.
- 141 cognomi sono pochi: gli intervalli al 95% dei tre servizi si sovrappongono in parte.
- Il controllo a vista è di una sola persona, l'autore del programma, che vedeva le letture dei modelli.
- La prova misura se il cognome è scritto sulla pagina, non se nome, ruolo e data sono trascritti bene.
- I modelli cambiano, anche mantenendo lo stesso nome. Questi numeri valgono per quelli indicati.
- Il campione principale viene da un albero privato e non è pubblicato. Dall'esterno si può ripetere solo la prova sul campione pubblico, che non comprende `codex`.

## Impatto sul portale

Con le impostazioni predefinite, ogni pagina è richiesta intera e a dimensione originale. Secondo la [documentazione di Cantaloupe](https://cantaloupe-project.github.io/manual/5.0/caching.html), il server di immagini usato dal portale, le immagini intere e non modificate sono trasmesse senza elaborazione. Ritagli e ridimensionamenti vanno invece calcolati, se non sono già in cache.

Il programma scarica due pagine alla volta, salvo diversa scelta dell'utente, e solo i registri indicati. Ricerche e riletture usano poi la copia sul computer, senza altre richieste al portale. L'effetto complessivo sul server non è stato misurato: chi scarica un registro intero può trasferire più dati di chi ne guarda poche pagine.

## In pratica

- Guarda sempre l'immagine: anche una conferma dice solo che il cognome è scritto lì, non che la persona sia quella giusta.
- Non saltare i risultati *simili* e *da controllare*.
- Se il cognome dovrebbe esserci e non risulta, prova un altro servizio o cerca il cognome del coniuge.

Come si legge l'elenco dei risultati è spiegato in [Capire i risultati](search.md). Il codice, con le istruzioni date ai modelli, è [su GitHub](https://github.com/gcerretani/antenati/tree/master/src/antenati/search).

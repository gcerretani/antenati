---
description: "Come cercare un cognome nei registri di stato civile scritti a mano con Antenati, e che cosa significano i risultati confermati, simili e da controllare."
---

# Cercare cognomi

`antenati` cerca uno o più cognomi nelle pagine di un registro che hai già scaricato e ti dice **quali pagine guardare**: la lettura definitiva resta tua. Nell'app parti da **Cerca cognomi**; qui trovi i comandi equivalenti.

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

`--locate` individua anche il punto della pagina in cui è scritto il cognome. Nel terminale non si vede: serve all'app, che evidenzia i nomi, e ai programmi che leggono il JSON (`places`). La posizione è approssimativa e allunga la ricerca di circa 10 secondi per pagina segnalata.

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

---
description: "Ricerche genealogiche nei registri italiani con Claude Code, Codex o un altro agente IA: skill, richieste di esempio, costi e limiti."
---

# Ricerche con un agente IA

Un agente come Claude Code o Codex può usare `antenati` da solo: scarica i registri che gli indichi, cerca i cognomi, apre le immagini, confronta gli atti e ti consegna un resoconto con le fonti. Tu fissi la domanda e i limiti.

## Preparazione

1. [Installa Antenati](install.md) con il comando per il terminale, e controlla che `antenati check` indichi almeno un servizio pronto.
2. Installa le skill. Sono due: `antenati` insegna i comandi, `genealogy-research` il metodo.

    === "Claude Code"

        ```text
        /plugin marketplace add gcerretani/antenati
        /plugin install antenati@antenati
        ```

    === "Codex e altri agenti"

        Copia le due cartelle dentro [`skills`](https://github.com/gcerretani/antenati/tree/master/skills) nella cartella `.agents/skills` del progetto, o in quella della tua cartella utente.

3. Apri l'agente in una cartella dedicata alla ricerca, per esempio `famiglia-puccinelli`: lì terrà registri e appunti.

## Che cosa può fare, e che cosa no

| Fa l'agente | Resta a te |
|---|---|
| dire quale registro serve: archivio, comune, tipo di atto, anni | trovarlo sul portale e dargli l'indirizzo |
| scaricarlo, cercare i cognomi, riprendere dopo un'interruzione | decidere chi legge le pagine e quanto spendere |
| leggere gli atti e confrontarli | dire l'ultima parola sulle persone |
| annotare i risultati con il motivo | correggere: i tuoi giudizi restano distinti dai suoi |

`antenati` non cerca nel portale e un agente non deve scorrerlo in automatico.

## Prompt di esempio

Adattali con i tuoi nomi. Funzionano meglio con una domanda sola, i fatti certi e un limite.

### Trovare un atto

```text
Nel registro https://antenati.cultura.gov.it/ark:/12657/an_ua19944535/w9DWR8x
cerca il matrimonio tra una persona di cognome Puccinelli e una di cognome Convalle.
Usa il mio abbonamento Claude. Prima dimmi quante pagine invieresti.
Quando lo trovi, apri l'immagine e trascrivi l'atto, segnando con [...] ciò che non leggi.
```

### Risalire di una generazione

```text
Questo è l'atto di matrimonio dei miei trisavoli: cartella viareggio-1836, pagina 42.
Leggilo, ricava età, genitori e luoghi di nascita, e dimmi quali registri mi servono
per trovare le due nascite: archivio, comune e anni. Io li cerco sul portale e ti do
gli indirizzi, poi continui tu. Non più di 100 pagine per registro senza chiedermelo.
```

### Ricostruire una famiglia

```text
Nei registri di nascita di Viareggio che ho già scaricato trova tutti i figli di
Giuseppe Puccinelli e Maria Convalle. Cerca entrambi i cognomi: mi interessano gli atti
in cui compaiono tutti e due. Fai una tabella con nome, data, pagina, link e quanto sei
sicuro, e segnala gli anni che mancano.
```

### Controllare i risultati dubbi

```text
Guarda con "antenati results" i risultati non ancora giudicati di viareggio-1807.
Per ognuno apri l'immagine, leggi l'atto e annota il tuo giudizio con il motivo.
Non inviare altre pagine. Alla fine mostrami solo quelli su cui hai un dubbio.
```

### Una ricerca lunga, senza di te

```text
Cerca Puccinelli e Convalle in tutti i miei registri della provincia di Lucca.
Fai prima un passaggio veloce, poi la ricerca completa solo dove serve.
Usa Codex e fermati se la quota sta per finire: riprendi quando si rinnova.
Tieni aggiornato research.md. Domattina voglio trovare: che cosa hai trovato,
che cosa hai escluso e perché, che cosa manca.
```

### Mettere alla prova una conclusione

```text
Penso che il Giovanni Puccinelli nato nel 1809 sia lo stesso che si sposa nel 1836.
Cerca di dimostrare che ho torto: omonimi, età che non tornano, un atto di morte.
Dimmi che cosa lo prova, che cosa lo contraddice e quale atto toglierebbe il dubbio.
```

## Costi e consenso

Le pagine escono dal tuo computer solo quando l'agente lancia una ricerca. Le skill gli chiedono di dirti prima destinatario, numero di pagine e costo; se vuoi lasciarlo lavorare da solo, dagli un limite preciso, come negli esempi. Con OpenRouter resta comunque attivo il tetto di `--max-cost`. Oltre alle ricerche, l'agente consuma il proprio abbonamento quando apre le immagini.

Non scrivere mai una chiave API nella conversazione: salvala tu con `antenati key save`.

## Fidarsi, ma controllare

- Apri i link: ogni affermazione deve portare a una pagina.
- Diffida delle risposte senza dubbi: un buon resoconto distingue ciò che è provato, probabile e solo possibile.
- «Non trovato» vuol dire non visto in quelle pagine, non che la persona non ci sia.

## Per chi scrive programmi

Ogni comando accetta `--format json` e risponde con un solo oggetto, anche in caso di errore. I codici di uscita e i campi sono in [Riga di comando](cli.md) e nella [skill `antenati`](https://github.com/gcerretani/antenati/blob/master/skills/antenati/SKILL.md).

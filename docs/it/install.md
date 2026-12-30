---
description: "Installare Antenati su Windows, macOS o Linux, o con pip, per scaricare i registri del Portale Antenati e cercarvi i cognomi."
---

# Installare Antenati

Scarica il file per il tuo sistema dall'[ultima versione pubblicata](https://github.com/gcerretani/antenati/releases/latest). Contiene l'app e il comando `antenati`: non serve Python.

=== "Windows"

    1. Scarica `Antenati-…-windows-x64-setup.exe` e aprilo.
    2. Segui le istruzioni. Non serve la password di amministratore.
    3. Apri **Antenati** dal menu Start.

    Per usare anche il terminale, scegli **Usa anche il comando "antenati" nel terminale** durante l'installazione.

    !!! note "Se compare «PC protetto da Windows»"
        Il programma non ha ancora una firma digitale. Se il file viene dalla pagina ufficiale qui sopra, scegli **Ulteriori informazioni** e poi **Esegui comunque**.

    Funziona con Windows 10 e 11. Se manca Microsoft Edge WebView2, che serve a disegnare la finestra, viene installato da solo.

=== "macOS"

    1. Scarica `Antenati-…-macos-arm64.dmg` e aprilo.
    2. Trascina **Antenati** nella cartella **Applicazioni**.
    3. Apri Antenati.

    !!! note "Se macOS blocca l'apertura"
        Il programma non è ancora autenticato da Apple. Apri **Impostazioni di Sistema → Privacy e sicurezza**, scendi fino al messaggio su Antenati e premi **Apri comunque**.

    Servono un Mac con processore Apple e macOS 13 o successivo. Per il terminale crea un collegamento:

    ```bash
    sudo ln -s /Applications/Antenati.app/Contents/MacOS/antenati /usr/local/bin/antenati
    ```

=== "Linux"

    **Debian 12, Ubuntu 22.04, Mint 21 o successivi:** scarica il file `.deb` e installalo.

    ```bash
    sudo apt install ./antenati_*_all.deb
    ```

    **Altre distribuzioni:** usa `pip`, nella scheda accanto.

=== "pip"

    Con Python 3.10 o successivo:

    ```bash
    pip install antenati
    ```

    Installa il comando `antenati` e l'app, che si apre con `antenati-gui`.

    Per tenerlo separato dagli altri programmi Python usa [pipx](https://pipx.pypa.io/) o [uv](https://docs.astral.sh/uv/): `uv tool install antenati`. Su Linux l'app richiede anche Qt: `pip install "antenati[qt]"`. Se la finestra non si apre, su Debian e Ubuntu installa anche `sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0`.

## Aggiornare

L'app e il comando avvisano quando esce una versione nuova. Scarica e installa la nuova sopra la vecchia: registri, risultati e giudizi restano. Con pip: `pip install --upgrade antenati`.

Il controllo contatta GitHub; per spegnerlo imposta la variabile d'ambiente `ANTENATI_NO_UPDATE_CHECK=1`.

## Verificare il file scaricato

Ogni versione ha un file `SHA256SUMS`. Confrontalo con il file scaricato:

```bash
certutil -hashfile Antenati-…-setup.exe SHA256   # Windows
shasum -a 256 Antenati-….dmg                     # macOS
sha256sum -c SHA256SUMS --ignore-missing         # Linux
```

Dalla versione 8.0 puoi anche verificare che il file sia stato costruito da GitHub a partire dal codice di questo progetto. Serve [GitHub CLI](https://cli.github.com/), con un account GitHub:

```bash
gh attestation verify Antenati-…-setup.exe --repo gcerretani/antenati
```

Questa prova non toglie gli avvisi di Windows e macOS alla prima apertura.

## Disinstallare

Su Windows usa **Impostazioni → App**: ti viene chiesto se eliminare anche elenco, risultati e giudizi. Su macOS sposta Antenati nel cestino; su Linux usa `sudo apt remove antenati`. Le immagini scaricate non vengono mai toccate; dove sono i dati è scritto in [Problemi e privacy](problems.md#privacy).

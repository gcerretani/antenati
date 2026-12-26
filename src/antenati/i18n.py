# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal interface localisation for the CLI and GUI.

Catalogs are plain dicts keyed by the English source string, so no build
step or data files are needed (the PyInstaller one-file build keeps working
unchanged). Only user-interface strings are translated: exception messages
raised by the download core stay in English so they remain searchable in
bug reports, and CLI keywords (``resume``, ``full``, ...) are never
translated.

The language is detected once, lazily, from ``ANTENATI_LANG``, the POSIX
locale environment variables and finally the operating system settings.
"""

from __future__ import annotations

import locale
import os
import subprocess
import sys

SUPPORTED = ('en', 'it', 'fr', 'es')
DEFAULT_LANGUAGE = 'en'

_current: str | None = None


def _normalize(value: str | None) -> str | None:
    """Map a locale name (``it_IT.UTF-8``, ``fr-CA``, ``Italian_Italy``) to a supported code."""
    if not value:
        return None
    value = value.strip().lower()
    if value in {'c', 'posix'}:
        return None
    code = value.replace('-', '_').split('.')[0].split('@')[0].split('_')[0]
    if code in SUPPORTED:
        return code
    # Windows-style names returned by locale.getlocale(), e.g. 'Italian_Italy'.
    for name, lang in (('english', 'en'), ('italian', 'it'), ('french', 'fr'), ('spanish', 'es')):
        if value.startswith(name):
            return lang
    return None


def _windows_language() -> str | None:
    try:
        import ctypes

        lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        return None
    return _normalize(locale.windows_locale.get(lcid))


def _macos_language() -> str | None:
    try:
        result = subprocess.run(['defaults', 'read', '-g', 'AppleLocale'], capture_output=True, text=True, timeout=2, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return _normalize(result.stdout)


def detect_language() -> str:
    """Return the best supported language code for the current user."""
    override = os.environ.get('ANTENATI_LANG')
    if override:
        return _normalize(override) or DEFAULT_LANGUAGE

    # POSIX precedence: LANGUAGE (a colon-separated list), LC_ALL, LC_MESSAGES, LANG.
    for var in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        raw = os.environ.get(var)
        if not raw:
            continue
        for candidate in raw.split(':'):
            lang = _normalize(candidate)
            if lang:
                return lang
        if var != 'LANGUAGE':
            # An explicit but unsupported locale (e.g. de_DE) means English.
            return DEFAULT_LANGUAGE

    if sys.platform == 'win32':
        lang = _windows_language()
    elif sys.platform == 'darwin':
        lang = _macos_language()
    else:
        lang = None
    if lang is None:
        try:
            lang = _normalize(locale.getlocale()[0])
        except ValueError:
            lang = None
    return lang or DEFAULT_LANGUAGE


def set_language(lang: str | None) -> None:
    """Force a language (``None`` re-runs detection on next use)."""
    global _current
    _current = _normalize(lang) if lang else None


def get_language() -> str:
    global _current
    if _current is None:
        _current = detect_language()
    return _current


def _(message: str, /, **kwargs: object) -> str:
    """Translate ``message`` into the current language, then ``str.format`` it with ``kwargs``."""
    translated = CATALOGS.get(get_language(), {}).get(message, message)
    return translated.format(**kwargs) if kwargs else translated


# fmt: off
# ruff: noqa: E501 (translated catalog entries are kept on one line each)
_IT: dict[str, str] = {
    # Shared
    'Download image galleries from the Portale Antenati': 'Scarica le gallerie di immagini dal Portale Antenati',
    'Support this project': 'Sostieni il progetto',
    'Check for updates': 'Cerca aggiornamenti',
    'installed: {installed}': 'installata: {installed}',
    'If you installed antenati with pip, update it with:': 'Se hai installato antenati con pip, aggiornalo con:',
    'Latest release: {latest}\nInstalled version: {installed}': 'Ultima versione: {latest}\nVersione installata: {installed}',
    'Could not check for updates. Please try again later.': 'Impossibile cercare aggiornamenti. Riprova più tardi.',
    'Version {version} is available': 'È disponibile la versione {version}',
    'Update…': 'Aggiorna…',
    'Version {version} is available. Open its download page?': 'È disponibile la versione {version}. Aprire la pagina di download?',
    'Version {version} is available. If you installed antenati with pip, update it with:\n\n{command}\n\nOpen the release page?': 'È disponibile la versione {version}. Se hai installato antenati con pip, aggiornalo con:\n\n{command}\n\nAprire la pagina della versione?',
    'Gallery or manifest URL': 'URL della galleria o del manifest',
    'Loading register metadata…': 'Caricamento dei metadati del registro…',
    'Existing output': 'Destinazione esistente',
    'Download complete': 'Download completato',
    'Download cancelled': 'Download annullato',
    'Download incomplete': 'Download incompleto',
    'Download': 'Scarica',
    'Error': 'Errore',
    # GUI
    'File': 'File',
    'Portale Antenati Website': 'Sito del Portale Antenati',
    'Project Website': 'Sito del progetto',
    'About': 'Informazioni',
    'Download options': 'Opzioni di download',
    'Size (px)': 'Dimensione (px)',
    'Maximum size': 'Dimensione massima',
    'First page': 'Prima pagina',
    'Zero-based index': 'Indice a partire da 0',
    'Last page': 'Ultima pagina',
    'Exclusive; leave empty for all remaining pages': 'Esclusa; lascia vuoto per tutte le pagine restanti',
    'Workers': 'Download paralleli',
    'Concurrent image downloads': 'Immagini scaricate contemporaneamente',
    'Filenames': 'Nomi dei file',
    'Include archive/image IDs': 'Includi ID di archivio e immagine',
    'Existing files': 'File esistenti',
    'Verified resume is recommended when reusing a destination': 'Se riusi una destinazione è consigliato «resume» (ripresa verificata)',
    'Destination': 'Destinazione',
    'Save in': 'Salva in',
    'Change…': 'Cambia…',
    'Create a separate folder for each register (recommended)': 'Crea una cartella separata per ogni registro (consigliato)',
    'Register folder': 'Cartella del registro',
    'Will be determined from metadata': 'Verrà determinata dai metadati',
    '(same as Save in)': '(uguale a «Salva in»)',
    'Cancel': 'Annulla',
    'Ready': 'Pronto',
    'Open folder': 'Apri cartella',
    'Folder unavailable': 'Cartella non disponibile',
    'The destination folder does not exist yet.': 'La cartella di destinazione non esiste ancora.',
    'The destination already contains files.\n\nYes: resume and verify existing downloads (recommended)\nNo: choose another action\nCancel: stop':
        'La destinazione contiene già dei file.\n\nSì: riprendi e verifica i download esistenti (consigliato)\nNo: scegli un\'altra azione\nAnnulla: interrompi',
    'Overwrite planned files?\n\nYes: overwrite\nNo: skip verified files and refuse ambiguous files\nCancel: stop':
        'Sovrascrivere i file previsti?\n\nSì: sovrascrivi\nNo: salta i file verificati e rifiuta quelli ambigui\nAnnulla: interrompi',
    'Please enter a valid URL.': 'Inserisci un URL valido.',
    'Resolving…': 'Risoluzione…',
    'Cancelling…': 'Annullamento…',
    'Preparing output…': 'Preparazione della destinazione…',
    'Planning download…': 'Pianificazione del download…',
    'Downloading {completed}/{total} pages…': 'Download di {completed}/{total} pagine…',
    'Downloaded {completed}, reused {skipped}. New data: {size}\n\nSaved to:\n{output}':
        'Scaricate {completed}, riutilizzate {skipped}. Nuovi dati: {size}\n\nSalvate in:\n{output}',
    'Completed {completed}/{expected}; failed {failed}.\n{details}': 'Completate {completed}/{expected}; fallite {failed}.\n{details}',
    'Cancelled': 'Annullato',
    'Download cancelled after {completed}/{expected} pages.': 'Download annullato dopo {completed}/{expected} pagine.',
    'Download failed': 'Download non riuscito',
    'Enter a gallery URL to preview the register.': "Inserisci l'URL di una galleria per vedere l'anteprima del registro.",
    # CLI
    'URL of the gallery page or its IIIF manifest': 'URL della pagina della galleria o del suo manifest IIIF',
    'Image size in pixels; 0 means full size': 'Dimensione dell\'immagine in pixel; 0 indica la dimensione massima',
    'Maximum number of concurrent download workers (--nthreads is a deprecated alias)':
        'Numero massimo di download paralleli (--nthreads è un alias deprecato)',
    'First image to download': 'Prima immagine da scaricare',
    'Exclusive end index: first image NOT to download': 'Indice finale escluso: prima immagine da NON scaricare',
    'Include archive and image IDs in saved file names': 'Includi gli ID di archivio e immagine nei nomi dei file',
    'Exact output directory (default: generated archive directory)': 'Cartella di destinazione esatta (predefinita: generata dall\'archivio)',
    'How to handle an existing output directory': 'Come gestire una cartella di destinazione già esistente',
    'Show the resolved download plan without writing image files': 'Mostra il piano di download senza scrivere immagini',
    'Output format: text or machine-readable JSON': 'Formato di output: testo o JSON leggibile da programmi',
    'Show version and exit': 'Mostra la versione ed esci',
    'Increase logging verbosity; repeat for DEBUG logging and full tracebacks': 'Aumenta il dettaglio dei log; ripeti per il livello DEBUG e i traceback completi',
    'URL is required with --format json.': 'L\'URL è obbligatorio con --format json.',
    'URL is required outside an interactive terminal.': 'L\'URL è obbligatorio fuori da un terminale interattivo.',
    'Output directory already exists and is not empty: {directory}. Choose an explicit --existing policy when using --format json.':
        'La cartella di destinazione esiste già e non è vuota: {directory}. Con --format json scegli una politica --existing esplicita.',
    'Policy': 'Politica',
    'Choose one of: resume, overwrite, skip, cancel.': 'Scegli tra: resume, overwrite, skip, cancel.',
    'Value must be >= {minimum}.': 'Il valore deve essere >= {minimum}.',
    'Pages [all/range]': 'Pagine [all/range]',
    'First image (0-based)': 'Prima immagine (da 0)',
    'Last image (exclusive)': 'Ultima immagine (esclusa)',
    'Image size [full/3000/2000/1000/custom]': 'Dimensione immagine [full/3000/2000/1000/custom]',
    'Image size in pixels': 'Dimensione immagine in pixel',
    'Choose full, 3000, 2000, 1000, or custom.': 'Scegli full, 3000, 2000, 1000 o custom.',
    'image size': 'dimensione immagine',
    'Output directory': 'Cartella di destinazione',
    'Start download?': 'Avviare il download?',
    'Cancelled by user.': 'Annullato dall\'utente.',
    'Downloading': 'Download',
    'Register': 'Registro',
    '{count} pages': '{count} pagine',
    'Verify and reuse valid downloads': 'Verifica e riusa i download validi',
    'recommended': 'consigliato',
    'Download again and replace planned files': 'Scarica di nuovo e sostituisci i file previsti',
    'Reuse verified files; refuse ambiguous existing files': 'Riusa i file verificati; rifiuta i file esistenti ambigui',
    'Stop without changing the directory': 'Interrompi senza modificare la cartella',
    'full resolution': 'risoluzione massima',
    '{count} workers': '{count} download paralleli',
    'Output': 'Destinazione',
    'Pages': 'Pagine',
    'Size': 'Dimensione',
    'Download plan': 'Piano di download',
    'Label': 'Etichetta',
    'Canvas / source': 'Canvas / sorgente',
    'Downloaded': 'Scaricate',
    'Reused': 'Riutilizzate',
    'Failed': 'Fallite',
    'Written': 'Scritti',
    'Failures': 'Errori',
    'Error: {message}': 'Errore: {message}',
    # Search
    'API key for {service} (neither shown nor saved)': 'Chiave API per {service} (non verrà mostrata né salvata)',
    'Add --yes to send the pages without being asked for confirmation.': 'Aggiungi --yes per inviare le pagine senza conferma.',
    'Asking for the list of models…': "Richiesta dell'elenco dei modelli…",
    'Choose a model that can read images.': 'Scegli un modello in grado di leggere immagini.',
    'Confirmed': 'Confermati',
    'Continue?': 'Continuare?',
    'Cost': 'Costo',
    'Environment variable that holds the API key': "Variabile d'ambiente che contiene la chiave API",
    'Folder with the page images': 'Cartella con le immagini delle pagine',
    'List the models a service offers for "antenati search"': 'Elenca i modelli offerti da un servizio per "antenati search"',
    'Maximum number of pages read at the same time': 'Numero massimo di pagine lette contemporaneamente',
    'Model': 'Modello',
    'Pages read: {count}. Never seen: {names}. They may have been missed.': 'Pagine lette: {count}. Mai visti: {names}. Potrebbero essere sfuggiti.',
    'Only these pages, counted from 1, such as 18,40-45': 'Solo queste pagine, contate da 1, per esempio 18,40-45',
    'Page': 'Pagina',
    'Pages NOT read ({count}): {pages}': 'Pagine NON lette ({count}): {pages}',
    'Read by': 'Lette da',
    'Results saved to {path}': 'Risultati salvati in {path}',
    'Run the same command again to complete the search: the answers already received are not paid for twice.': 'Rilancia lo stesso comando per completare la ricerca: le risposte già ricevute non si pagano due volte.',
    'Save the results to this .json or .csv file': 'Salva i risultati in questo file .json o .csv',
    'Search stopped: {reason}': 'Ricerca interrotta: {reason}',
    'Search surnames in the pages of a downloaded register, using AI models that read handwriting': 'Cerca cognomi nelle pagine di un registro scaricato, con modelli di IA che leggono la scrittura a mano',
    'Searching': 'Ricerca',
    'Send the pages without asking for confirmation': 'Invia le pagine senza chiedere conferma',
    'Sent to': 'Inviate a',
    'Show pages, recipient and estimated cost without sending anything': 'Mostra pagine, destinatario e costo stimato senza inviare nulla',
    'Similar readings, perhaps another surname': 'Letture simili, forse un altro cognome',
    'Spending limit reached: raise it with --max-cost.': 'Raggiunto il tetto di spesa: per alzarlo usa --max-cost.',
    'Spending limit': 'Tetto di spesa',
    'Spent: {cost}': 'Speso: {cost}',
    'Stop when this many USD have been spent': 'Si ferma dopo aver speso questa cifra in USD',
    'Stopping: waiting for the pages already sent. Press Ctrl+C again to quit now.': 'Interruzione: attendo le pagine già inviate. Premi di nuovo Ctrl+C per uscire subito.',
    'Surname search': 'Ricerca di cognomi',
    'Surnames to search for; quote those with a space, such as "De Luca"': 'Cognomi da cercare; metti tra virgolette quelli con uno spazio, come "De Luca"',
    'Surnames': 'Cognomi',
    'The API key is missing: put it in the environment variable {name}.': "Manca la chiave API: mettila nella variabile d'ambiente {name}.",
    'The environment variable {name} is missing or empty.': "La variabile d'ambiente {name} manca o è vuota.",
    'The file name must end in .json or .csv.': 'Il nome del file deve finire in .json o .csv.',
    'The folder {folder} does not exist.': 'La cartella {folder} non esiste.',
    'There are no images in {folder}.': 'Non ci sono immagini in {folder}.',
    'To check by eye': 'Da controllare a occhio',
    'Warning': 'Attenzione',
    'Was it useful? Support the project': 'Ti è stato utile? Sostieni il progetto',
    'What was read': 'Che cosa è stato letto',
    'Who reads the pages: openrouter, claude, codex or ollama, and optionally the model': 'Chi legge le pagine: openrouter, claude, codex o ollama, ed eventualmente il modello',
    'about {search} to search, plus {reading} for each page to read again': 'circa {search} per cercare, più {reading} per ogni pagina da rileggere',
    'at least {cost}: the service does not report every price': 'almeno {cost}: il servizio non dichiara tutti i prezzi',
    'charged to your API account, because {name} is set': 'addebitato al tuo account API, perché è impostata {name}',
    'close reading: {text}': 'lettura vicina: {text}',
    'no price per page: it uses the quota of your subscription, and pauses at {limit}': 'nessun prezzo a pagina: usa la quota del tuo abbonamento (soglia di pausa: {limit})',
    'no. {number}': 'n. {number}',
    'nobody: the pages stay on this computer': 'nessuno: le pagine restano su questo computer',
    'none: the models run on this computer': 'nessuno: i modelli girano su questo computer',
    'seen as "{text}", not found when reading again': 'visto come "{text}", non ritrovato rileggendo',
    'seen as "{text}", not read again': 'visto come "{text}", non riletto',
    'seen as "{text}", perhaps a cover': 'visto come "{text}", forse una copertina',
    'this model was never measured: it may miss more names': 'questo modello non è mai stato misurato: potrebbe perdere più nomi',
    'unknown for this model': 'sconosciuto per questo modello',
    'used by default': 'usato in automatico',
    'with {people}': 'con {people}',
    '{recipient}: the page images leave this computer': '{recipient}: le immagini delle pagine escono da questo computer',
    '{surname}, page {page}': '{surname}, pagina {page}',
    '(folder not found)': '(cartella non trovata)',
    'Check whether the services that read the pages are ready, without sending anything': 'Controlla se i servizi che leggono le pagine sono pronti, senza inviare nulla',
    'Checking…': 'Controllo…',
    'List the registers downloaded or searched on this computer': 'Elenca i registri scaricati o cercati su questo computer',
    'No registers yet: download one with "antenati URL", or search a folder of images.': 'Ancora nessun registro: scaricane uno con "antenati URL", o cerca in una cartella di immagini.',
    'No results to show.': 'Nessun risultato da mostrare.',
    'Only the results that nobody has marked yet': 'Solo i risultati che nessuno ha ancora segnato',
    'Only these results; repeat for more than one': "Solo questi risultati; ripeti per indicarne più d'uno",
    'Only these surnames': 'Solo questi cognomi',
    'Only this range of pages, counted from 1, such as 20-40': 'Solo questo intervallo di pagine, contate da 1, per esempio 20-40',
    'Other commands, each with its own --help: {commands}': 'Altri comandi, ciascuno con il suo --help: {commands}',
    'Results': 'Risultati',
    'Results, by the ID shown by search and results': "Risultati, con l'ID mostrato da search e results",
    'Show again what was found in a register, over all its searches': 'Mostra di nuovo che cosa è stato trovato in un registro, in tutte le ricerche',
    'Use either --pages or --first and --last.': 'Usa --pages oppure --first e --last.',
    'When a subscription is almost used up, wait for its renewal or stop': 'Quando un abbonamento è quasi esaurito, aspetta il rinnovo o fermati',
    'Who decides: each has its own mark. Default: user in a terminal, agent otherwise': 'Chi decide: ognuno ha il proprio segno. Predefinito: user in un terminale, altrimenti agent',
    'Why, in a few words': 'Perché, in poche parole',
    'With --format json, report each page on stderr as a line of JSON': 'Con --format json, segnala ogni pagina su stderr come riga JSON',
    'Write down whether results are the person you look for': 'Annota se i risultati sono la persona che cerchi',
    'Write one range of pages counted from 1, such as 20-40.': 'Scrivi un solo intervallo di pagine contate da 1, per esempio 20-40.',
    'agent': 'agente',
    'credit left: {cost}': 'credito rimasto: {cost}',
    'default: all': 'predefinito: tutti',
    'it is the right person': 'è la persona giusta',
    'not ready': 'non pronto',
    'not the right person': 'non è la persona giusta',
    'quota used: {used}, renewed at {time}': 'quota usata: {used}, rinnovo il {time}',
    'ready': 'pronto',
    'subscription almost used up; it is renewed at {time}': 'abbonamento quasi esaurito; si rinnova il {time}',
    'to see again': 'da rivedere',
    'yes: right person; no: wrong; later: to see again; clear: remove the mark': 'yes: persona giusta; no: sbagliata; later: da rivedere; clear: togli il segno',
    'you': 'tu',
    '{confirmed} confirmed, {similar} similar, {to_check} to check': '{confirmed} confermati, {similar} simili, {to_check} da controllare',
}

_FR: dict[str, str] = {
    # Shared
    'Download image galleries from the Portale Antenati': 'Téléchargez les galeries d\'images du Portale Antenati',
    'Support this project': 'Soutenir le projet',
    'Check for updates': 'Rechercher des mises à jour',
    'installed: {installed}': 'installée : {installed}',
    'If you installed antenati with pip, update it with:': 'Si vous avez installé antenati avec pip, mettez-le à jour avec :',
    'Latest release: {latest}\nInstalled version: {installed}': 'Dernière version : {latest}\nVersion installée : {installed}',
    'Could not check for updates. Please try again later.': 'Impossible de rechercher des mises à jour. Réessayez plus tard.',
    'Version {version} is available': 'La version {version} est disponible',
    'Update…': 'Mettre à jour…',
    'Version {version} is available. Open its download page?': 'La version {version} est disponible. Ouvrir sa page de téléchargement ?',
    'Version {version} is available. If you installed antenati with pip, update it with:\n\n{command}\n\nOpen the release page?': 'La version {version} est disponible. Si vous avez installé antenati avec pip, mettez-le à jour avec :\n\n{command}\n\nOuvrir la page de la version ?',
    'Gallery or manifest URL': 'URL de la galerie ou du manifeste',
    'Loading register metadata…': 'Chargement des métadonnées du registre…',
    'Existing output': 'Destination existante',
    'Download complete': 'Téléchargement terminé',
    'Download cancelled': 'Téléchargement annulé',
    'Download incomplete': 'Téléchargement incomplet',
    'Download': 'Télécharger',
    'Error': 'Erreur',
    # GUI
    'File': 'Fichier',
    'Portale Antenati Website': 'Site du Portale Antenati',
    'Project Website': 'Site du projet',
    'About': 'À propos',
    'Download options': 'Options de téléchargement',
    'Size (px)': 'Taille (px)',
    'Maximum size': 'Taille maximale',
    'First page': 'Première page',
    'Zero-based index': 'Index à partir de 0',
    'Last page': 'Dernière page',
    'Exclusive; leave empty for all remaining pages': 'Exclue ; laisser vide pour toutes les pages restantes',
    'Workers': 'Téléchargements parallèles',
    'Concurrent image downloads': 'Images téléchargées simultanément',
    'Filenames': 'Noms de fichiers',
    'Include archive/image IDs': 'Inclure les ID d\'archive et d\'image',
    'Existing files': 'Fichiers existants',
    'Verified resume is recommended when reusing a destination': 'La reprise vérifiée (« resume ») est recommandée pour réutiliser une destination',
    'Destination': 'Destination',
    'Save in': 'Enregistrer dans',
    'Change…': 'Modifier…',
    'Create a separate folder for each register (recommended)': 'Créer un dossier distinct pour chaque registre (recommandé)',
    'Register folder': 'Dossier du registre',
    'Will be determined from metadata': 'Sera déterminé à partir des métadonnées',
    '(same as Save in)': '(identique à « Enregistrer dans »)',
    'Cancel': 'Annuler',
    'Ready': 'Prêt',
    'Open folder': 'Ouvrir le dossier',
    'Folder unavailable': 'Dossier indisponible',
    'The destination folder does not exist yet.': 'Le dossier de destination n\'existe pas encore.',
    'The destination already contains files.\n\nYes: resume and verify existing downloads (recommended)\nNo: choose another action\nCancel: stop':
        'La destination contient déjà des fichiers.\n\nOui : reprendre et vérifier les téléchargements existants (recommandé)\nNon : choisir une autre action\nAnnuler : arrêter',
    'Overwrite planned files?\n\nYes: overwrite\nNo: skip verified files and refuse ambiguous files\nCancel: stop':
        'Écraser les fichiers prévus ?\n\nOui : écraser\nNon : ignorer les fichiers vérifiés et refuser les fichiers ambigus\nAnnuler : arrêter',
    'Please enter a valid URL.': 'Veuillez saisir une URL valide.',
    'Resolving…': 'Résolution…',
    'Cancelling…': 'Annulation…',
    'Preparing output…': 'Préparation de la destination…',
    'Planning download…': 'Planification du téléchargement…',
    'Downloading {completed}/{total} pages…': 'Téléchargement de {completed}/{total} pages…',
    'Downloaded {completed}, reused {skipped}. New data: {size}\n\nSaved to:\n{output}':
        'Téléchargées : {completed}, réutilisées : {skipped}. Nouvelles données : {size}\n\nEnregistrées dans :\n{output}',
    'Completed {completed}/{expected}; failed {failed}.\n{details}': 'Terminées {completed}/{expected} ; échecs {failed}.\n{details}',
    'Cancelled': 'Annulé',
    'Download cancelled after {completed}/{expected} pages.': 'Téléchargement annulé après {completed}/{expected} pages.',
    'Download failed': 'Échec du téléchargement',
    'Enter a gallery URL to preview the register.': "Saisissez l'URL d'une galerie pour afficher un aperçu du registre.",
    # CLI
    'URL of the gallery page or its IIIF manifest': 'URL de la page de la galerie ou de son manifeste IIIF',
    'Image size in pixels; 0 means full size': 'Taille de l\'image en pixels ; 0 signifie taille maximale',
    'Maximum number of concurrent download workers (--nthreads is a deprecated alias)':
        'Nombre maximal de téléchargements parallèles (--nthreads est un alias obsolète)',
    'First image to download': 'Première image à télécharger',
    'Exclusive end index: first image NOT to download': 'Index de fin exclu : première image à NE PAS télécharger',
    'Include archive and image IDs in saved file names': 'Inclure les ID d\'archive et d\'image dans les noms de fichiers',
    'Exact output directory (default: generated archive directory)': 'Dossier de destination exact (par défaut : généré à partir de l\'archive)',
    'How to handle an existing output directory': 'Comment gérer un dossier de destination existant',
    'Show the resolved download plan without writing image files': 'Afficher le plan de téléchargement sans écrire d\'images',
    'Output format: text or machine-readable JSON': 'Format de sortie : texte ou JSON lisible par machine',
    'Show version and exit': 'Afficher la version et quitter',
    'Increase logging verbosity; repeat for DEBUG logging and full tracebacks': 'Augmenter la verbosité des journaux ; répéter pour le niveau DEBUG et les traces complètes',
    'URL is required with --format json.': 'L\'URL est obligatoire avec --format json.',
    'URL is required outside an interactive terminal.': 'L\'URL est obligatoire hors d\'un terminal interactif.',
    'Output directory already exists and is not empty: {directory}. Choose an explicit --existing policy when using --format json.':
        'Le dossier de destination existe déjà et n\'est pas vide : {directory}. Avec --format json, choisissez une politique --existing explicite.',
    'Policy': 'Politique',
    'Choose one of: resume, overwrite, skip, cancel.': 'Choisissez parmi : resume, overwrite, skip, cancel.',
    'Value must be >= {minimum}.': 'La valeur doit être >= {minimum}.',
    'Pages [all/range]': 'Pages [all/range]',
    'First image (0-based)': 'Première image (à partir de 0)',
    'Last image (exclusive)': 'Dernière image (exclue)',
    'Image size [full/3000/2000/1000/custom]': 'Taille de l\'image [full/3000/2000/1000/custom]',
    'Image size in pixels': 'Taille de l\'image en pixels',
    'Choose full, 3000, 2000, 1000, or custom.': 'Choisissez full, 3000, 2000, 1000 ou custom.',
    'image size': 'taille de l\'image',
    'Output directory': 'Dossier de destination',
    'Start download?': 'Démarrer le téléchargement ?',
    'Cancelled by user.': 'Annulé par l\'utilisateur.',
    'Downloading': 'Téléchargement',
    'Register': 'Registre',
    '{count} pages': '{count} pages',
    'Verify and reuse valid downloads': 'Vérifier et réutiliser les téléchargements valides',
    'recommended': 'recommandé',
    'Download again and replace planned files': 'Télécharger à nouveau et remplacer les fichiers prévus',
    'Reuse verified files; refuse ambiguous existing files': 'Réutiliser les fichiers vérifiés ; refuser les fichiers existants ambigus',
    'Stop without changing the directory': 'Arrêter sans modifier le dossier',
    'full resolution': 'résolution maximale',
    '{count} workers': '{count} téléchargements parallèles',
    'Output': 'Destination',
    'Pages': 'Pages',
    'Size': 'Taille',
    'Download plan': 'Plan de téléchargement',
    'Label': 'Libellé',
    'Canvas / source': 'Canvas / source',
    'Downloaded': 'Téléchargées',
    'Reused': 'Réutilisées',
    'Failed': 'Échecs',
    'Written': 'Écrit',
    'Failures': 'Échecs',
    'Error: {message}': 'Erreur : {message}',
    # Search
    'API key for {service} (neither shown nor saved)': 'Clé API pour {service} (ni affichée ni enregistrée)',
    'Add --yes to send the pages without being asked for confirmation.': 'Ajoutez --yes pour envoyer les pages sans confirmation.',
    'Asking for the list of models…': 'Demande de la liste des modèles…',
    'Choose a model that can read images.': 'Choisissez un modèle capable de lire des images.',
    'Confirmed': 'Confirmés',
    'Continue?': 'Continuer ?',
    'Cost': 'Coût',
    'Environment variable that holds the API key': "Variable d'environnement contenant la clé API",
    'Folder with the page images': 'Dossier contenant les images des pages',
    'List the models a service offers for "antenati search"': 'Lister les modèles proposés par un service pour « antenati search »',
    'Maximum number of pages read at the same time': 'Nombre maximal de pages lues en même temps',
    'Model': 'Modèle',
    'Pages read: {count}. Never seen: {names}. They may have been missed.': 'Pages lues : {count}. Jamais vus : {names}. Ils ont pu échapper à la lecture.',
    'Only these pages, counted from 1, such as 18,40-45': 'Seulement ces pages, comptées à partir de 1, par exemple 18,40-45',
    'Page': 'Page',
    'Pages NOT read ({count}): {pages}': 'Pages NON lues ({count}) : {pages}',
    'Read by': 'Lues par',
    'Results saved to {path}': 'Résultats enregistrés dans {path}',
    'Run the same command again to complete the search: the answers already received are not paid for twice.': 'Relancez la même commande pour terminer la recherche : les réponses déjà reçues ne sont pas payées deux fois.',
    'Save the results to this .json or .csv file': 'Enregistrer les résultats dans ce fichier .json ou .csv',
    'Search stopped: {reason}': 'Recherche interrompue : {reason}',
    'Search surnames in the pages of a downloaded register, using AI models that read handwriting': "Rechercher des noms de famille dans les pages d'un registre téléchargé, avec des modèles d'IA qui lisent l'écriture manuscrite",
    'Searching': 'Recherche',
    'Send the pages without asking for confirmation': 'Envoyer les pages sans demander de confirmation',
    'Sent to': 'Envoyées à',
    'Show pages, recipient and estimated cost without sending anything': 'Afficher les pages, le destinataire et le coût estimé sans rien envoyer',
    'Similar readings, perhaps another surname': 'Lectures similaires, peut-être un autre nom',
    'Spending limit reached: raise it with --max-cost.': 'Plafond de dépense atteint : augmentez-le avec --max-cost.',
    'Spending limit': 'Plafond de dépense',
    'Spent: {cost}': 'Dépensé : {cost}',
    'Stop when this many USD have been spent': "S'arrêter après avoir dépensé ce montant en USD",
    'Stopping: waiting for the pages already sent. Press Ctrl+C again to quit now.': 'Arrêt : attente des pages déjà envoyées. Appuyez à nouveau sur Ctrl+C pour quitter immédiatement.',
    'Surname search': 'Recherche de noms',
    'Surnames to search for; quote those with a space, such as "De Luca"': 'Noms à rechercher ; mettez entre guillemets ceux qui contiennent une espace, comme "De Luca"',
    'Surnames': 'Noms',
    'The API key is missing: put it in the environment variable {name}.': "La clé API est absente : placez-la dans la variable d'environnement {name}.",
    'The environment variable {name} is missing or empty.': "La variable d'environnement {name} est absente ou vide.",
    'The file name must end in .json or .csv.': 'Le nom du fichier doit se terminer par .json ou .csv.',
    'The folder {folder} does not exist.': "Le dossier {folder} n'existe pas.",
    'There are no images in {folder}.': "Il n'y a aucune image dans {folder}.",
    'To check by eye': "À vérifier à l'œil",
    'Warning': 'Attention',
    'Was it useful? Support the project': 'Cela vous a été utile ? Soutenez le projet',
    'What was read': 'Ce qui a été lu',
    'Who reads the pages: openrouter, claude, codex or ollama, and optionally the model': 'Qui lit les pages : openrouter, claude, codex ou ollama, et éventuellement le modèle',
    'about {search} to search, plus {reading} for each page to read again': 'environ {search} pour la recherche, plus {reading} par page à relire',
    'at least {cost}: the service does not report every price': "au moins {cost} : le service n'indique pas tous les prix",
    'charged to your API account, because {name} is set': 'facturé à votre compte API, car {name} est définie',
    'close reading: {text}': 'lecture proche : {text}',
    'no price per page: it uses the quota of your subscription, and pauses at {limit}': 'pas de prix par page : utilise le quota de votre abonnement et se met en pause à {limit}',
    'no. {number}': 'n° {number}',
    'nobody: the pages stay on this computer': 'personne : les pages restent sur cet ordinateur',
    'none: the models run on this computer': "aucun : les modèles s'exécutent sur cet ordinateur",
    'seen as "{text}", not found when reading again': 'vu comme "{text}", non retrouvé à la relecture',
    'seen as "{text}", not read again': 'vu comme "{text}", non relu',
    'seen as "{text}", perhaps a cover': 'vu comme "{text}", peut-être une couverture',
    'this model was never measured: it may miss more names': "ce modèle n'a jamais été évalué : il peut manquer plus de noms",
    'unknown for this model': 'inconnu pour ce modèle',
    'used by default': 'utilisé par défaut',
    'with {people}': 'avec {people}',
    '{recipient}: the page images leave this computer': '{recipient} : les images des pages quittent cet ordinateur',
    '{surname}, page {page}': '{surname}, page {page}',
    '(folder not found)': '(dossier introuvable)',
    'Check whether the services that read the pages are ready, without sending anything': 'Vérifier si les services qui lisent les pages sont prêts, sans rien envoyer',
    'Checking…': 'Vérification…',
    'List the registers downloaded or searched on this computer': 'Lister les registres téléchargés ou parcourus sur cet ordinateur',
    'No registers yet: download one with "antenati URL", or search a folder of images.': 'Aucun registre pour le moment : téléchargez-en un avec "antenati URL", ou cherchez dans un dossier d\'images.',
    'No results to show.': 'Aucun résultat à afficher.',
    'Only the results that nobody has marked yet': "Seulement les résultats que personne n'a encore marqués",
    'Only these results; repeat for more than one': 'Seulement ces résultats ; répéter pour en indiquer plusieurs',
    'Only these surnames': 'Seulement ces noms',
    'Only this range of pages, counted from 1, such as 20-40': 'Seulement cet intervalle de pages, comptées à partir de 1, par exemple 20-40',
    'Other commands, each with its own --help: {commands}': 'Autres commandes, chacune avec son --help : {commands}',
    'Results': 'Résultats',
    'Results, by the ID shown by search and results': "Résultats, avec l'ID affiché par search et results",
    'Show again what was found in a register, over all its searches': 'Afficher à nouveau ce qui a été trouvé dans un registre, toutes recherches confondues',
    'Use either --pages or --first and --last.': 'Utilisez soit --pages, soit --first et --last.',
    'When a subscription is almost used up, wait for its renewal or stop': "Quand un abonnement est presque épuisé, attendre son renouvellement ou s'arrêter",
    'Who decides: each has its own mark. Default: user in a terminal, agent otherwise': 'Qui décide : chacun a sa propre marque. Par défaut : user dans un terminal, sinon agent',
    'Why, in a few words': 'Pourquoi, en quelques mots',
    'With --format json, report each page on stderr as a line of JSON': 'Avec --format json, signaler chaque page sur stderr par une ligne JSON',
    'Write down whether results are the person you look for': 'Noter si les résultats sont la personne recherchée',
    'Write one range of pages counted from 1, such as 20-40.': 'Écrivez un seul intervalle de pages comptées à partir de 1, par exemple 20-40.',
    'agent': 'agent',
    'credit left: {cost}': 'crédit restant : {cost}',
    'default: all': 'par défaut : tous',
    'it is the right person': "c'est la bonne personne",
    'not ready': 'pas prêt',
    'not the right person': "ce n'est pas la bonne personne",
    'quota used: {used}, renewed at {time}': 'quota utilisé : {used}, renouvelé le {time}',
    'ready': 'prêt',
    'subscription almost used up; it is renewed at {time}': 'abonnement presque épuisé ; il est renouvelé le {time}',
    'to see again': 'à revoir',
    'yes: right person; no: wrong; later: to see again; clear: remove the mark': 'yes : bonne personne ; no : mauvaise ; later : à revoir ; clear : retirer la marque',
    'you': 'vous',
    '{confirmed} confirmed, {similar} similar, {to_check} to check': '{confirmed} confirmés, {similar} similaires, {to_check} à vérifier',
}

_ES: dict[str, str] = {
    # Shared
    'Download image galleries from the Portale Antenati': 'Descarga las galerías de imágenes del Portale Antenati',
    'Support this project': 'Apoya el proyecto',
    'Check for updates': 'Buscar actualizaciones',
    'installed: {installed}': 'instalada: {installed}',
    'If you installed antenati with pip, update it with:': 'Si instalaste antenati con pip, actualízalo con:',
    'Latest release: {latest}\nInstalled version: {installed}': 'Última versión: {latest}\nVersión instalada: {installed}',
    'Could not check for updates. Please try again later.': 'No se pudieron buscar actualizaciones. Inténtalo más tarde.',
    'Version {version} is available': 'La versión {version} está disponible',
    'Update…': 'Actualizar…',
    'Version {version} is available. Open its download page?': 'La versión {version} está disponible. ¿Abrir su página de descarga?',
    'Version {version} is available. If you installed antenati with pip, update it with:\n\n{command}\n\nOpen the release page?': 'La versión {version} está disponible. Si instalaste antenati con pip, actualízalo con:\n\n{command}\n\n¿Abrir la página de la versión?',
    'Gallery or manifest URL': 'URL de la galería o del manifiesto',
    'Loading register metadata…': 'Cargando los metadatos del registro…',
    'Existing output': 'Destino existente',
    'Download complete': 'Descarga completada',
    'Download cancelled': 'Descarga cancelada',
    'Download incomplete': 'Descarga incompleta',
    'Download': 'Descargar',
    'Error': 'Error',
    # GUI
    'File': 'Archivo',
    'Portale Antenati Website': 'Sitio del Portale Antenati',
    'Project Website': 'Sitio del proyecto',
    'About': 'Acerca de',
    'Download options': 'Opciones de descarga',
    'Size (px)': 'Tamaño (px)',
    'Maximum size': 'Tamaño máximo',
    'First page': 'Primera página',
    'Zero-based index': 'Índice desde 0',
    'Last page': 'Última página',
    'Exclusive; leave empty for all remaining pages': 'Excluida; deja vacío para todas las páginas restantes',
    'Workers': 'Descargas paralelas',
    'Concurrent image downloads': 'Imágenes descargadas simultáneamente',
    'Filenames': 'Nombres de archivo',
    'Include archive/image IDs': 'Incluir ID de archivo e imagen',
    'Existing files': 'Archivos existentes',
    'Verified resume is recommended when reusing a destination': 'Se recomienda la reanudación verificada («resume») al reutilizar un destino',
    'Destination': 'Destino',
    'Save in': 'Guardar en',
    'Change…': 'Cambiar…',
    'Create a separate folder for each register (recommended)': 'Crear una carpeta separada para cada registro (recomendado)',
    'Register folder': 'Carpeta del registro',
    'Will be determined from metadata': 'Se determinará a partir de los metadatos',
    '(same as Save in)': '(igual que «Guardar en»)',
    'Cancel': 'Cancelar',
    'Ready': 'Listo',
    'Open folder': 'Abrir carpeta',
    'Folder unavailable': 'Carpeta no disponible',
    'The destination folder does not exist yet.': 'La carpeta de destino aún no existe.',
    'The destination already contains files.\n\nYes: resume and verify existing downloads (recommended)\nNo: choose another action\nCancel: stop':
        'El destino ya contiene archivos.\n\nSí: reanudar y verificar las descargas existentes (recomendado)\nNo: elegir otra acción\nCancelar: detener',
    'Overwrite planned files?\n\nYes: overwrite\nNo: skip verified files and refuse ambiguous files\nCancel: stop':
        '¿Sobrescribir los archivos previstos?\n\nSí: sobrescribir\nNo: omitir los archivos verificados y rechazar los ambiguos\nCancelar: detener',
    'Please enter a valid URL.': 'Introduce una URL válida.',
    'Resolving…': 'Resolviendo…',
    'Cancelling…': 'Cancelando…',
    'Preparing output…': 'Preparando el destino…',
    'Planning download…': 'Planificando la descarga…',
    'Downloading {completed}/{total} pages…': 'Descargando {completed}/{total} páginas…',
    'Downloaded {completed}, reused {skipped}. New data: {size}\n\nSaved to:\n{output}':
        'Descargadas {completed}, reutilizadas {skipped}. Datos nuevos: {size}\n\nGuardadas en:\n{output}',
    'Completed {completed}/{expected}; failed {failed}.\n{details}': 'Completadas {completed}/{expected}; fallidas {failed}.\n{details}',
    'Cancelled': 'Cancelado',
    'Download cancelled after {completed}/{expected} pages.': 'Descarga cancelada tras {completed}/{expected} páginas.',
    'Download failed': 'La descarga ha fallado',
    'Enter a gallery URL to preview the register.': 'Introduce la URL de una galería para ver una vista previa del registro.',
    # CLI
    'URL of the gallery page or its IIIF manifest': 'URL de la página de la galería o de su manifiesto IIIF',
    'Image size in pixels; 0 means full size': 'Tamaño de la imagen en píxeles; 0 significa tamaño máximo',
    'Maximum number of concurrent download workers (--nthreads is a deprecated alias)':
        'Número máximo de descargas paralelas (--nthreads es un alias obsoleto)',
    'First image to download': 'Primera imagen que descargar',
    'Exclusive end index: first image NOT to download': 'Índice final excluido: primera imagen que NO descargar',
    'Include archive and image IDs in saved file names': 'Incluir los ID de archivo e imagen en los nombres de archivo',
    'Exact output directory (default: generated archive directory)': 'Carpeta de destino exacta (por defecto: generada a partir del archivo)',
    'How to handle an existing output directory': 'Cómo gestionar una carpeta de destino existente',
    'Show the resolved download plan without writing image files': 'Mostrar el plan de descarga sin escribir imágenes',
    'Output format: text or machine-readable JSON': 'Formato de salida: texto o JSON legible por máquina',
    'Show version and exit': 'Mostrar la versión y salir',
    'Increase logging verbosity; repeat for DEBUG logging and full tracebacks': 'Aumentar el detalle de los registros; repetir para el nivel DEBUG y trazas completas',
    'URL is required with --format json.': 'La URL es obligatoria con --format json.',
    'URL is required outside an interactive terminal.': 'La URL es obligatoria fuera de un terminal interactivo.',
    'Output directory already exists and is not empty: {directory}. Choose an explicit --existing policy when using --format json.':
        'La carpeta de destino ya existe y no está vacía: {directory}. Con --format json elige una política --existing explícita.',
    'Policy': 'Política',
    'Choose one of: resume, overwrite, skip, cancel.': 'Elige entre: resume, overwrite, skip, cancel.',
    'Value must be >= {minimum}.': 'El valor debe ser >= {minimum}.',
    'Pages [all/range]': 'Páginas [all/range]',
    'First image (0-based)': 'Primera imagen (desde 0)',
    'Last image (exclusive)': 'Última imagen (excluida)',
    'Image size [full/3000/2000/1000/custom]': 'Tamaño de imagen [full/3000/2000/1000/custom]',
    'Image size in pixels': 'Tamaño de imagen en píxeles',
    'Choose full, 3000, 2000, 1000, or custom.': 'Elige full, 3000, 2000, 1000 o custom.',
    'image size': 'tamaño de imagen',
    'Output directory': 'Carpeta de destino',
    'Start download?': '¿Iniciar la descarga?',
    'Cancelled by user.': 'Cancelado por el usuario.',
    'Downloading': 'Descargando',
    'Register': 'Registro',
    '{count} pages': '{count} páginas',
    'Verify and reuse valid downloads': 'Verificar y reutilizar las descargas válidas',
    'recommended': 'recomendado',
    'Download again and replace planned files': 'Descargar de nuevo y reemplazar los archivos previstos',
    'Reuse verified files; refuse ambiguous existing files': 'Reutilizar los archivos verificados; rechazar los existentes ambiguos',
    'Stop without changing the directory': 'Detener sin modificar la carpeta',
    'full resolution': 'resolución máxima',
    '{count} workers': '{count} descargas paralelas',
    'Output': 'Destino',
    'Pages': 'Páginas',
    'Size': 'Tamaño',
    'Download plan': 'Plan de descarga',
    'Label': 'Etiqueta',
    'Canvas / source': 'Canvas / origen',
    'Downloaded': 'Descargadas',
    'Reused': 'Reutilizadas',
    'Failed': 'Fallidas',
    'Written': 'Escrito',
    'Failures': 'Errores',
    'Error: {message}': 'Error: {message}',
    # Search
    'API key for {service} (neither shown nor saved)': 'Clave API de {service} (no se mostrará ni se guardará)',
    'Add --yes to send the pages without being asked for confirmation.': 'Añade --yes para enviar las páginas sin confirmación.',
    'Asking for the list of models…': 'Solicitando la lista de modelos…',
    'Choose a model that can read images.': 'Elige un modelo capaz de leer imágenes.',
    'Confirmed': 'Confirmados',
    'Continue?': '¿Continuar?',
    'Cost': 'Coste',
    'Environment variable that holds the API key': 'Variable de entorno que contiene la clave API',
    'Folder with the page images': 'Carpeta con las imágenes de las páginas',
    'List the models a service offers for "antenati search"': 'Listar los modelos que ofrece un servicio para "antenati search"',
    'Maximum number of pages read at the same time': 'Número máximo de páginas leídas a la vez',
    'Model': 'Modelo',
    'Pages read: {count}. Never seen: {names}. They may have been missed.': 'Páginas leídas: {count}. Nunca vistos: {names}. Podrían haberse pasado por alto.',
    'Only these pages, counted from 1, such as 18,40-45': 'Solo estas páginas, contadas desde 1, por ejemplo 18,40-45',
    'Page': 'Página',
    'Pages NOT read ({count}): {pages}': 'Páginas NO leídas ({count}): {pages}',
    'Read by': 'Leídas por',
    'Results saved to {path}': 'Resultados guardados en {path}',
    'Run the same command again to complete the search: the answers already received are not paid for twice.': 'Repite el mismo comando para completar la búsqueda: las respuestas ya recibidas no se pagan dos veces.',
    'Save the results to this .json or .csv file': 'Guardar los resultados en este archivo .json o .csv',
    'Search stopped: {reason}': 'Búsqueda interrumpida: {reason}',
    'Search surnames in the pages of a downloaded register, using AI models that read handwriting': 'Buscar apellidos en las páginas de un registro descargado, con modelos de IA que leen la escritura a mano',
    'Searching': 'Buscando',
    'Send the pages without asking for confirmation': 'Enviar las páginas sin pedir confirmación',
    'Sent to': 'Enviadas a',
    'Show pages, recipient and estimated cost without sending anything': 'Mostrar páginas, destinatario y coste estimado sin enviar nada',
    'Similar readings, perhaps another surname': 'Lecturas similares, quizá otro apellido',
    'Spending limit reached: raise it with --max-cost.': 'Límite de gasto alcanzado: auméntalo con --max-cost.',
    'Spending limit': 'Límite de gasto',
    'Spent: {cost}': 'Gastado: {cost}',
    'Stop when this many USD have been spent': 'Detenerse tras gastar esta cantidad en USD',
    'Stopping: waiting for the pages already sent. Press Ctrl+C again to quit now.': 'Deteniendo: esperando las páginas ya enviadas. Pulsa Ctrl+C otra vez para salir ya.',
    'Surname search': 'Búsqueda de apellidos',
    'Surnames to search for; quote those with a space, such as "De Luca"': 'Apellidos que buscar; pon entre comillas los que llevan espacio, como "De Luca"',
    'Surnames': 'Apellidos',
    'The API key is missing: put it in the environment variable {name}.': 'Falta la clave API: ponla en la variable de entorno {name}.',
    'The environment variable {name} is missing or empty.': 'La variable de entorno {name} falta o está vacía.',
    'The file name must end in .json or .csv.': 'El nombre del archivo debe terminar en .json o .csv.',
    'The folder {folder} does not exist.': 'La carpeta {folder} no existe.',
    'There are no images in {folder}.': 'No hay imágenes en {folder}.',
    'To check by eye': 'Para revisar a ojo',
    'Warning': 'Atención',
    'Was it useful? Support the project': '¿Te ha sido útil? Apoya el proyecto',
    'What was read': 'Lo que se ha leído',
    'Who reads the pages: openrouter, claude, codex or ollama, and optionally the model': 'Quién lee las páginas: openrouter, claude, codex u ollama y, si se quiere, el modelo',
    'about {search} to search, plus {reading} for each page to read again': 'unos {search} por buscar, más {reading} por cada página que releer',
    'at least {cost}: the service does not report every price': 'al menos {cost}: el servicio no indica todos los precios',
    'charged to your API account, because {name} is set': 'se cobra a tu cuenta de API, porque {name} está definida',
    'close reading: {text}': 'lectura cercana: {text}',
    'no price per page: it uses the quota of your subscription, and pauses at {limit}': 'sin precio por página: usa la cuota de tu suscripción y hace una pausa al {limit}',
    'no. {number}': 'n.º {number}',
    'nobody: the pages stay on this computer': 'nadie: las páginas se quedan en este ordenador',
    'none: the models run on this computer': 'ninguno: los modelos se ejecutan en este ordenador',
    'seen as "{text}", not found when reading again': 'visto como "{text}", no encontrado al releer',
    'seen as "{text}", not read again': 'visto como "{text}", no releído',
    'seen as "{text}", perhaps a cover': 'visto como "{text}", quizá una cubierta',
    'this model was never measured: it may miss more names': 'este modelo nunca se ha evaluado: puede pasar por alto más nombres',
    'unknown for this model': 'desconocido para este modelo',
    'used by default': 'usado por defecto',
    'with {people}': 'con {people}',
    '{recipient}: the page images leave this computer': '{recipient}: las imágenes de las páginas salen de este ordenador',
    '{surname}, page {page}': '{surname}, página {page}',
    '(folder not found)': '(carpeta no encontrada)',
    'Check whether the services that read the pages are ready, without sending anything': 'Comprobar si los servicios que leen las páginas están listos, sin enviar nada',
    'Checking…': 'Comprobando…',
    'List the registers downloaded or searched on this computer': 'Listar los registros descargados o consultados en este ordenador',
    'No registers yet: download one with "antenati URL", or search a folder of images.': 'Aún no hay registros: descarga uno con "antenati URL", o busca en una carpeta de imágenes.',
    'No results to show.': 'No hay resultados que mostrar.',
    'Only the results that nobody has marked yet': 'Solo los resultados que nadie ha marcado aún',
    'Only these results; repeat for more than one': 'Solo estos resultados; repetir para indicar más de uno',
    'Only these surnames': 'Solo estos apellidos',
    'Only this range of pages, counted from 1, such as 20-40': 'Solo este intervalo de páginas, contadas desde 1, por ejemplo 20-40',
    'Other commands, each with its own --help: {commands}': 'Otros comandos, cada uno con su --help: {commands}',
    'Results': 'Resultados',
    'Results, by the ID shown by search and results': 'Resultados, con el ID que muestran search y results',
    'Show again what was found in a register, over all its searches': 'Mostrar de nuevo lo encontrado en un registro, en todas sus búsquedas',
    'Use either --pages or --first and --last.': 'Usa --pages o bien --first y --last.',
    'When a subscription is almost used up, wait for its renewal or stop': 'Cuando una suscripción está casi agotada, esperar su renovación o parar',
    'Who decides: each has its own mark. Default: user in a terminal, agent otherwise': 'Quién decide: cada uno tiene su propia marca. Por defecto: user en un terminal, si no agent',
    'Why, in a few words': 'Por qué, en pocas palabras',
    'With --format json, report each page on stderr as a line of JSON': 'Con --format json, informar de cada página en stderr con una línea JSON',
    'Write down whether results are the person you look for': 'Anotar si los resultados son la persona que buscas',
    'Write one range of pages counted from 1, such as 20-40.': 'Escribe un solo intervalo de páginas contadas desde 1, por ejemplo 20-40.',
    'agent': 'agente',
    'credit left: {cost}': 'crédito restante: {cost}',
    'default: all': 'por defecto: todos',
    'it is the right person': 'es la persona correcta',
    'not ready': 'no está listo',
    'not the right person': 'no es la persona correcta',
    'quota used: {used}, renewed at {time}': 'cuota usada: {used}, se renueva el {time}',
    'ready': 'listo',
    'subscription almost used up; it is renewed at {time}': 'suscripción casi agotada; se renueva el {time}',
    'to see again': 'por revisar',
    'yes: right person; no: wrong; later: to see again; clear: remove the mark': 'yes: persona correcta; no: equivocada; later: por revisar; clear: quitar la marca',
    'you': 'tú',
    '{confirmed} confirmed, {similar} similar, {to_check} to check': '{confirmed} confirmados, {similar} similares, {to_check} por comprobar',
}
# fmt: on

CATALOGS: dict[str, dict[str, str]] = {'it': _IT, 'fr': _FR, 'es': _ES}

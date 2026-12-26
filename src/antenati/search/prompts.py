# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""Instructions and JSON schemas sent to the models.

They are in Italian like the registers, and the recipes were measured with these exact words:
changing them invalidates the measurements.
"""

from __future__ import annotations

SYSTEM = (
    'Sei un paleografo esperto di registri italiani di stato civile e parrocchiali '
    "(secoli XVII-XX), in italiano e latino. Leggi solo ciò che vedi nell'immagine. "
    'Non correggere né normalizzare le grafie: trascrivi il cognome esattamente come è scritto. '
    'Se una lettera è incerta, indicalo abbassando la confidenza e proponendo letture alternative. '
    'Se una parola è illeggibile, dillo invece di indovinare. Rispondi solo con JSON valido.'
)

# Screening: the model lists only the surnames it finds, so the answer costs few tokens.
SEARCH_COMPACT_INSTRUCTIONS = """Cognomi da cercare in questa immagine: {targets}
Elenca SOLO quelli che compaiono, anche con grafia diversa, abbreviati, latinizzati o al femminile/plurale. \
Ometti quelli assenti. status: "present" se sicuro, "uncertain" se non puoi escluderlo. \
written_as: la grafia vista. Non segnalare cognomi solo simili. Se nessuno compare: {{"found": []}}"""

SEARCH_COMPACT_SCHEMA = {
    'type': 'object',
    'properties': {
        'found': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'query': {'type': 'string'},
                    'status': {'type': 'string', 'enum': ['present', 'uncertain']},
                    'written_as': {'type': 'string'},
                },
                'required': ['query', 'status', 'written_as'],
                'additionalProperties': False,
            },
        }
    },
    'required': ['found'],
    'additionalProperties': False,
}

# Blind reading: the model transcribes the records WITHOUT being told which surname is wanted.
# One text line per record instead of nested objects: far fewer output tokens.
RECORDS_INSTRUCTIONS = """Trascrivi gli atti di questa pagina di registro: una riga per ogni atto, riga di tabella o \
persona censita, dall'alto in basso, senza saltarne. Formato di ogni riga:
numero | data | evento | ruolo: Cognome, Nome; ruolo: Cognome, Nome; ...
- numero d'atto o di riga; data dell'evento (quando è nato, morto o si è sposato), non quella in cui l'atto è stato \
registrato: "addì 3 maggio ... del dì primo del corrente mese" è il 1 maggio. Sciogli "detto", "idem", "ieri", \
"decorso mese" e i mesi abbreviati. Se la data dell'evento non c'è, scrivi quella dell'atto seguita da (atto)
- evento: nascita, matrimonio, morte, pubblicazione, censimento, indice o altro
- tutte le persone nominate, anche genitori, coniugi, testimoni, compari e comari. Ruoli: nato, padre, madre, sposo, \
sposa, defunto, coniuge, testimone, compare, ufficiale, altro
- un atto può cominciare in fondo alla facciata sinistra e finire in cima alla destra: è un atto solo. Le note a margine \
accanto alla sua fine sono sue, non dell'atto precedente: il coniuge di una nota va nell'atto a cui la nota appartiene
Cognome e nome come sono scritti, senza correggere né indovinare; metti ? per ciò che manca o non si legge \
(per esempio il padre senza cognome scritto: "padre: ?, Luigi"). Ignora la scrittura che traspare dal retro.
La copertina di un fascicolo che porta nomi di persone vale come un atto. Se la pagina è vuota, o è un frontespizio senza \
nomi di persone: {"lines": []}"""

RECORDS_SCHEMA = {
    'type': 'object',
    'properties': {'lines': {'type': 'array', 'items': {'type': 'string'}}},
    'required': ['lines'],
    'additionalProperties': False,
}

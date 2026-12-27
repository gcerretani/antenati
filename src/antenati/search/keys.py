# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
"""API keys: from the environment, or from the credential store of the operating system if the user chose to save them there.

They are never written in a file of antenati.
"""

from __future__ import annotations

import logging
import os

from antenati.errors import InputError

from .recipes import KEY_VARIABLES

STORE = 'antenati'
logger = logging.getLogger(__name__)


def find(service: str) -> tuple[str, str] | None:
    """The key of a service and where it was: ``environment`` or ``saved``."""
    if service not in KEY_VARIABLES:
        return None
    if key := os.environ.get(KEY_VARIABLES[service], '').strip():
        return key, 'environment'
    import keyring
    from keyring.errors import KeyringError

    try:
        saved = keyring.get_password(STORE, service)
    except KeyringError as e:
        logger.debug('The credential store does not answer: %s', e)
        return None
    return (saved, 'saved') if saved else None


def save(service: str, key: str) -> None:
    import keyring
    from keyring.errors import KeyringError

    _check(service)
    if not key.strip():
        raise InputError('missing_key', 'The API key is empty.')
    try:
        keyring.set_password(STORE, service, key.strip())
    except KeyringError as e:
        raise InputError('no_keyring', f'The credential store of this computer cannot be used: {e}', f'Put the key in {KEY_VARIABLES[service]}') from e


def delete(service: str) -> bool:
    """False if there was no saved key."""
    import keyring
    from keyring.errors import KeyringError, PasswordDeleteError

    _check(service)
    try:
        keyring.delete_password(STORE, service)
    except PasswordDeleteError:
        return False
    except KeyringError as e:
        raise InputError('no_keyring', f'The credential store of this computer cannot be used: {e}') from e
    return True


def _check(service: str) -> None:
    if service not in KEY_VARIABLES:
        raise InputError('unknown_service', f'{service} needs no key: only {", ".join(KEY_VARIABLES)}')

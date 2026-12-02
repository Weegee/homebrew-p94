"""Translatable texts: English source strings, German catalog (gettext).

The language comes from LANGUAGE, LC_ALL, LC_MESSAGES or LANG. A missing catalog leaves the
English text. Catalogs: ``po/de.po`` (source) and ``locale/de/LC_MESSAGES/p94brew.mo`` (built
with ``make locale`` and committed, because the tap runs straight from its clone).
"""

from __future__ import annotations

import gettext
from pathlib import Path

DOMAIN = "p94brew"
LOCALEDIR = Path(__file__).resolve().parent.parent.parent / "locale"



def _translation() -> gettext.NullTranslations:
    """Looked up on every call: ``env.restore_user_env`` sets LANG and friends after the import."""
    return gettext.translation(
        DOMAIN, str(LOCALEDIR) if LOCALEDIR.is_dir() else None, fallback=True
    )


def _(message: str) -> str:
    """Mark and translate a text."""
    return _translation().gettext(message)


def ngettext(singular: str, plural: str, n: int) -> str:
    """Pick the plural form: ``ngettext("%d file", "%d files", n) % n``."""
    return _translation().ngettext(singular, plural, n)


def N_(message: str) -> str:
    """Mark a text for extraction without translating it now (module-level constants)."""
    return message

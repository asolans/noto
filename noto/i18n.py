"""Traducció dels textos de la interfície (P12).

Els textos del codi són en català; les traduccions van a `noto/locale/`.
"""

from __future__ import annotations

import gettext
from pathlib import Path

_traduccio = gettext.translation(
    "noto", localedir=Path(__file__).parent / "locale", fallback=True
)
_ = _traduccio.gettext
ngettext = _traduccio.ngettext

"""Enviar una còpia de seguretat del projecte per correu (`01 - Format.md`, §36; P11).

La còpia és un `.zip` amb la carpeta del projecte sencera, i surt per SMTP, sempre xifrat (TLS),
des del compte de l'usuari. Només quan es demana. Sense Qt: la interfície ho crida des d'un fil.
La contrasenya no es desa aquí ni a `noto.ini`: és al clauer del sistema (`clauer.py`).
"""

from __future__ import annotations

import os
import re
import smtplib
import socket
import ssl
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from .. import __version__
from ..i18n import _
from .noms import slug
from .paperera import CARPETA as PAPERERA
from .projecte import FITXER_PROJECTE

TLS, STARTTLS = "tls", "starttls"  # xifrat des del principi, o després de saludar
SEGURETATS = (TLS, STARTTLS)
PORTS = {TLS: 465, STARTTLS: 587}
TEMPS_MAXIM = 60  # segons sense resposta del servidor
# El que admeten la majoria (Gmail, 25 MB), amb l'adjunt ja codificat: el .zip, uns 18 MB.
MIDA_MAXIMA = 25 * 1024 * 1024
HISTORIA = (".versions", PAPERERA)  # el que es pot deixar fora si no hi cap

_RE_ADRECA = re.compile(r"[^\s@<>,;:\"()\[\]\\]+@[^\s@<>,;:\"()\[\]\\]+\.[^\s@<>,;:\"()\[\]\\.]+")
_SERVIDORS = {
    "gmail.com": ("smtp.gmail.com", TLS), "googlemail.com": ("smtp.gmail.com", TLS),
    "yahoo.com": ("smtp.mail.yahoo.com", TLS), "yahoo.es": ("smtp.mail.yahoo.com", TLS),
    "icloud.com": ("smtp.mail.me.com", STARTTLS), "me.com": ("smtp.mail.me.com", STARTTLS),
}


class ErrorCorreu(Exception):
    """No s'ha pogut enviar. `credencials`: el servidor no ha acceptat l'usuari o la contrasenya."""

    def __init__(self, text: str, credencials: bool = False):
        super().__init__(text)
        self.credencials = credencials


@dataclass(frozen=True)
class Compte:
    destinatari: str
    remitent: str
    servidor: str
    port: int
    seguretat: str = TLS
    usuari: str = ""  # buit: l'adreça del remitent

    @property
    def nom_usuari(self) -> str:
        return self.usuari or self.remitent

    @property
    def clau(self) -> str:
        """Com es diu aquest compte al clauer."""
        return f"{self.nom_usuari} {self.servidor}"

    def complet(self) -> bool:
        return (es_adreca(self.destinatari) and es_adreca(self.remitent) and bool(self.servidor)
                and not re.search(r"[\s/:]", self.servidor)
                and 0 < self.port < 65536 and self.seguretat in SEGURETATS)


@dataclass
class Copia:
    nom: str  # del .zip
    mida: int  # bytes
    dades: bytes  # buides si no cap en un correu: no es carrega a la memòria
    omesos: list[str] = field(default_factory=list)  # enllaços a carpetes i fitxers que ja no hi eren


def es_adreca(text: str) -> bool:
    return bool(_RE_ADRECA.fullmatch(text))


def servidor_de(adreca: str) -> tuple[str, int, str] | None:
    """(servidor, port, seguretat) dels correus més coneguts, pel domini; si no, `None`."""
    trobat = _SERVIDORS.get(adreca.rpartition("@")[2].strip().lower())
    return (trobat[0], PORTS[trobat[1]], trobat[1]) if trobat else None


# ------------------------------------------------------------ la còpia


def escriu_zip(arrel: Path, desti: Path, historia: bool = True) -> list[str]:
    """Escriu a `desti` (fora del projecte) la carpeta `arrel` sencera, també el que comença amb
    punt; sense `historia`, sense les instantànies ni la paperera. Torna el que no hi ha pogut
    anar perquè és un enllaç a una altra carpeta o perquè ha desaparegut mentrestant. Un fitxer
    que no es pot llegir fa fallar la còpia: una còpia incompleta no pot passar per bona."""
    arrel = Path(arrel).resolve()
    if not (arrel / FITXER_PROJECTE).is_file():
        raise ValueError(_("{} no és un projecte").format(arrel))
    omesos: list[str] = []

    def falla(e: OSError) -> None:
        raise e

    # strict_timestamps: el format no admet dates d'abans del 1980.
    with zipfile.ZipFile(desti, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        for carpeta, subcarpetes, fitxers in os.walk(arrel, onerror=falla):
            aqui = Path(carpeta)
            if aqui == arrel and not historia:
                subcarpetes[:] = [s for s in subcarpetes if s not in HISTORIA]
            subcarpetes.sort()
            for s in subcarpetes:
                cami = aqui / s
                if cami.is_symlink():  # os.walk no hi entra
                    omesos.append(cami.relative_to(arrel).as_posix() + "/")
                else:
                    z.write(cami, Path(arrel.name, cami.relative_to(arrel)))
            for f in sorted(fitxers):
                cami = aqui / f
                relatiu = cami.relative_to(arrel)
                if not cami.is_file():  # un enllaç trencat, o ja no hi és
                    omesos.append(relatiu.as_posix())
                    continue
                z.write(cami, Path(arrel.name, relatiu))
    return omesos


def nom_copia(titol: str, moment: datetime | None = None) -> str:
    return f"{slug(titol)}-{moment or datetime.now():%Y%m%d-%H%M}.zip"


def fes_copia(arrel: Path, titol: str, temporal: Path, historia: bool = True,
              moment: datetime | None = None) -> Copia:
    """La còpia, a la memòria si cap en un correu (`hi_cap`). `temporal` és una carpeta de treball, que esborra qui crida."""
    nom = nom_copia(titol, moment)
    cami = Path(temporal) / nom
    omesos = escriu_zip(arrel, cami, historia)
    mida = cami.stat().st_size
    dades = cami.read_bytes() if mida_missatge(mida) <= MIDA_MAXIMA else b""
    cami.unlink()
    return Copia(nom, mida, dades, omesos)


def mida_missatge(bytes_: int) -> int:
    """El que ocupa un adjunt un cop codificat (base64, línies de 76 caràcters)."""
    return bytes_ * 78 // 57 + 2048


def hi_cap(copia: Copia) -> bool:
    return mida_missatge(copia.mida) <= MIDA_MAXIMA


def mida_visible(bytes_: int) -> str:
    if bytes_ < 1024 * 1024:
        return f"{max(1, round(bytes_ / 1024))} kB"
    return f"{bytes_ / 1024 / 1024:.1f} MB".replace(".", ",")


# ------------------------------------------------------------ el correu


def missatge(compte: Compte, titol: str, copia: Copia, historia: bool = True,
             moment: datetime | None = None) -> EmailMessage:
    moment = moment or datetime.now()
    titol = " ".join(titol.split())
    m = EmailMessage()
    m["Subject"] = _("Còpia de seguretat de «{}» ({})").format(titol, f"{moment:%Y-%m-%d %H:%M}")
    m["From"], m["To"] = compte.remitent, compte.destinatari
    m["Date"] = formatdate(localtime=True)
    # Amb el domini del remitent: per defecte hi aniria el nom de l'ordinador.
    m["Message-ID"] = make_msgid(domain=compte.remitent.rpartition("@")[2])
    linies = [
        _("Còpia de seguretat del projecte «{}», feta amb Noto {}.").format(titol, __version__), "",
        _("Per recuperar-la, descomprimeix el fitxer adjunt i obre la carpeta amb Noto."),
    ]
    if not historia:
        linies += ["", _("No hi ha les instantànies ni la paperera, perquè el missatge hauria estat massa gran.")]
    if copia.omesos:
        linies += ["", _("No s'hi han pogut incloure:")] + [f"- {o}" for o in copia.omesos]
    m.set_content("\n".join(linies) + "\n")
    m.add_attachment(copia.dades, maintype="application", subtype="zip", filename=copia.nom)
    return m


def neteja_contrasenya(compte: Compte, contrasenya: str) -> str:
    """Google ensenya les contrasenyes d'aplicació en grups de quatre lletres; els espais no hi van."""
    if compte.servidor.lower() == "smtp.gmail.com":
        return "".join(contrasenya.split())
    return contrasenya


def _resposta(e: smtplib.SMTPResponseException) -> str:
    text = e.smtp_error
    text = text.decode("utf-8", "replace") if isinstance(text, bytes) else str(text)
    return f"{e.smtp_code} {' '.join(text.split())}"


def envia(compte: Compte, contrasenya: str, m: EmailMessage) -> None:
    """Envia `m`. `ErrorCorreu`, amb un text per a l'usuari, si el servidor no l'accepta."""
    context = ssl.create_default_context()
    # El nom amb què se saluda el servidor: el de l'ordinador no li cal.
    comuns = {"local_hostname": "[127.0.0.1]", "timeout": TEMPS_MAXIM}
    s = None
    try:
        if compte.seguretat == TLS:
            s = smtplib.SMTP_SSL(compte.servidor, compte.port, context=context, **comuns)
        else:
            s = smtplib.SMTP(compte.servidor, compte.port, **comuns)
            s.starttls(context=context)  # si el servidor no en sap, falla: mai sense xifrar
        s.login(compte.nom_usuari, neteja_contrasenya(compte, contrasenya))
        s.send_message(m)
    except smtplib.SMTPAuthenticationError as e:
        raise ErrorCorreu(_("El servidor no ha acceptat l'usuari o la contrasenya.\n\n{}").format(_resposta(e)),
                          credencials=True) from e
    except UnicodeEncodeError as e:
        raise ErrorCorreu(_("L'usuari o la contrasenya tenen caràcters que no es poden enviar (accents, ç…)."),
                          credencials=True) from e
    except smtplib.SMTPRecipientsRefused as e:
        codi, text = next(iter(e.recipients.values()))
        raise ErrorCorreu(_("El servidor no accepta l'adreça {}.\n\n{}").format(
            compte.destinatari, _resposta(smtplib.SMTPResponseException(codi, text)))) from e
    except smtplib.SMTPNotSupportedError as e:
        raise ErrorCorreu(_("El servidor no admet una connexió xifrada amb contrasenya en aquest port. "
                            "Revisa el port i la seguretat.")) from e
    except smtplib.SMTPResponseException as e:
        if e.smtp_code == 552:
            raise ErrorCorreu(_("El servidor diu que el missatge és massa gran.\n\n{}").format(_resposta(e))) from e
        raise ErrorCorreu(_("El servidor no ha acceptat el missatge.\n\n{}").format(_resposta(e))) from e
    except ssl.SSLCertVerificationError as e:
        raise ErrorCorreu(_("No es pot comprovar que el servidor {} sigui el que diu: el certificat no és "
                            "vàlid.\n\n{}").format(compte.servidor, e.verify_message)) from e
    except socket.gaierror as e:
        raise ErrorCorreu(_("No es troba el servidor {}. Hi ha connexió a Internet?").format(compte.servidor)) from e
    except (OSError, smtplib.SMTPException) as e:
        # Un port de STARTTLS amb TLS directe, o al revés, també acaba aquí.
        raise ErrorCorreu(_("S'ha tallat la connexió amb {} (port {}), o no s'hi ha pogut arribar. Revisa la connexió, "
                            "el port i la seguretat.\n\n{}").format(compte.servidor, compte.port, e)) from e
    finally:
        if s is not None:
            # Un cop acceptat, el missatge és enviat: un error en acomiadar-se no compta.
            try:
                s.quit()
            except (OSError, smtplib.SMTPException):
                s.close()

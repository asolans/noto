"""Mode esclau: el document actiu s'escriu a la Pi de BYOK (`01 - Format.md`, §29).

És l'única connexió de xarxa de Noto, i només quan l'usuari la demana (P11, excepció
del 2026-12-13). Tot passa per SSH, amb l'ordre `ssh` de l'ordinador i les seves claus:
la imatge de BYOK ja porta la de l'usuari a `root`. A la Pi no cal res més que una
shell de busybox (`cat`, `cmp`, `cp`, `mv`, `wc`, `sleep`) i, per obrir el document
amb Phileas, l'script `esclau` de la imatge.

Hi ha tres ordres remotes, que són text de shell (no en sap res, de SSH: les proves
les executen amb `sh -c` en una carpeta temporal):

- `ordre_envia`: deixa el document a la carpeta de la Pi i en diu el nom a `obre`, que
  l'script `esclau` de la Pi espera per obrir-lo.
- `ordre_vigila`: un bucle que, cada segon, mira si el document ha canviat i, si és
  així, l'escriu a la sortida (`NOTO-DOC <bytes>` i els bytes). Quan Phileas acaba,
  `esclau` crea `tancat` i el bucle escriu `NOTO-FI`. Cada `VIU_S` segons escriu
  `NOTO-VIU`: si Noto ja no hi és, l'escriptura falla i el bucle s'acaba (no en queden
  d'orfes a la Pi).
- `ordre_recull`: torna el document tal com és ara a la Pi. Si Phileas el té obert
  (`esclau` n'apunta el pid a `.phileas.pid`), primer el tanca amb SIGTERM: Phileas desa
  i surt, i a la Pi no s'hi continua escrivint un document que ja ha tornat.

De cada document, `.<nom>.vist` és el darrer que ha arribat a Noto. En enviar, si a la Pi hi
ha una versió diferent que no ha arribat mai (`CanvisALaPi`), no es trepitja.

El document s'edita en un sol lloc alhora: mentre és a la Pi, l'editor de Noto no
deixa escriure-hi. Per això no hi ha fusió ni conflictes.
"""

from __future__ import annotations

import shlex
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, Iterable

from ..i18n import _

CARPETA = "/data/noto"
USUARI = "root"
ADRECA = "pi1b"  # el nom que la imatge de BYOK dona per DHCP
VIU_S = 10
ESPERA_S = 20  # el que pot trigar, com a molt, enviar o recollir (la Pi 1B és lenta)

DOC = b"NOTO-DOC "
FI = b"NOTO-FI"
VIU = b"NOTO-VIU"


class ErrorPi(Exception):
    """No s'ha pogut parlar amb la Pi; el missatge és per a l'usuari.

    `sense_connexio`: no s'hi ha arribat (el nom no es resol, ningú no respon a l'adreça…):
    val la pena buscar-la a la xarxa (`cerca`). `codi`: amb què ha sortit l'ordre remota."""

    def __init__(self, missatge: str, sense_connexio: bool = False, codi: int | None = None) -> None:
        super().__init__(missatge)
        self.sense_connexio = sense_connexio
        self.codi = codi


class CanvisALaPi(ErrorPi):
    """A la Pi hi ha una versió del document que no ha arribat a Noto: no s'hi envia."""


class ObertALaPi(ErrorPi):
    """A la Pi, Phileas té obert un document (`nom`): fins que no se'n surt, no se n'hi envia cap."""

    def __init__(self, missatge: str, nom: str) -> None:
        super().__init__(missatge)
        self.nom = nom


# Codis de sortida de les ordres remotes (els de la shell i ssh són 1, 2, 126, 127, 255…).
CODI_CANVIS = 73
CODI_OBERT = 74

# Si Phileas (el que ha obert `esclau`) encara és viu: el pid pot ser d'un altre procés
# després d'arrencar la Pi.
_PHILEAS_VIU = 'p=$(cat .phileas.pid 2>/dev/null); [ -n "$p" ] && grep -q phileas "/proc/$p/cmdline" 2>/dev/null'


# ssh surt amb 255 quan l'error és seu (connexió, clau), no de l'ordre remota.
ERROR_SSH = 255


def ordre_ssh(adreca: str, usuari: str = USUARI, *, flatpak: bool = False, de_prova: bool = False) -> list[str]:
    """L'ordre per executar una ordre remota a la Pi: s'hi afegeix el text de l'ordre.

    BatchMode: sense contrasenya (si la clau no hi entra, falla en lloc de quedar-se
    esperant). accept-new: la primera vegada s'accepta la clau de la Pi; si després
    canvia (una targeta nova), ssh s'hi nega i ho diu.

    `de_prova`: per mirar si a l'adreça hi ha una BYOK (`cerca`), sense apuntar la clau de cap
    aparell a `known_hosts` (el router també pot tenir dropbear)."""
    if de_prova:
        nul = "NUL" if sys.platform == "win32" else "/dev/null"
        prova = ["-o", f"UserKnownHostsFile={nul}", "-o", "StrictHostKeyChecking=no", "-o", "LogLevel=ERROR"]
    else:
        prova = ["-o", "StrictHostKeyChecking=accept-new"]
    ordre = [
        "ssh",
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=8",
        *prova,
        "-o", "ServerAliveInterval=10",
        "-o", "ServerAliveCountMax=3",
        f"{usuari}@{adreca}" if usuari else adreca,
    ]
    # Dins d'un Flatpak, l'ssh (i les claus) són els de l'ordinador.
    return ["flatpak-spawn", "--host"] + ordre if flatpak else ordre


def nom_remot(nom: str) -> str:
    """El nom del fitxer a la Pi: el mateix, sense res que pugui sortir de la carpeta."""
    nom = nom.replace("/", "_").replace("\\", "_").replace("\n", " ").strip()
    return "document" + (nom or ".md") if not nom or nom.startswith(".") else nom


def _vist(nom: str) -> str:
    """El darrer que ha arribat a Noto del document `nom` (`nom_remot`, que no comença per punt)."""
    return shlex.quote(f".{nom}.vist")


def ordre_envia(carpeta: str, nom: str) -> str:
    """Desa l'entrada estàndard com a `carpeta/nom` i demana a `esclau` que l'obri.

    No ho fa (surt amb `CODI_OBERT` i el nom) si Phileas encara té un document obert a la Pi,
    ni (`CODI_CANVIS`) si la Pi en té una versió diferent de l'enviada que no ha arribat a Noto."""
    c, n, v = shlex.quote(carpeta), shlex.quote(nom), _vist(nom)
    return (
        f"set -e; mkdir -p {c}; cd {c}; cat > .rebut.tmp; "
        f"if {_PHILEAS_VIU}; then rm -f .rebut.tmp; cat .phileas.nom 2>/dev/null || true; exit {CODI_OBERT}; fi; "
        f"if [ -f {n} ] && ! cmp -s {n} .rebut.tmp && {{ [ ! -f {v} ] || ! cmp -s {n} {v}; }}; then "
        f"rm -f .rebut.tmp; exit {CODI_CANVIS}; fi; "
        f"mv .rebut.tmp {n}; cp {n} {v}; rm -f tancat; printf '%s\\n' {n} > .obre.tmp; mv .obre.tmp obre"
    )


def ordre_vigila(carpeta: str, nom: str, viu_s: int = VIU_S, des_de_zero: bool = False) -> str:
    """Escriu el document cada vegada que canvia, i `NOTO-FI` quan Phileas acaba.

    `des_de_zero`: l'escriu de seguida, encara que no hagi canviat (Noto es va tancar malament
    i potser el darrer desat no hi va arribar)."""
    c, n, v = shlex.quote(carpeta), shlex.quote(nom), _vist(nom)
    return (
        f"cd {c} || exit 1; "
        + (f"rm -f {v}; " if des_de_zero else "") +
        # Un bucle d'abans (Noto s'ha tancat malament) plega; només si el pid encara és un
        # bucle: després d'arrencar la Pi, el número pot ser d'un altre procés.
        "p=$(cat .vigila.pid 2>/dev/null); "
        "[ -n \"$p\" ] && grep -q NOTO-VIU \"/proc/$p/cmdline\" 2>/dev/null && kill \"$p\"; "
        "echo $$ > .vigila.pid; "
        f"f={n}; v={v}; n=0; "
        "while :; do "
        "if [ -f \"$f\" ] && ! cmp -s \"$f\" \"$v\"; then "
        "cp \"$f\" .vist.tmp && mv .vist.tmp \"$v\" || exit 1; "
        "echo \"NOTO-DOC $(($(wc -c < \"$v\")))\" && cat \"$v\" || exit 0; "
        "fi; "
        "if [ -f tancat ]; then echo NOTO-FI; exit 0; fi; "
        "n=$((n + 1)); "
        f"if [ $n -ge {int(viu_s)} ]; then echo NOTO-VIU || exit 0; n=0; fi; "
        "sleep 1; "
        "done"
    )


def ordre_recull(carpeta: str, nom: str, espera_s: int = 15) -> str:
    """Escriu el document tal com és a la Pi; `esclau` ja no l'ha d'obrir. Si Phileas el té
    obert, primer el tanca (SIGTERM: desa i surt) i n'espera el darrer desat."""
    c, n, v = shlex.quote(carpeta), shlex.quote(nom), _vist(nom)
    return (
        f"cd {c} || exit 1; rm -f obre; "
        f"if {_PHILEAS_VIU} && [ \"$(cat .phileas.nom 2>/dev/null)\" = {n} ]; then "
        "kill -TERM \"$p\" 2>/dev/null; i=0; "
        f"while grep -q phileas \"/proc/$p/cmdline\" 2>/dev/null && [ $i -lt {int(espera_s) * 5} ]; do "
        "sleep 0.2 2>/dev/null || sleep 1; i=$((i + 1)); done; fi; "
        f"cat {n} && cp {n} {v}"
    )


@dataclass
class Esdeveniment:
    tipus: str  # "document", "fi" o "viu"
    dades: bytes = b""


class Lector:
    """Separa la sortida de `ordre_vigila` en esdeveniments, a mesura que arriba."""

    def __init__(self) -> None:
        self._pendent = b""
        self._falten: int | None = None  # bytes del document que encara han d'arribar

    def afegeix(self, dades: bytes) -> list[Esdeveniment]:
        self._pendent += dades
        sortida = []
        while True:
            if self._falten is not None:
                if len(self._pendent) < self._falten:
                    break
                sortida.append(Esdeveniment("document", self._pendent[:self._falten]))
                self._pendent = self._pendent[self._falten:]
                self._falten = None
                continue
            linia, salt, resta = self._pendent.partition(b"\n")
            if not salt:
                break
            self._pendent = resta
            linia = linia.strip()
            if linia.startswith(DOC):
                try:
                    self._falten = int(linia[len(DOC):])
                except ValueError:
                    continue
            elif linia == FI:
                sortida.append(Esdeveniment("fi"))
            elif linia == VIU:
                sortida.append(Esdeveniment("viu"))
        return sortida


def _opcions_proces() -> dict:
    # A Windows, sense una finestra de consola per a cada ssh.
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def executa(base: list[str], remota: str, entrada: bytes = b"", espera_s: float = ESPERA_S) -> bytes:
    """Executa l'ordre remota i en torna la sortida; si falla, `ErrorPi` amb el que ha dit ssh."""
    try:
        r = subprocess.run(base + [remota], input=entrada, capture_output=True, timeout=espera_s,
                           **_opcions_proces())
    except FileNotFoundError:
        raise ErrorPi(_("No s'ha trobat l'ordre «{}». Cal un client SSH a l'ordinador.").format(base[0]))
    except subprocess.TimeoutExpired:
        raise ErrorPi(_("La Pi no ha respost en {} s.").format(int(espera_s)), sense_connexio=True)
    if r.returncode == CODI_OBERT:
        obert = r.stdout.decode("utf-8", "replace").strip()
        raise ObertALaPi(_("A la Pi, Phileas encara té obert «{}». Surt-ne a la Pi (o recupera'l) i "
                           "torna-ho a provar.").format(obert), obert)
    if r.returncode == CODI_CANVIS:
        raise CanvisALaPi(_("A la Pi hi ha una versió del document que no ha arribat aquí."), codi=CODI_CANVIS)
    if r.returncode != 0:
        detall = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise ErrorPi(detall[-1] if detall else _("L'ordre ha acabat amb l'error {}.").format(r.returncode),
                      sense_connexio=r.returncode == ERROR_SSH, codi=r.returncode)
    return r.stdout


def envia(base: list[str], carpeta: str, nom: str, dades: bytes) -> None:
    """`CanvisALaPi` o `ObertALaPi` si no s'hi pot enviar sense trepitjar res."""
    executa(base, ordre_envia(carpeta, nom), dades)


def recull(base: list[str], carpeta: str, nom: str) -> bytes:
    return executa(base, ordre_recull(carpeta, nom))


# ------------------------------------------------------------ trobar la Pi a la xarxa

ORDRE_VERSIO = "cat /etc/byok-version"  # «BYOK Phileas 2.12.1 (…)»
SERVIDOR = b"dropbear"  # el servidor SSH de la imatge de BYOK
ESPERA_PORT_S = 0.6


def xarxes_locals() -> list[str]:
    """Els prefixos /24 («192.168.1.») de la xarxa local per on surt l'ordinador.

    Un socket UDP «connectat» diu quina adreça faria servir l'ordinador per sortir, sense
    enviar res. Si no n'hi ha (sense xarxa), les adreces del nom de l'ordinador."""
    adreces = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # TEST-NET-1: no s'hi envia res
            adreces.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        adreces += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    prefixos = []
    for a in adreces:
        prefix = a.rsplit(".", 1)[0] + "."
        if not a.startswith("127.") and prefix not in prefixos:
            prefixos.append(prefix)
    return prefixos


def _servidor_ssh(adreca: str, port: int, espera_s: float) -> bytes | None:
    try:
        with socket.create_connection((adreca, port), timeout=espera_s) as s:
            s.settimeout(espera_s * 2)
            return s.recv(64)
    except OSError:
        return None


def candidats(prefixos: Iterable[str], port: int = 22, amfitrions: Iterable[int] = range(1, 255),
              espera_s: float = ESPERA_PORT_S) -> list[str]:
    """Les adreces de la xarxa que tenen un servidor SSH dropbear, en ordre."""
    adreces = [f"{p}{i}" for p in prefixos for i in amfitrions]
    with ThreadPoolExecutor(64) as fils:
        respostes = list(fils.map(lambda a: _servidor_ssh(a, port, espera_s), adreces))
    return [a for a, r in zip(adreces, respostes) if r and r.startswith(b"SSH-") and SERVIDOR in r.lower()]


def es_byok(base: list[str]) -> bool:
    """Si l'ordre ssh `base` entra en una BYOK (`/etc/byok-version`)."""
    try:
        return executa(base, ORDRE_VERSIO, espera_s=10).startswith(b"BYOK")
    except ErrorPi:
        return False


def cerca(ordre_per: Callable[[str], list[str]], prefixos: Iterable[str] | None = None,
          **opcions) -> str | None:
    """L'adreça de la primera BYOK de la xarxa local on entra l'ssh, o None.

    `ordre_per(adreca)` és l'ordre ssh per a aquella adreça (`ordre_ssh(…, de_prova=True)`)."""
    for adreca in candidats(xarxes_locals() if prefixos is None else prefixos, **opcions):
        if es_byok(ordre_per(adreca)):
            return adreca
    return None

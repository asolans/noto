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
- `ordre_cancella`: Noto ja no espera el document: `esclau` no l'ha d'obrir i, si Phileas el té
  obert, desa i surt. El que hi hagi escrit es queda a la Pi.
- `ordre_recull`: torna el document tal com és ara a la Pi. Si Phileas el té obert
  (`esclau` n'apunta el pid a `.phileas.pid`), primer el tanca amb SIGTERM: Phileas desa
  i surt, i a la Pi no s'hi continua escrivint un document que ja ha tornat.

De cada document, `.<nom>.vist` és el darrer que ha arribat a Noto. En enviar, si a la Pi hi
ha una versió diferent que no ha arribat mai (`CanvisALaPi`), no es trepitja.

El document s'edita en un sol lloc alhora: mentre és a la Pi, l'editor de Noto no
deixa escriure-hi. Per això no hi ha fusió ni conflictes.
"""

from __future__ import annotations

import os
import re
import shlex
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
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

    def __init__(self, missatge: str, sense_connexio: bool = False, codi: int | None = None,
                 sense_permis: bool = False) -> None:
        super().__init__(missatge)
        self.sense_connexio = sense_connexio
        self.codi = codi
        self.sense_permis = sense_permis  # la Pi no accepta la clau: cal aparellar l'ordinador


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


def ordre_envia(carpeta: str, nom: str, desconfia: bool = False) -> str:
    """Desa l'entrada estàndard com a `carpeta/nom` i demana a `esclau` que l'obri.

    No ho fa (surt amb `CODI_OBERT` i el nom) si Phileas encara té un document obert a la Pi,
    ni (`CODI_CANVIS`) si la Pi en té una versió diferent de l'enviada que no ha arribat a Noto.

    `desconfia`: la darrera cessió es va cancel·lar i `.vist` no és segur (el bucle el posa al
    dia just abans d'escriure el document, i potser ningú ja no l'escoltava): qualsevol
    diferència surt amb `CODI_CANVIS`, i Noto mira si és el que ja tenia."""
    c, n, v = shlex.quote(carpeta), shlex.quote(nom), _vist(nom)
    return (
        f"set -e; mkdir -p {c}; cd {c}; cat > .rebut.tmp; "
        f"if {_PHILEAS_VIU}; then rm -f .rebut.tmp; cat .phileas.nom 2>/dev/null || true; exit {CODI_OBERT}; fi; "
        + (f"rm -f {v}; " if desconfia else "") +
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
        # `tancat` es mira abans que el document: Phileas desa i després surt, i un desat fet
        # entre les dues mirades no s'ha de perdre (Noto no recull res en rebre NOTO-FI).
        "t=0; [ -f tancat ] && t=1; "
        "if [ -f \"$f\" ] && ! cmp -s \"$f\" \"$v\"; then "
        "cp \"$f\" .vist.tmp && mv .vist.tmp \"$v\" || exit 1; "
        "echo \"NOTO-DOC $(($(wc -c < \"$v\")))\" && cat \"$v\" || exit 0; "
        "fi; "
        "if [ $t = 1 ]; then echo NOTO-FI; exit 0; fi; "
        "n=$((n + 1)); "
        f"if [ $n -ge {int(viu_s)} ]; then echo NOTO-VIU || exit 0; n=0; fi; "
        "sleep 1; "
        "done"
    )


def ordre_cancella(carpeta: str, nom: str, espera_s: int = 15) -> str:
    """`esclau` ja no ha d'obrir el document. Si Phileas el té obert, el tanca (SIGTERM: desa
    i surt) i s'espera que hagi acabat."""
    c, n = shlex.quote(carpeta), shlex.quote(nom)
    return (
        f"cd {c} || exit 1; rm -f obre; "
        f"if {_PHILEAS_VIU} && [ \"$(cat .phileas.nom 2>/dev/null)\" = {n} ]; then "
        "kill -TERM \"$p\" 2>/dev/null; i=0; "
        f"while grep -q phileas \"/proc/$p/cmdline\" 2>/dev/null && [ $i -lt {int(espera_s) * 5} ]; do "
        "sleep 0.2 2>/dev/null || sleep 1; i=$((i + 1)); done; fi"
    )


def ordre_recull(carpeta: str, nom: str, espera_s: int = 15) -> str:
    """El mateix que `ordre_cancella`, i escriu el document tal com ha quedat a la Pi."""
    n, v = shlex.quote(nom), _vist(nom)
    return f"{ordre_cancella(carpeta, nom, espera_s)}; cat {n} && cp {n} {v}"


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
        missatge = detall[-1] if detall else _("L'ordre ha acabat amb l'error {}.").format(r.returncode)
        # «Permission denied»: s'hi arriba, però la Pi no accepta la clau. No cal buscar-la.
        sense_permis = r.returncode == ERROR_SSH and "permission denied" in missatge.lower()
        raise ErrorPi(missatge, sense_connexio=r.returncode == ERROR_SSH and not sense_permis,
                      codi=r.returncode, sense_permis=sense_permis)
    return r.stdout


def envia(base: list[str], carpeta: str, nom: str, dades: bytes, desconfia: bool = False) -> None:
    """`CanvisALaPi` o `ObertALaPi` si no s'hi pot enviar sense trepitjar res."""
    executa(base, ordre_envia(carpeta, nom, desconfia), dades)


def recull(base: list[str], carpeta: str, nom: str) -> bytes:
    return executa(base, ordre_recull(carpeta, nom))


def cancella(base: list[str], carpeta: str, nom: str) -> None:
    executa(base, ordre_cancella(carpeta, nom))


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


# ------------------------------------------------------------ aparellar un ordinador nou

# A la Pi, «aparella» (menú BYOK de Phileas) escolta en aquest port i mostra un codi de 6
# xifres; Noto hi envia la clau pública de l'ordinador amb el codi. El protocol, a
# /usr/lib/byok/aparella-rep de la imatge:
#   Pi → «BYOK-APARELLA 1 <nom>»; Noto → «NOTO-APARELLA 1», el codi i la clau (una línia
#   cadascun); Pi → «OK <nom>», «ERR codi», «ERR clau»…
# La clau pública no és secreta; el codi, que només es veu a la pantalla de la Pi, fa que un
# altre aparell de la xarxa no hi pugui colar la seva.
PORT_APARELLA = 2223
SALUTACIO = b"BYOK-APARELLA 1"
PETICIO = "NOTO-APARELLA 1"
# Les claus que ssh prova per defecte, en l'ordre que les prova.
CLAUS = ("id_ed25519", "id_ecdsa", "id_rsa")


class ErrorAparella(ErrorPi):
    """L'aparellament no ha anat bé; el missatge és per a l'usuari. `codi_incorrecte`: la Pi
    no ha acceptat el codi."""

    def __init__(self, missatge: str, codi_incorrecte: bool = False, sense_connexio: bool = False) -> None:
        super().__init__(missatge, sense_connexio=sense_connexio)
        self.codi_incorrecte = codi_incorrecte


def normalitza_codi(text: str) -> str:
    """Les xifres del codi («123 456» → «123456»)."""
    return re.sub(r"\D", "", text)


def comentari_clau() -> str:
    """El comentari d'una clau nova («noto@nom-de-l-ordinador»): la Pi el mostra en aparellar."""
    nom = re.sub(r"[^A-Za-z0-9._-]", "", socket.gethostname()) or "ordinador"
    return f"noto@{nom}"


def ordre_crea_clau(fitxer: str, comentari: str) -> list[str]:
    """Una clau ed25519 sense contrasenya (Noto no la pot demanar: BatchMode)."""
    return ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", comentari, "-f", fitxer]


def _keygen(ordre: list[str]) -> bytes:
    try:
        r = subprocess.run(ordre, capture_output=True, stdin=subprocess.DEVNULL, timeout=30,
                           **_opcions_proces())
    except FileNotFoundError:
        raise ErrorAparella(_("No s'ha trobat l'ordre «ssh-keygen». Cal un client SSH a l'ordinador "
                              "(a Linux, el paquet openssh-client; a Windows, el Client OpenSSH)."))
    except subprocess.TimeoutExpired:
        raise ErrorAparella(_("«ssh-keygen» no ha acabat."))
    if r.returncode != 0:
        detall = r.stderr.decode("utf-8", "replace").strip()
        raise ErrorAparella(_("No s'ha pogut crear la clau SSH: {}").format(detall or r.returncode))
    return r.stdout


def clau_publica(carpeta: Path | None = None, keygen: Callable[[list[str]], bytes] = _keygen) -> str:
    """La clau pública de l'ordinador (la que ssh farà servir per entrar a la Pi). Si no en té
    cap, en crea una (`~/.ssh/id_ed25519`); si en té la privada sense la pública, la treu."""
    carpeta = Path.home() / ".ssh" if carpeta is None else carpeta
    for nom in CLAUS:
        publica = carpeta / f"{nom}.pub"
        if publica.is_file():
            return publica.read_text(encoding="utf-8").strip()
    for nom in CLAUS:
        privada = carpeta / nom
        if privada.is_file():
            text = keygen(["ssh-keygen", "-y", "-f", str(privada)]).decode("utf-8", "replace").strip()
            if text:
                return text
    carpeta.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        carpeta.chmod(0o700)
    privada = carpeta / CLAUS[0]
    keygen(ordre_crea_clau(str(privada), comentari_clau()))
    return (carpeta / f"{CLAUS[0]}.pub").read_text(encoding="utf-8").strip()


# Dins d'un Flatpak, les claus són les de l'ordinador: es llegeixen (o es creen) amb la shell
# de fora, amb la mateixa lògica que `clau_publica`.
ORDRE_CLAU_FLATPAK = (
    'cd "$HOME" || exit 1; '
    'for n in id_ed25519 id_ecdsa id_rsa; do [ -f ".ssh/$n.pub" ] && exec cat ".ssh/$n.pub"; done; '
    'for n in id_ed25519 id_ecdsa id_rsa; do [ -f ".ssh/$n" ] && exec ssh-keygen -y -f ".ssh/$n"; done; '
    'mkdir -p .ssh && chmod 700 .ssh && ssh-keygen -q -t ed25519 -N "" -C "$1" -f .ssh/id_ed25519 '
    '</dev/null && cat .ssh/id_ed25519.pub'
)


def clau_publica_flatpak(keygen: Callable[[list[str]], bytes] = _keygen) -> str:
    ordre = ["flatpak-spawn", "--host", "sh", "-c", ORDRE_CLAU_FLATPAK, "noto", comentari_clau()]
    return keygen(ordre).decode("utf-8", "replace").strip()


def _saluda(adreca: str, port: int, espera_s: float) -> bool:
    try:
        with socket.create_connection((adreca, port), timeout=espera_s) as s:
            s.settimeout(espera_s * 2)
            return s.recv(64).startswith(SALUTACIO)
    except OSError:
        return False


def aparellants(prefixos: Iterable[str] | None = None, port: int = PORT_APARELLA,
                amfitrions: Iterable[int] = range(1, 255), espera_s: float = ESPERA_PORT_S) -> list[str]:
    """Les adreces de la xarxa local on una Pi espera per aparellar-se, en ordre."""
    prefixos = xarxes_locals() if prefixos is None else prefixos
    adreces = [f"{p}{i}" for p in prefixos for i in amfitrions]
    with ThreadPoolExecutor(64) as fils:
        respostes = list(fils.map(lambda a: _saluda(a, port, espera_s), adreces))
    return [a for a, r in zip(adreces, respostes) if r]


def espera_aparellar(adreca: str, port: int = PORT_APARELLA, espera_s: float = 2.0) -> bool:
    """Si a `adreca` hi ha una Pi esperant per aparellar-se."""
    return _saluda(adreca, port, espera_s)


def aparella(adreca: str, codi: str, clau: str, port: int = PORT_APARELLA, espera_s: float = 10.0) -> str:
    """Envia la clau a la Pi que espera a `adreca` i en torna el nom; si no, `ErrorAparella`."""
    clau = " ".join(clau.split())
    try:
        with socket.create_connection((adreca, port), timeout=espera_s) as s:
            s.settimeout(espera_s)
            f = s.makefile("rwb")
            if not f.readline().startswith(SALUTACIO):
                raise ErrorAparella(_("A {} no hi ha cap Pi de BYOK esperant per aparellar-se.").format(adreca))
            f.write(f"{PETICIO}\n{normalitza_codi(codi)}\n{clau}\n".encode("utf-8"))
            f.flush()
            resposta = f.readline().decode("utf-8", "replace").strip()
    except OSError as err:
        raise ErrorAparella(_("No s'ha pogut parlar amb la Pi ({}): {}").format(adreca, err), sense_connexio=True)
    if resposta.startswith("OK"):
        return resposta[2:].strip() or adreca
    if resposta == "ERR codi":
        raise ErrorAparella(_("La Pi no ha acceptat el codi. Comprova'l a la pantalla de la Pi i torna-ho "
                              "a provar (després de tres codis incorrectes, la Pi s'atura: torna a triar-hi «aparella»)."),
                            codi_incorrecte=True)
    if resposta == "ERR clau":
        raise ErrorAparella(_("La Pi no ha acceptat la clau de l'ordinador."))
    raise ErrorAparella(_("La Pi ha respost «{}».").format(resposta or _("res")))


def troba_i_aparella(codi: str, clau: str, preferida: str | None = None, port: int = PORT_APARELLA,
                     prefixos: Iterable[str] | None = None, reintenta_s: float = 3.0) -> tuple[str, str]:
    """Busca la Pi que espera (primer a `preferida`, després a la xarxa local) i s'hi aparella.
    Torna (adreça, nom de la Pi). Si no en troba cap, `ErrorAparella`."""
    if preferida and espera_aparellar(preferida, port):
        adreca = preferida
    else:
        trobades = aparellants(prefixos, port)
        if not trobades:
            raise ErrorAparella(_("No s'ha trobat cap Pi de BYOK esperant per aparellar-se a la xarxa local. "
                                  "A la Pi, tria «aparella» al menú BYOK de Phileas; la Pi i l'ordinador "
                                  "han de ser a la mateixa xarxa."))
        adreca = trobades[0]
    # El servidor de la Pi pot tardar un moment a tornar a escoltar després de la salutació.
    fi = time.monotonic() + reintenta_s
    while True:
        try:
            return adreca, aparella(adreca, codi, clau, port)
        except ErrorAparella as err:
            if not err.sense_connexio or time.monotonic() >= fi:
                raise
            time.sleep(0.3)

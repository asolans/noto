"""Serveix Noto a una màquina virtual Windows per provar-lo (s'executa a l'amfitrió Linux).

    python3 empaquetament/windows/vm/serveix.py [--ip 192.168.122.1] [--port 8765]

- `GET /noto.zip`: el codi tal com és ara a la carpeta (també els canvis i els
  fitxers nous sense commit), fet de nou a cada petició amb `git archive`.
- `GET /prepara.ps1`, `GET /proves.ps1`: els scripts de la màquina virtual.
- `PUT /<nom>`: la màquina virtual hi envia la sortida de les proves o
  l'instal·lador, que es desen a `build/vm-windows/<nom>`.

Només escolta a la xarxa interna de libvirt. Amb ufw actiu cal obrir-hi el port:
`sudo ufw allow in on virbr0 to any port 8765 proto tcp`.
"""

from __future__ import annotations

import argparse
import http.server
import os
import re
import subprocess
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARREL = AQUI.parents[2]
RESULTATS = ARREL / "build" / "vm-windows"
SCRIPTS = {"prepara.ps1", "proves.ps1"}
MIDA_MAXIMA = 1_000_000_000  # l'instal·lador de Windows en fa uns 100 MB


def fes_zip() -> bytes:
    """El zip del codi tal com és a la carpeta, amb els fitxers nous que encara
    no s'han afegit (no els que ignora `.gitignore`). Es fa amb un índex de git
    temporal: el de debò no es toca."""
    with tempfile.TemporaryDirectory() as tmp:
        entorn = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        git = lambda *a: subprocess.run(  # noqa: E731
            ["git", *a], cwd=ARREL, env=entorn, capture_output=True, check=True
        ).stdout
        git("read-tree", "HEAD")
        git("add", "-A")
        arbre = git("write-tree").decode().strip()
        return git("archive", "--format=zip", "--prefix=noto/", arbre)


class Gestor(http.server.BaseHTTPRequestHandler):
    def envia(self, dades: bytes, tipus: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", tipus)
        self.send_header("Content-Length", str(len(dades)))
        self.end_headers()
        self.wfile.write(dades)

    def do_GET(self):
        nom = self.path.lstrip("/")
        if nom == "noto.zip":
            self.envia(fes_zip(), "application/zip")
        elif nom in SCRIPTS:
            self.envia((AQUI / nom).read_bytes(), "text/plain; charset=utf-8")
        else:
            self.send_error(404)

    def do_PUT(self):
        nom = self.path.lstrip("/")
        mida = int(self.headers.get("Content-Length", 0))
        if not re.fullmatch(r"[\w.-]{1,80}", nom) or mida > MIDA_MAXIMA:
            self.send_error(400)
            return
        RESULTATS.mkdir(parents=True, exist_ok=True)
        desti = RESULTATS / nom
        temporal = desti.with_name(desti.name + ".part")
        with open(temporal, "wb") as f:
            queden = mida
            while queden:
                tros = self.rfile.read(min(queden, 1 << 20))
                if not tros:
                    break
                f.write(tros)
                queden -= len(tros)
        if queden:
            temporal.unlink()
            self.send_error(400, "pujada incompleta")
            return
        temporal.replace(desti)
        self.send_response(201)
        self.end_headers()
        print(f"Rebut: {desti}", flush=True)


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--ip", default="192.168.122.1", help="adreça de l'amfitrió a la xarxa de libvirt")
    args.add_argument("--port", type=int, default=8765)
    a = args.parse_args()
    print(f"Servint a http://{a.ip}:{a.port}/ (Ctrl+C per aturar)", flush=True)
    http.server.ThreadingHTTPServer((a.ip, a.port), Gestor).serve_forever()


if __name__ == "__main__":
    main()

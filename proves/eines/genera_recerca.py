"""Genera un vault de recerca com el d'una novel·la històrica a mig fer (`03 - Recerca amb
plantilles.md`): molts fets, i esdeveniments, temes, persones, llocs, lectures, documents…, amb els
camps de cada plantilla, enllaços a la capçalera i al cos, i textos de mides diferents.

Uns quants noms surten molt més que els altres (Delft, el protagonista, la font principal), com en
una recerca de debò. Sempre igual per a una mateixa llavor.

Ús:  python3 proves/eines/genera_recerca.py <carpeta> [escala]     (escala 1: unes 5.500 notes)
"""

from __future__ import annotations

import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from proves.eines.genera_llibre_gran import CATALA, PERSONATGES  # noqa: E402

MOTS = CATALA + (
    "carta guerra setge exèrcit paga soldats notícia port vaixell ciutat església pintor taller preu "
    "governador tropa impost canal molí fàbrica ceràmica gremi predicador regent notari inventari "
    "herència deute florins cervesa pa formatge llenç pigment comerç companyia mercat").split()

# (carpeta, tipus, quantes amb escala 1, paraules del cos: mínim i màxim)
TIPUS = (
    ("Fets", "fet", 2500, 60, 160),
    ("Esdeveniments", "esdeveniment", 300, 250, 800),
    ("Temes", "tema", 100, 600, 2500),
    ("Persones", "persona", 350, 120, 600),
    ("Llocs", "lloc", 180, 100, 500),
    ("Vida material", "material", 250, 120, 450),
    ("Lexic", "terme", 250, 50, 150),
    ("Fonts/Fitxes", "font", 200, 80, 300),
    ("Fonts/Lectures", "lectura", 350, 400, 1500),
    ("Fonts/Documents", "document", 200, 200, 900),
    ("Iconografia", "imatge", 150, 100, 350),
    ("Preguntes", "pregunta", 120, 80, 250),
    ("Relat", "guia", 40, 200, 800),
    ("Diari", "diari", 400, 80, 300),
    ("Clippings", "", 120, 2000, 7000),  # articles retallats, sense plantilla
)
NOMS = {"persona": "Persona", "lloc": "Lloc", "font": "Autor", "fet": "Fet", "tema": "Tema"}


def genera_recerca(vault: Path, escala: float = 1, llavor: int = 5) -> Counter:
    """Crea les notes i torna quantes n'hi ha de cada carpeta."""
    r = random.Random(llavor)
    quantes = {t: max(1, round(n * escala)) for _c, t, n, _a, _b in TIPUS}

    def mots(n: int) -> str:
        return " ".join(r.choice(MOTS) for _ in range(n))

    def nom(tipus: str) -> str:
        """Una nota d'aquest tipus, les primeres molt més sovint."""
        return f"{NOMS[tipus]} {int(quantes[tipus] * r.random() ** 3)}"

    def enllac(tipus: str) -> str:
        return f"[[{nom(tipus)}]]"

    def enllacos(tipus: str, maxim: int) -> str:
        return "[" + ", ".join(f'"{enllac(tipus)}"' for _ in range(r.randint(0, maxim))) + "]"

    def data() -> str:
        any_, mes, dia = r.randint(1567, 1672), r.randint(1, 12), r.randint(1, 28)
        return r.choice([f"{any_}", f"{any_}-{mes:02d}", f"{any_}-{mes:02d}-{dia:02d}", ""])

    def cos(paraules: int) -> str:
        """Paràgrafs amb enllaços, noms sense enllaç, alguna cita, alguna marca i algun subtítol."""
        trossos = []
        while paraules > 0:
            n = min(paraules, r.randint(30, 110))
            paraules -= n
            p = mots(n).split()
            for _ in range(n // 40 + (r.random() < 0.5)):
                p[r.randrange(len(p))] = r.choice([enllac("persona"), enllac("lloc"), enllac("fet"), nom("persona"),
                                                   r.choice(PERSONATGES), f"[[{nom('font')}.pdf#page=9|p. 9]]"])
            text = " ".join(p).capitalize() + "."
            trossos.append(r.choice(["", "", "", "", "> ", "- ", "## Altres versions\n\n"]) + text
                           + (" [?]" if r.random() < 0.05 else "") + (" #pendent" if r.random() < 0.02 else ""))
        return "\n\n".join(trossos)

    def camps(tipus: str) -> dict[str, str]:
        temps = {"data": data(), "data_fi": "", "calendari": "gregorià",
                 "certesa": r.choice(["segura", "probable", "dubtosa"])}
        on = {"llocs": enllacos("lloc", 2), "persones": enllacos("persona", 3)}
        font = {"font": f'"{enllac("font")}"'}
        us = {"utilitzada": r.choice(["no", "no", "si"])}
        abast = {"abast": r.choice(["delft", "holanda", "analogia"])}
        estat = {"estat": r.choice(["pendent", "en curs", "tancat"])}
        return {
            "fet": {**temps, **abast, **on, **font, **us},
            "esdeveniment": {"genere": r.choice(["setge", "tractat", "motí"]), **temps, **on, **us},
            "tema": estat,
            "persona": {"aliases": f"[{mots(1).capitalize()} {r.randrange(999)}, {mots(2)}]", "naixement": data(),
                        "mort": data(), "rol": r.choice(["pintor", "regent", "soldat"]),
                        "bandol": r.choice(["rebel", "reial"]), "llocs": enllacos("lloc", 2), **us},
            "lloc": {"aliases": "[]", "genere": r.choice(["ciutat", "carrer", "edifici"]), "regio": "Holanda"},
            "material": {"ambit": r.choice(["casa", "taller", "taula"]), "des_de": data(), "fins_a": data(), **abast,
                         "llocs": on["llocs"], "preu": str(r.randint(1, 300)), **us},
            "terme": {"aliases": f"[{mots(1)}]", "llengua": "nl", "categoria": r.choice(["ofici", "moneda"]), **us},
            "font": {"autor": f"{mots(1).capitalize()}, J.", "titol": mots(6), "any": str(r.randint(1890, 2024)),
                     "genere": r.choice(["llibre", "article"]), "llengua": "en", **estat, "fiabilitat": "alta"},
            "lectura": {**font, "capitol": str(r.randint(1, 20)), "pagines": "10-45"},
            "document": {"genere": "carta", **temps, **on, "arxiu": "Delft", "fiabilitat": "alta"},
            "imatge": {"genere": "quadre", "autor": f'"{enllac("persona")}"', "data": data(), **on},
            "pregunta": {**estat, "prioritat": r.choice(["alta", "mitjana", "baixa"])},
            "guia": estat, "diari": {"dia": f"2026-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}"}, "": {},
        }[tipus]

    fetes: Counter = Counter()
    for carpeta, tipus, _n, minim, maxim in TIPUS:
        (vault / carpeta).mkdir(parents=True, exist_ok=True)
        for i in range(quantes[tipus]):
            titol = f"{NOMS[tipus]} {i}" if tipus in NOMS else f"{mots(5).capitalize()} {i}"
            capcalera = {"tipus": tipus, **camps(tipus), "creada": "2026-12-22",
                         "tags": f"[tema/{r.choice(['politica', 'guerra', 'art', 'religio', 'comerç'])}]"} \
                if tipus else {"source": '"https://example.org"', "tags": "[clippings]"}
            text = "---\n" + "".join(f"{k}: {v}".rstrip() + "\n" for k, v in capcalera.items()) \
                + f"---\n\n# {titol}\n\n{cos(r.randint(minim, maxim))}\n"
            (vault / carpeta / f"{titol}.md").write_text(text, encoding="utf-8", newline="\n")
            fetes[carpeta] += 1
    (vault / "Fonts" / "PDF").mkdir(exist_ok=True)
    for i in range(quantes["font"]):  # no es llegeixen, però surten a l'arbre i als suggeriments
        (vault / "Fonts" / "PDF" / f"Autor {i}.pdf").write_bytes(b"%PDF-1.4\n")
    return fetes


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for carpeta, n in genera_recerca(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 1).items():
        print(f"{n:6}  {carpeta}")

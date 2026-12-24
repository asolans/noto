"""Línia d'ordres de Noto: el nucli sense interfície gràfica (P13).

    noto resum <carpeta>     resum d'un projecte Fàbula
    noto comprova <carpeta>  llegeix i reescriu en memòria cada .md i comprova
                             que els bytes queden idèntics (P3)
    noto nou <carpeta> <títol>  crea un projecte Fàbula nou dins de <carpeta>
    noto compila <carpeta> [-o fitxer]  el manuscrit en un sol text (o, amb
                             pandoc, en .docx, .odt, .epub, .html o .pdf)
    noto cerca <carpeta> <text>  cerca a tots els capítols i fitxes
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from . import i18n
from .i18n import _, ngettext
from .nucli import carpetes, cerca_projecte, compilacio, estadistiques, etiquetes, fitxer, gestio, historia, taula, vault
from .nucli.cerca import Opcions as OpcionsCerca
from .nucli.document import Document
from .nucli.projecte import Capitol, NoEsProjecte, Projecte


def _resum_historia(p: Projecte) -> None:
    """Personatges, llocs i temps, si les metadades en diuen res (`historia`, §18 bis)."""
    h = historia.Historia(p)
    cob = h.cobertura()
    if not (cob.pov or cob.personatges or cob.lloc or cob.data):
        return
    for titol, files in ((_("Personatges"), h.personatges()), (_("Llocs"), h.llocs())):
        files = [f for f in files if f.escenes]
        if not files:
            continue
        print()
        print(titol)
        amplada = max(len(f.nom) for f in files)
        for f in files:
            linia = ngettext("{} escena", "{} escenes", f.escenes).format(f.escenes)
            if f.pov:
                linia += " · " + _("POV a {} ({} paraules)").format(f.pov, f.paraules_pov)
            print(f"  {f.nom:<{amplada}}  {linia}" + ("" if f.fitxa else "  " + _("(sense fitxa)")))
    t = h.temps()
    if t.primera is not None:
        print()
        print(_("Temps: de {} a {} ({}) · data a {} de {} escenes · {}").format(
            t.primera.data, t.darrera.data, ngettext("{} dia", "{} dies", t.dies).format(t.dies), cob.data, cob.unitats,
            ngettext("{} salt enrere", "{} salts enrere", len(t.salts)).format(len(t.salts))))


def _on_es(d: "historia.Discrepancia") -> str:
    """L'escena o, si la data és del capítol, el capítol."""
    return _("al capítol {}").format(d.unitat.capitol.titol) if d.heretat else _("a {}").format(d.unitat.nom)


def _avisos_coherencia(p: Projecte) -> list[str]:
    """Les incoherències de les metadades dels personatges (§18 bis)."""
    avisos = []
    for d in historia.Historia(p).incoherencies():
        if d.tipus == historia.DOS_LLOCS:
            avisos.append(_("{nom} és a dos llocs el {data}: {lloc} ({escena}) i {altre} ({altra})").format(
                nom=d.nom, data=d.data, lloc=d.lloc, escena=d.unitat.nom, altre=d.altre_lloc, altra=d.altra.nom))
        elif d.tipus == historia.ABANS_DE_NEIXER:
            avisos.append(_("{} surt abans de néixer ({}): {}").format(d.nom, d.data, d.unitat.nom))
        elif d.tipus == historia.FORMAT_DATA:
            avisos.append(_("data que Fàbula no entén {}: «{}» (escriu {})").format(_on_es(d), d.data, d.forma))
        elif d.tipus == historia.DATA_NO_VALIDA:
            avisos.append(_("data que no s'entén {}: «{}»").format(_on_es(d), d.data))
        elif d.tipus == historia.DESPRES_DE_MORIR:
            avisos.append(_("{} surt després de morir ({}): {}").format(d.nom, d.data, d.unitat.nom))
        else:
            avisos.append(_("data que no s'entén a la fitxa de {}: {}: {}").format(d.nom, d.lloc, d.data))
    return avisos


def _resum(args: argparse.Namespace) -> int:
    try:
        p = Projecte.obre(args.carpeta)
    except NoEsProjecte:
        print(_("No és un projecte Fàbula (no hi ha projecte.md): {}").format(args.carpeta), file=sys.stderr)
        return 2

    capcal = p.titol + (f" — {p.autor}" if p.autor else "")
    print(capcal)
    print("=" * len(capcal))
    dades = []
    if p.idioma:
        dades.append(_("idioma: {}").format(p.idioma))
    if p.objectiu:
        dades.append(_("objectiu: {} paraules").format(p.objectiu))
    if p.data_limit:
        dades.append(_("data límit: {}").format(p.data_limit))
    if dades:
        print(" · ".join(dades))
    total = p.paraules
    linia = ngettext("{} paraula", "{} paraules", total).format(total)
    if p.objectiu:
        linia += f" ({100 * total / p.objectiu:.1f} %)"
    print(linia)
    previsio = estadistiques.previsio(p.objectiu, total, p.data_limit, p.diari)
    for text in estadistiques.linies_previsio(previsio) if previsio else []:
        print(text)

    print()
    print(ngettext("Manuscrit: {} capítol", "Manuscrit: {} capítols", len(p.capitols)).format(len(p.capitols)))
    amplada = max((len(c.titol) for c in p.capitols), default=0)
    for c in p.capitols:
        estat = c.estat or "—"
        if not p.estat_conegut(c.estat):
            estat += " (?)"
        marca = " 🔒" if c.tancat else ""
        print(f"  {c.titol:<{amplada}}  {estat:<14} {c.paraules:>7}{marca}")
        if args.escenes:
            for e in c.escenes:
                pov = c.valor_escena(e, "pov")
                extra = f"  [{pov}]" if pov else ""
                print(f"    ### {e.titol}{extra}  {c.paraules_escena(e)}")

    print()
    print(_("Fitxes"))
    for grup, fitxes in p.grups.items():
        print(f"  {grup}: {len(fitxes)}")
    _resum_historia(p)

    avisos = []
    for e, l in p.enllacos_trencats():
        avisos.append(_("enllaç trencat a {}: [[{}]]").format(e.relatiu, l.desti))
    for c in p.capitols:
        if not c.id:
            avisos.append(_("capítol sense id: {}").format(c.relatiu))
        if not p.estat_conegut(c.estat):
            avisos.append(_("estat que no és a la llista: {} ({})").format(c.estat, c.relatiu))
        for e in c.escenes:
            estat = (e.metadades or {}).get("estat")
            if estat and not p.estat_conegut(estat):
                avisos.append(_("estat que no és a la llista: {} ({})").format(estat, f"{c.relatiu} › {e.titol}"))
    for copia in p.conflictes:
        avisos.append(_("còpia en conflicte de {}: {}").format(copia.relatiu_original, copia.relatiu))
    for e in p.amb_marques_de_git():
        avisos.append(_("marques de conflicte de git a {}").format(e.relatiu))
    for err in p.errors:
        avisos.append(_("no s'ha pogut llegir {}: {}").format(err.relatiu, err.missatge))
    avisos += _avisos_coherencia(p)
    if avisos:
        print()
        print(_("Avisos"))
        for a in avisos:
            print(f"  - {a}")

    if p.diari:
        darrer = p.diari[-1]
        print()
        print(_("Diari: {} dies; el darrer, {} ({} paraules)").format(len(p.diari), darrer.data, darrer.paraules))
    return 0


def _comprova(args: argparse.Namespace) -> int:
    arrel = Path(args.carpeta)
    bons, dolents = 0, []
    for cami in sorted(arrel.rglob("*.md")):
        relatiu = cami.relative_to(arrel)
        if any(part.startswith(".") for part in relatiu.parts) or cami.is_symlink():
            continue
        try:
            llegit = fitxer.llegeix(cami)
        except UnicodeDecodeError:
            dolents.append((relatiu, _("no és UTF-8")))
            continue
        tornada = fitxer.codifica(Document.de_text(llegit.text).text(), llegit.bom)
        if tornada == cami.read_bytes():
            bons += 1
        else:
            dolents.append((relatiu, _("els bytes no coincideixen")))
    for relatiu, motiu in dolents:
        print(f"✗ {relatiu}: {motiu}")
    print(_("{} fitxers idèntics, {} amb diferències").format(bons, len(dolents)))
    return 1 if dolents else 0


def _nou(args: argparse.Namespace) -> int:
    try:
        arrel = gestio.crea_projecte(Path(args.carpeta), args.titol, args.autor, args.idioma,
                                     primer_capitol=gestio.titol_primer_capitol(args.idioma))
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    print(arrel)
    return 0


def _compila(args: argparse.Namespace) -> int:
    try:
        p = Projecte.obre(args.carpeta)
    except NoEsProjecte:
        print(_("No és un projecte Fàbula (no hi ha projecte.md): {}").format(args.carpeta), file=sys.stderr)
        return 2
    opcions = compilacio.Opcions(escenes=args.escenes, paragrafs=args.paragrafs,
                                 titols_capitol=not args.sense_titols, salt_de_pagina=args.salt_de_pagina,
                                 conserva_marques=args.conserva_marques, conserva_notes=args.conserva_notes,
                                 etiquetes=args.etiquetes, pdf=args.pdf)
    capitols = None
    if args.capitols:
        try:
            capitols = compilacio.tria_capitols(p.capitols, args.capitols)
        except ValueError as e:
            print(_("--capitols: {}").format(e), file=sys.stderr)
            return 2
    r = compilacio.compila(p, opcions, capitols)
    if args.coberta:
        r.coberta = Path(args.coberta).expanduser()
        if not r.coberta.is_file() or r.coberta.suffix.lower() not in compilacio.FORMATS_COBERTA:
            print(_("--coberta: cal una imatge JPG, PNG o GIF que existeixi: {}").format(args.coberta), file=sys.stderr)
            return 2
    if args.sortida:
        try:
            compilacio.exporta(r, args.sortida)
        except (compilacio.ErrorExportacio, OSError) as e:
            print(e, file=sys.stderr)
            return 2
    else:
        sys.stdout.write(r.text)
    noms = {"todo": "TODO", "dubte": "[?]", "adjunt": _("adjunt tret")}
    for a in r.avisos:
        print(f"{a.relatiu}:{a.linia}: {noms[a.tipus]}: {a.text}", file=sys.stderr)
    if args.sortida:
        print(ngettext("{} capítol compilat a {}", "{} capítols compilats a {}", r.capitols)
              .format(r.capitols, args.sortida), file=sys.stderr)
    return 0


def _textos_i_noms(args: argparse.Namespace):
    """(textos, nom de cada clau) del projecte o, amb --vault, del vault; None si no s'hi pot llegir."""
    if args.vault:
        arrel = Path(args.carpeta)
        if not arrel.is_dir():
            print(_("No és una carpeta: {}").format(args.carpeta), file=sys.stderr)
            return None
        textos = vault.Textos(arrel).textos()

        def nom(clau) -> str:
            return clau.relative_to(arrel).as_posix()
    else:
        try:
            p = Projecte.obre(args.carpeta)
        except NoEsProjecte:
            print(_("No és un projecte Fàbula (no hi ha projecte.md): {}").format(args.carpeta), file=sys.stderr)
            return None
        textos = cerca_projecte.textos(p, args.ambit)

        def nom(clau) -> str:
            return clau.relatiu
    return textos, nom


def _cerca(args: argparse.Namespace) -> int:
    opcions = OpcionsCerca(args.majuscules, args.accents, args.paraula, args.escenes)
    llegit = _textos_i_noms(args)
    if llegit is None:
        return 2
    textos, nom = llegit
    if not cerca_projecte.es_ordre(args.ordre):
        print(_("Ordre desconegut: {} (arbre, rellevancia, coincidencies, titol, modificat o camp:clau)").format(args.ordre),
              file=sys.stderr)
        return 2
    r = cerca_projecte.cerca(textos, args.text, opcions, maxim=args.maxim)
    if r.error:
        print(_("No s'entén la consulta: {}").format(r.error), file=sys.stderr)
        return 2
    # Com al panell: la rellevància, les coincidències i la data, de més a menys d'entrada.
    descendent = args.desc if args.desc is not None else args.ordre in cerca_projecte.DE_MES_A_MENYS
    r.documents = cerca_projecte.ordena(r.documents, args.ordre, descendent, r.cercats, args.text, opcions, r.arbre)
    for doc in r.documents:
        if not doc.total:  # una consulta que hi encaixa sense marcar-hi res (`NOT …`)
            print(nom(doc.clau))
        for c in doc.coincidencies:
            escena = f"[{c.escena}] " if c.escena is not None else ""
            print(f"{nom(doc.clau)}:{c.linia}: {escena}{c.abans}{c.trobat}{c.despres}")
    if r.retallat:
        print(_("… se n'han mostrat {} de {}").format(args.maxim, r.total), file=sys.stderr)
    print(ngettext("{} coincidència en {} document", "{} coincidències en {} documents", r.total)
          .format(r.total, len(r.documents)), file=sys.stderr)
    return 0 if r.documents else 1


def _agrupa(args: argparse.Namespace) -> int:
    llegit = _textos_i_noms(args)
    if llegit is None:
        return 2
    textos, nom = llegit
    if args.consulta:  # només els que troba la consulta
        r = cerca_projecte.cerca(textos, args.consulta, OpcionsCerca(escenes=args.escenes), maxim=0)
        if r.error:
            print(_("No s'entén la consulta: {}").format(r.error), file=sys.stderr)
            return 2
        trobats = {d.clau for d in r.documents}
        textos = [(c, t) for c, t in textos if c in trobats]
    es_capitol = lambda c: isinstance(c, Capitol)  # noqa: E731
    if not args.camp:
        for clau, n in carpetes.claus(textos, args.escenes, es_capitol):
            print(f"{clau}\t{n}")
        return 0
    grups = carpetes.agrupa(textos, args.camp, args.escenes, es_capitol,
                            carpetes.PER_NOMBRE if args.nombre else carpetes.PER_VALOR)

    def mostra(c: carpetes.Carpeta, sagnat: str) -> None:
        print(f"{sagnat}{c.nom} ({c.total})")
        for f in c.filles:
            mostra(f, sagnat + "  ")
        for e in c.entrades:
            escena = f" › {e.escena}" if e.escena else ""
            print(f"{sagnat}    {nom(e.clau)}{escena}")

    for c in grups:
        mostra(c, "")
    return 0 if any(not c.sense_valor for c in grups) else 1


def _taula(args: argparse.Namespace) -> int:
    llegit = _textos_i_noms(args)
    if llegit is None:
        return 2
    textos, nom = llegit
    t = taula.fes(textos, args.consulta or "", args.columnes, args.escenes)
    if t.error:
        print(_("No s'entén la consulta: {}").format(t.error), file=sys.stderr)
        return 2
    ordre = taula.TITOL if args.ordre == cerca_projecte.TITOL else args.ordre
    print("\t".join([_("document"), *t.columnes]))
    for f in taula.ordena(t, ordre, args.desc):
        escena = f" › {f.entrada.escena}" if f.entrada.escena else ""
        print("\t".join([nom(f.entrada.clau) + escena, *f.valors]))
    return 0 if t.files else 1


def main(argv: list[str] | None = None) -> int:
    # L'idioma dels missatges, el de l'entorn (LANGUAGE, LANG…) si n'hi ha traducció (P12).
    i18n.posa_idioma(i18n.tria(i18n.SISTEMA, i18n.idiomes_de_l_entorn()))
    parser = argparse.ArgumentParser(prog="noto", description=_("Noto, des de la línia d'ordres."))
    parser.add_argument("--version", action="version", version=f"noto {__version__}")
    sub = parser.add_subparsers(dest="ordre", required=True)

    r = sub.add_parser("resum", help=_("resum d'un projecte Fàbula"))
    r.add_argument("carpeta")
    r.add_argument("-e", "--escenes", action="store_true", help=_("mostra també les escenes"))
    r.set_defaults(fn=_resum)

    c = sub.add_parser("comprova", help=_("comprova que llegir i desar no canvia cap byte"))
    c.add_argument("carpeta")
    c.set_defaults(fn=_comprova)

    n = sub.add_parser("nou", help=_("crea un projecte Fàbula nou"))
    n.add_argument("carpeta", help=_("la carpeta on es crea (el projecte en serà una subcarpeta)"))
    n.add_argument("titol")
    n.add_argument("--autor")
    n.add_argument("--idioma", default="ca")
    n.set_defaults(fn=_nou)

    k = sub.add_parser("compila", help=_("compila el manuscrit en un sol text"))
    k.add_argument("carpeta")
    k.add_argument("-o", "--sortida", help=_("fitxer de sortida; el format és el de l'extensió (sense, a la sortida estàndard)"))
    k.add_argument("--escenes", choices=[compilacio.ESCENES_SEPARADOR, compilacio.ESCENES_TITOLS, compilacio.ESCENES_RES],
                   default=compilacio.ESCENES_SEPARADOR, help=_("com es veuen les escenes (per defecte, %(default)s)"))
    k.add_argument("--paragrafs", choices=[compilacio.PARAGRAFS_AUTO, compilacio.PARAGRAFS_LINIA, compilacio.PARAGRAFS_MARKDOWN],
                   default=compilacio.PARAGRAFS_AUTO, help=_("què és un paràgraf (per defecte, %(default)s)"))
    k.add_argument("--sense-titols", action="store_true", help=_("no posa el títol de cada capítol"))
    k.add_argument("--salt-de-pagina", action="store_true", help=_("cada capítol comença en una pàgina nova"))
    k.add_argument("--conserva-marques", action="store_true", help=_("deixa les marques de revisió tal com són"))
    k.add_argument("--conserva-notes", action="store_true", help=_("deixa les notes %%%% %%%% tal com són"))
    k.add_argument("--etiquetes", choices=list(etiquetes.MODES), default=etiquetes.SIGNE,
                   help=_("què es fa amb les #etiquetes: sense el #, tal com són o fora (per defecte, %(default)s)"))
    k.add_argument("--capitols", metavar="1-3,5", help=_("només aquests capítols (posicions des d'1, en l'ordre del manuscrit)"))
    k.add_argument("--pdf", choices=list(compilacio.PDFS), default=compilacio.PDF_LLIBRE_15X23,
                   help=_("l'aspecte del PDF amb Typst: un llibre de cada mida o el manuscrit per enviar"))
    k.add_argument("--coberta", metavar=_("IMATGE"),
                   help=_("la imatge de la coberta de l'EPUB (JPG, PNG o GIF), en lloc de coberta.jpg del projecte"))
    k.set_defaults(fn=_compila)

    s = sub.add_parser("cerca", help=_("cerca a tots els capítols i fitxes"),
                       description=_("Cerca un text o fa una consulta: AND, OR, NOT, parèntesis, "
                                     "\"frases\", comodins (cas*), NEAR, NEAR/5, NEAR/S, NEAR/P, tag:nom "
                                     "i camps de la capçalera (estat:esborrany, data>=1657)."))
    s.add_argument("carpeta", help=_("el projecte o, amb --vault, el vault"))
    s.add_argument("text")
    s.add_argument("--vault", action="store_true", help=_("la carpeta és un vault d'Obsidian i no un projecte"))
    s.add_argument("--ambit", choices=[cerca_projecte.TOT, cerca_projecte.MANUSCRIT, cerca_projecte.FITXES],
                   default=cerca_projecte.TOT, help=_("on es cerca (per defecte, %(default)s)"))
    s.add_argument("-m", "--majuscules", action="store_true", help=_("distingeix majúscules"))
    s.add_argument("-a", "--accents", action="store_true", help=_("distingeix accents"))
    s.add_argument("-p", "--paraula", action="store_true", help=_("només paraules senceres"))
    s.add_argument("-e", "--escenes", action="store_true",
                   help=_("amb una consulta, cada escena del manuscrit per separat (amb els camps heretats del capítol)"))
    s.add_argument("-o", "--ordre", default=cerca_projecte.ARBRE, metavar="ORDRE",
                   help=_("ordre dels documents: arbre, rellevancia, coincidencies, titol, modificat o camp:clau "
                          "(per defecte, %(default)s)"))
    s.add_argument("-d", "--desc", action="store_true", default=None,
                   help=_("en ordre descendent (per defecte, amb rellevancia, coincidencies i modificat)"))
    s.add_argument("--asc", action="store_false", dest="desc", help=_("en ordre ascendent"))
    s.add_argument("-n", "--maxim", type=int, default=cerca_projecte.MAXIM_PER_DEFECTE,
                   help=_("quantes se'n mostren com a molt (per defecte, %(default)s)"))
    s.set_defaults(fn=_cerca)

    g = sub.add_parser("agrupa", help=_("agrupa els documents pel valor d'un camp (carpetes dinàmiques)"),
                       description=_("Una carpeta per a cada valor del camp, amb els documents que el tenen; "
                                     "les dates, per anys i mesos. Sense camp, llista els camps que hi ha."))
    g.add_argument("carpeta", help=_("el projecte o, amb --vault, el vault"))
    g.add_argument("camp", nargs="?", help=_("la clau de la capçalera (estat, autor, any…)"))
    g.add_argument("--vault", action="store_true", help=_("la carpeta és un vault d'Obsidian i no un projecte"))
    g.add_argument("--ambit", choices=[cerca_projecte.TOT, cerca_projecte.MANUSCRIT, cerca_projecte.FITXES],
                   default=cerca_projecte.TOT, help=_("on es mira (per defecte, %(default)s)"))
    g.add_argument("-e", "--escenes", action="store_true",
                   help=_("cada escena del manuscrit per separat (amb els camps heretats del capítol)"))
    g.add_argument("-c", "--consulta", help=_("només els documents que troba aquesta consulta"))
    g.add_argument("--nombre", action="store_true", help=_("les carpetes amb més documents, primer"))
    g.set_defaults(fn=_agrupa)

    t = sub.add_parser("taula", help=_("els documents que troba una consulta, amb els camps en columnes"),
                       description=_("Una fila per document i una columna per camp de la capçalera, separades per "
                                     "tabuladors (es pot obrir amb un full de càlcul). `agrupa` sense camp llista "
                                     "els camps que hi ha."))
    t.add_argument("carpeta", help=_("el projecte o, amb --vault, el vault"))
    t.add_argument("columnes", nargs="*", help=_("les claus de la capçalera (data, lloc, estat…)"))
    t.add_argument("--vault", action="store_true", help=_("la carpeta és un vault d'Obsidian i no un projecte"))
    t.add_argument("--ambit", choices=[cerca_projecte.TOT, cerca_projecte.MANUSCRIT, cerca_projecte.FITXES],
                   default=cerca_projecte.TOT, help=_("on es mira (per defecte, %(default)s)"))
    t.add_argument("-e", "--escenes", action="store_true",
                   help=_("cada escena del manuscrit per separat (amb els camps heretats del capítol)"))
    t.add_argument("-c", "--consulta", help=_("només els documents que troba aquesta consulta"))
    t.add_argument("-o", "--ordre", help=_("la columna que ordena, o titol (per defecte, l'ordre de l'arbre)"))
    t.add_argument("-d", "--desc", action="store_true", help=_("en ordre descendent"))
    t.set_defaults(fn=_taula)

    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())

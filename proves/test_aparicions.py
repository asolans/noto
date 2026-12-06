import unittest

from noto.nucli import aparicions as ap
from noto.nucli import cerca_projecte as cp
from noto.nucli.projecte import Projecte

from .base import FABULA_LOREM


def fitxa(p: Projecte, titol: str):
    return next(f for f in p.fitxes if f.titol == titol)


class Aparicions(unittest.TestCase):
    def setUp(self):
        self.p = Projecte.obre(FABULA_LOREM)

    def troba(self, titol: str, textos=None):
        return ap.troba(self.p, fitxa(self.p, titol), textos or cp.textos(self.p, cp.MANUSCRIT))

    def test_metadades_enllacos_i_mencions(self):
        r = self.troba("Anna Puig")
        llocs = [(a.capitol.titol, a.escena, a.motius, a.heretats) for a in r]
        self.assertEqual(llocs, [
            ("Pròleg", None, (ap.ENLLAC,), ()),  # [[Anna Puig]], al capítol sense escenes
            ("Lorem ipsum", "Dolor sit amet", (ap.PERSONATGE,), (ap.PERSONATGE,)),  # del capítol
            ("Lorem ipsum", "Consectetur", (ap.POV, ap.PERSONATGE, ap.ENLLAC), (ap.POV,)),  # [[La Puig]]
            ("Dolor: sit amet", "Sed ut perspiciatis", (ap.PERSONATGE,), (ap.PERSONATGE,)),
            ("consectetur", "Quis autem", (ap.POV, ap.MENCIO), ()),  # «L'Anna», per l'àlies
        ])
        self.assertEqual(ap.resum(r), ap.Resum(5, 4, 2))

    def test_salta_a_la_primera_mencio_o_al_titol_de_l_escena(self):
        textos = dict((c, t) for c, t in cp.textos(self.p, cp.MANUSCRIT))
        pro, dolor, *_ = self.troba("Anna Puig")
        self.assertEqual(textos[pro.capitol][pro.inici:pro.fi], "[[Anna Puig]]")
        self.assertEqual(pro.mencions, 1)
        self.assertTrue(textos[dolor.capitol][dolor.inici:].startswith("### Dolor sit amet"))
        self.assertEqual(dolor.mencions, 0)

    def test_no_compten_comentaris_codi_ni_capcalera(self):
        capitol = self.p.capitols[0]
        text = ("---\ntitol: Prova\npov: Ningú\n---\n\nAnna Puig hi és. <!-- Anna --> `Anna` %% Anna %%\n\n"
                "```\nAnna\n```\n")
        r = self.troba("Anna Puig", [(capitol, text)])
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0].motius, r[0].mencions), ((ap.MENCIO,), 1))  # «Anna Puig» una vegada

    def test_noms_llargs_primer(self):
        self.assertEqual(ap.noms(fitxa(self.p, "Anna Puig")), ["Anna Puig", "La Puig", "Anna"])

    def test_sense_aparicions(self):
        self.assertEqual(self.troba("Idees"), [])
        self.assertEqual(ap.resum([]), ap.Resum(0, 0, 0))


if __name__ == "__main__":
    unittest.main()

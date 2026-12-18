"""Mida de les imatges `![[…]]` a l'editor (`01 - Format.md`, §6 bis)."""

import unittest

from noto.nucli.imatges import encaixa, esquerra, mida_demanada


class MidaDemanada(unittest.TestCase):
    def test_formes(self):
        self.assertEqual(mida_demanada("200"), (200, None))
        self.assertEqual(mida_demanada("200x100"), (200, 100))
        self.assertEqual(mida_demanada(" 200 x 100 "), (200, 100))
        self.assertEqual(mida_demanada(None), (None, None))
        self.assertEqual(mida_demanada("un retrat"), (None, None))
        self.assertEqual(mida_demanada("0"), (None, None))


class Encaixa(unittest.TestCase):
    def test_natural_si_hi_cap(self):
        self.assertEqual(encaixa((120, 80), (None, None), 470, 400), (120, 80))

    def test_mai_mes_ampla_que_la_columna(self):
        self.assertEqual(encaixa((2000, 600), (None, None), 470, 400), (470, 141))

    def test_mai_mes_alta_que_el_maxim(self):
        self.assertEqual(encaixa((400, 3000), (None, None), 470, 400), (53, 400))

    def test_amplada_demanada_pot_ampliar(self):
        self.assertEqual(encaixa((120, 80), (300, None), 470, 400), (300, 200))

    def test_amplada_demanada_dins_dels_marges(self):
        self.assertEqual(encaixa((120, 80), (900, None), 470, 400), (470, 313))

    def test_amplada_i_alcada_conserven_la_proporcio(self):
        self.assertEqual(encaixa((200, 100), (100, 100), 470, 400), (100, 50))

    def test_sense_lloc(self):
        self.assertIsNone(encaixa((0, 80), (None, None), 470, 400))
        self.assertIsNone(encaixa((120, 80), (None, None), 0, 400))


if __name__ == "__main__":
    unittest.main()


class Esquerra(unittest.TestCase):
    def test_centrada_si_es_mes_estreta(self):
        self.assertEqual(esquerra(470, 120), 175)

    def test_d_un_marge_a_l_altre_si_l_omple(self):
        self.assertEqual(esquerra(470, 470), 0)
        self.assertEqual(esquerra(470, 500), 0)  # mai abans del marge



class ImatgesMarkdown(unittest.TestCase):
    def test_a_la_linia(self):
        from noto.nucli.imatges import markdown
        linia = ('[![](https://x.org/a_(b).jpg?u=1)](https://p.org) i ![foto|200](<imatges/la foto.png> "t") '
                 '![[n.png]] ![alt](img/x%20y.png) `codi` [no](a.png)')
        trobades = markdown(linia)
        self.assertEqual([m.desti for m in trobades], ["https://x.org/a_(b).jpg?u=1", "imatges/la foto.png",
                                                        "img/x%20y.png"])
        self.assertEqual([m.mida for m in trobades], [None, "200", None])
        self.assertEqual([m.de_la_xarxa for m in trobades], [True, False, False])
        self.assertEqual(linia[trobades[0].inici:trobades[0].fi], "![](https://x.org/a_(b).jpg?u=1)")

    def test_de_la_xarxa_i_locals(self):
        from noto.nucli.imatges import cami_local, es_de_la_xarxa
        self.assertTrue(es_de_la_xarxa("HTTPS://x.org/a.png") and es_de_la_xarxa(" http://x/a "))
        for no in ("ftp://x/a.png", "a.png", "file:///a.png", "data:image/png;base64,AA"):
            self.assertFalse(es_de_la_xarxa(no), no)
        self.assertEqual(cami_local("img/x%20y.png"), "img/x y.png")


class LlegirDeLaXarxa(unittest.TestCase):
    """`xarxa.llegeix`, contra un servidor de prova d'aquest ordinador."""

    @classmethod
    def setUpClass(cls):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Servei(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/imatge.png":
                    cos = b"\x89PNG" + b"x" * 100
                elif self.path == "/gran.png":
                    cos = b"y" * 5000
                elif self.path == "/agent":
                    cos = self.headers.get("User-Agent", "").encode()
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(cos)))
                self.end_headers()
                self.wfile.write(cos)

            def log_message(self, *args):
                pass

        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Servei)
        cls.adreca = f"http://127.0.0.1:{cls.servidor.server_address[1]}"
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def test_llegeix(self):
        from noto import __version__
        from noto.nucli.xarxa import NoEsPotLlegir, llegeix
        self.assertEqual(llegeix(self.adreca + "/imatge.png"), b"\x89PNG" + b"x" * 100)
        self.assertEqual(llegeix(self.adreca + "/agent"), f"Noto/{__version__}".encode())
        with self.assertRaises(NoEsPotLlegir):
            llegeix(self.adreca + "/gran.png", mida_maxima=1000)  # massa gran
        with self.assertRaises(NoEsPotLlegir):
            llegeix(self.adreca + "/no-hi-es.png")
        with self.assertRaises(NoEsPotLlegir):
            llegeix("file:///etc/passwd")  # només http i https

"""Les proves comparen els textos en català, l'idioma del codi: la línia d'ordres, que
tria l'idioma de l'entorn (P12), ha de fer servir el català encara que el sistema sigui
en un altre idioma."""

import os

os.environ["LANGUAGE"] = "ca"

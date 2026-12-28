"""Les contrasenyes, al clauer del sistema (`01 - Format.md`, §36). Mai en un fitxer de Noto.

- Linux: `libsecret`, amb ctypes (el Clauer de GNOME, KWallet; dins d'un Flatpak, el portal de
  secrets, sense cap permís).
- Windows: el Gestor de credencials.

Si no n'hi ha cap (o és tancat i l'usuari no l'obre), `desa` torna fals i `llegeix`, `None`: la
contrasenya es torna a demanar a cada sessió. Pot trigar, perquè el sistema pot demanar d'obrir
el clauer: s'ha de cridar des d'un fil a part.
"""

from __future__ import annotations

import ctypes
import sys
from contextlib import contextmanager
from functools import lru_cache

SERVEI = "io.github.asolans.Noto"


def desa(compte: str, contrasenya: str) -> bool:
    return _desa(compte, contrasenya)


def llegeix(compte: str) -> str | None:
    return _llegeix(compte)


def esborra(compte: str) -> None:
    _esborra(compte)


if sys.platform == "win32":
    from ctypes import wintypes

    _GENERIC, _LOCAL_MACHINE = 1, 2  # CRED_TYPE_GENERIC, CRED_PERSIST_LOCAL_MACHINE

    class _Credencial(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
            ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
        ]

    @lru_cache(maxsize=1)
    def _api():
        a = ctypes.WinDLL("advapi32", use_last_error=True)
        a.CredWriteW.argtypes = [ctypes.POINTER(_Credencial), wintypes.DWORD]
        a.CredWriteW.restype = wintypes.BOOL
        a.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                ctypes.POINTER(ctypes.POINTER(_Credencial))]
        a.CredReadW.restype = wintypes.BOOL
        a.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        a.CredDeleteW.restype = wintypes.BOOL
        a.CredFree.argtypes = [ctypes.c_void_p]
        a.CredFree.restype = None
        return a

    def _desa(compte: str, contrasenya: str) -> bool:
        dades = contrasenya.encode("utf-8")
        blob = ctypes.create_string_buffer(dades, len(dades) or 1)
        c = _Credencial(Type=_GENERIC, TargetName=f"{SERVEI}/{compte}", CredentialBlobSize=len(dades),
                        CredentialBlob=ctypes.cast(blob, ctypes.POINTER(ctypes.c_char)),
                        Persist=_LOCAL_MACHINE, UserName=compte)
        return bool(_api().CredWriteW(ctypes.byref(c), 0))

    def _llegeix(compte: str) -> str | None:
        p = ctypes.POINTER(_Credencial)()
        if not _api().CredReadW(f"{SERVEI}/{compte}", _GENERIC, 0, ctypes.byref(p)):
            return None
        try:
            c = p.contents
            return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-8", "replace")
        finally:
            _api().CredFree(p)

    def _esborra(compte: str) -> None:
        _api().CredDeleteW(f"{SERVEI}/{compte}", _GENERIC, 0)

elif sys.platform.startswith("linux"):
    @lru_cache(maxsize=1)
    def _api():
        """(glib, libsecret, esquema), o `None` si no hi són."""
        P, S = ctypes.c_void_p, ctypes.c_char_p
        try:
            g, s = ctypes.CDLL("libglib-2.0.so.0"), ctypes.CDLL("libsecret-1.so.0")
            for f, retorn, arguments in (
                (g.g_hash_table_new, P, [P, P]), (g.g_hash_table_insert, ctypes.c_int, [P, P, P]),
                (g.g_hash_table_unref, None, [P]), (g.g_error_free, None, [P]),
                (s.secret_schema_newv, P, [S, ctypes.c_int, P]),
                (s.secret_password_storev_sync, ctypes.c_int, [P, P, S, S, S, P, P]),
                (s.secret_password_lookupv_sync, P, [P, P, P, P]),
                (s.secret_password_clearv_sync, ctypes.c_int, [P, P, P, P]),
                (s.secret_password_free, None, [P]),
            ):
                f.restype, f.argtypes = retorn, arguments
        except (OSError, AttributeError):
            return None
        with _taula(g, {b"compte": None}) as tipus:  # None: 0, SECRET_SCHEMA_ATTRIBUTE_STRING
            esquema = s.secret_schema_newv(SERVEI.encode(), 0, tipus)
        return g, s, esquema

    @contextmanager
    def _taula(g, valors: dict):
        """Un GHashTable de cadenes. No en fa còpia: els textos han de viure mentre es fa servir."""
        t = g.g_hash_table_new(ctypes.cast(g.g_str_hash, ctypes.c_void_p),
                               ctypes.cast(g.g_str_equal, ctypes.c_void_p))
        vius = []
        try:
            for clau, valor in valors.items():
                k = ctypes.create_string_buffer(clau)
                v = ctypes.create_string_buffer(valor) if valor is not None else None
                vius += [k, v]
                g.g_hash_table_insert(t, ctypes.addressof(k), ctypes.addressof(v) if v is not None else None)
            yield t
        finally:
            g.g_hash_table_unref(t)

    def _crida(funcio: str, compte: str, *arguments):
        """El resultat, o `None` si ha fallat (no hi ha clauer, o l'usuari no l'ha volgut obrir)."""
        api = _api()
        if api is None or "\0" in compte:
            return None
        g, s, esquema = api
        error = ctypes.c_void_p()
        with _taula(g, {b"compte": compte.encode("utf-8")}) as atributs:
            resultat = getattr(s, funcio)(esquema, atributs, *arguments, None, ctypes.byref(error))
        if error.value:
            g.g_error_free(error)
            return None
        return resultat

    def _desa(compte: str, contrasenya: str) -> bool:
        return bool(_crida("secret_password_storev_sync", compte, None, f"Noto: {compte}".encode("utf-8"),
                           contrasenya.encode("utf-8")))

    def _llegeix(compte: str) -> str | None:
        p = _crida("secret_password_lookupv_sync", compte)
        if not p:
            return None
        try:
            return ctypes.string_at(p).decode("utf-8", "replace")
        finally:
            _api()[1].secret_password_free(p)

    def _esborra(compte: str) -> None:
        _crida("secret_password_clearv_sync", compte)

else:
    def _desa(compte: str, contrasenya: str) -> bool:
        return False

    def _llegeix(compte: str) -> str | None:
        return None

    def _esborra(compte: str) -> None:
        pass

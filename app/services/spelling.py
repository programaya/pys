"""Corrector local Hunspell; no descarga ni transmite el texto del usuario."""
from __future__ import annotations
import ctypes
import ctypes.util
from pathlib import Path


class SpellChecker:
    """Administra un diccionario Hunspell y ofrece consultas y sugerencias."""
    def __init__(self, directory: Path = Path('/usr/share/hunspell'), language: str = 'es_AR') -> None:
        libname = ctypes.util.find_library('hunspell-1.7') or ctypes.util.find_library('hunspell')
        aff, dic = directory / f'{language}.aff', directory / f'{language}.dic'
        if not libname or not aff.is_file() or not dic.is_file():
            raise RuntimeError('No se encontró Hunspell o el diccionario español de Argentina (es_AR).')
        self.lib = ctypes.CDLL(libname)
        self.lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]; self.lib.Hunspell_create.restype = ctypes.c_void_p
        self.lib.Hunspell_destroy.argtypes = [ctypes.c_void_p]
        self.lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]; self.lib.Hunspell_spell.restype = ctypes.c_int
        self.lib.Hunspell_suggest.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)), ctypes.c_char_p]; self.lib.Hunspell_suggest.restype = ctypes.c_int
        self.lib.Hunspell_free_list.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p)), ctypes.c_int]
        self.handle = self.lib.Hunspell_create(bytes(aff), bytes(dic))
        if not self.handle: raise RuntimeError('No se pudo abrir el diccionario es_AR.')
        # Los diccionarios instalados declaran su codificación en el archivo AFF.
        self.lib.Hunspell_get_dic_encoding.argtypes = [ctypes.c_void_p]; self.lib.Hunspell_get_dic_encoding.restype = ctypes.c_char_p
        self.encoding = self.lib.Hunspell_get_dic_encoding(self.handle).decode('ascii')

    def check(self, word: str) -> bool:
        """Indica si el diccionario acepta la palabra; no modifica su contenido."""
        try: return bool(self.lib.Hunspell_spell(self.handle, word.encode(self.encoding)))
        except UnicodeEncodeError: return True

    def suggest(self, word: str) -> list[str]:
        """Devuelve sugerencias y libera la memoria reservada por Hunspell."""
        try: encoded = word.encode(self.encoding)
        except UnicodeEncodeError: return []
        items = ctypes.POINTER(ctypes.c_char_p)()
        count = self.lib.Hunspell_suggest(self.handle, ctypes.byref(items), encoded)
        try: return [items[i].decode(self.encoding, errors='replace') for i in range(count)]
        finally:
            if count > 0: self.lib.Hunspell_free_list(self.handle, ctypes.byref(items), count)

    def close(self) -> None:
        """Libera el diccionario; las consultas posteriores no son válidas."""
        if self.handle:
            self.lib.Hunspell_destroy(self.handle); self.handle = None

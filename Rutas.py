import hashlib
import os
import sys

NOMBRE_APP = "OrganizadorArchivos"

def obtenerCarpetaDatos():
    """Devuelve la carpeta fija para configuración, caché y temporales."""
    base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    rutaDatos = os.path.join(base, NOMBRE_APP)
    os.makedirs(rutaDatos, exist_ok = True)
    return rutaDatos


def obtenerRutaCache(directorioDestino):
    """Genera un archivo de caché único por cada carpeta destino dentro de datos."""
    carpetaCache = os.path.join(obtenerCarpetaDatos(), "cache")
    os.makedirs(carpetaCache, exist_ok = True)

    rutaNormalizada = os.path.abspath(directorioDestino).lower()
    identificador = hashlib.md5(str(rutaNormalizada).encode("utf-8")).hexdigest()[:12]
    return os.path.join(carpetaCache, f"embeddings_{identificador}.pkl")


def obtenerCarpetaTemp():
    """Carpeta interna para audios y fotogramas temporales."""
    rutaTemp = os.path.join(obtenerCarpetaDatos(), "temp")
    os.makedirs(rutaTemp, exist_ok = True)
    return rutaTemp


def obtenerRutaRecurso(rutaRelativa):
    """Resuelve rutas de iconos tanto en desarrollo como empaquetado en .exe."""
    base = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base, rutaRelativa)
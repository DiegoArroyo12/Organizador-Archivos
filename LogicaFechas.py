import os
import re
import subprocess
import imageio_ffmpeg
from datetime import datetime
from typing import Any
from PIL import Image
from Helpers import log, MESES

archivoFuente = "LogicaFechas"

def convertirCoordenadaGps(valores, referencia):
    try:
        grados = float(valores[0])
        minutos = float(valores[1])
        segundos = float(valores[2])
        decimal = grados + (minutos / 60.0) + (segundos / 3600.0)
        if referencia in ("S", "W"):
            decimal = -decimal
        return round(decimal, 5)
    except Exception as error:
        log(archivoFuente, f"Error al convertir coordenadas: {error}")
        return None

def obtenerFechaArchivo(rutaArchivo):
    try:
        timestamp = min(os.path.getmtime(rutaArchivo), os.path.getctime(rutaArchivo))
        return datetime.fromtimestamp(timestamp)
    except Exception as error:
        log(archivoFuente, f"Error al obtener fecha de archivo: {error}")
        return None

def crearDatosBase() -> dict[str, Any]:
    return {
        "fecha": None,
        "origenFecha": "Archivo",
        "ubicación": "Sin Ubicación",
        "dispositivo": "Desconocido",
        "resolución": "-"
    }

def obtenerMetadatosImagen(rutaArchivo):
    datos = crearDatosBase()

    try:
        with Image.open(rutaArchivo) as img:
            datos["resolución"] = f"{img.width} x {img.height}"
            exif = img.getexif()

            if exif:
                marca = str(exif.get(271, "")).strip()
                modelo = str(exif.get(272, "")).strip()
                dispositivo = f"{marca} {modelo}".strip()
                if dispositivo:
                    datos["dispositivo"] = dispositivo

                # Busca fecha en ExifIFD (DateTimeOriginal) o raiz
                exifSub = exif.get_ifd(0x8769) or {}
                fechaTexto = (
                    exifSub.get(36867)
                    or exifSub.get(36868)
                    or exif.get(306)
                )
                if fechaTexto:
                    limpia = str(fechaTexto).strip().split("\x00")[0][:19]
                    datos["fecha"] = datetime.strptime(limpia, "%Y:%m:%d %H:%M:%S")
                    datos["origenFecha"] = "Metadato"

                # Busca coordenadas en GPSInfo
                gpsInfo = exif.get_ifd(0x8825)
                if gpsInfo and 2 in gpsInfo and 4 in gpsInfo:
                    lat = convertirCoordenadaGps(gpsInfo[2], gpsInfo.get(1, "N"))
                    lon = convertirCoordenadaGps(gpsInfo[4], gpsInfo.get(3, "E"))
                    if lat is not None and lon is not None:
                        datos["ubicación"] = f"{lat}, {lon}"
    except Exception as error:
        log(archivoFuente, f"Error al obtener metadatos de la imagen: {error}")
        pass

    return datos

class OrganizadorFechas:
    def __init__(self):
        self.rutaFfmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    def obtenerMetadatosVideo(self, rutaArchivo):
        datos = crearDatosBase()

        try:
            comando = [self.rutaFfmpeg, "-i", rutaArchivo]
            resultado = subprocess.run(
                comando,
                stdout = subprocess.PIPE,
                stderr = subprocess.PIPE,
                text = True,
                encoding = "utf-8",
                errors = "ignore",
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            salida = resultado.stderr

            # Fecha de creación
            matchFecha = re.search(r"creation_time\s*:\s*(\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2})", salida)
            if matchFecha:
                limpia = matchFecha.group(1).replace("T", " ")
                datos["fecha"] = datetime.strptime(limpia, "%Y-%m-%d %H:%M:%S")
                datos["origenFecha"] = "Metadato"

            # Ubicacion en formato ISO 6709 (ej. +19.3573-099.2116/)
            matchUbicacion = re.search(r"location(?:-eng)?\s*:\s*([+-]\d+\.\d+)([+-]\d+\.\d+)", salida)
            if matchUbicacion:
                lat = round(float(matchUbicacion.group(1)), 5)
                lon = round(float(matchUbicacion.group(2)), 5)
                datos["ubicación"] = f"{lat}, {lon}"

            # Modelo de dispositivo si existe en QuickTime/MP4
            matchModelo = re.search(r"model\s*:\s*(.+)", salida)
            if matchModelo:
                datos["dispositivo"] = matchModelo.group(1).strip()

            # Resolución de video
            matchRes = re.search(r"Video:.*?(\d{3,5}x\d{3,5})", salida)
            if matchRes:
                datos["resolución"] = matchRes.group(1).replace("x", " x ")
        except Exception as error:
            log(archivoFuente, f"Error al obtener metadatos del video: {error}")
            pass

        return datos

    def analizarArchivo(self, rutaArchivo, esVideo = False):
        datos = self.obtenerMetadatosVideo(rutaArchivo) if esVideo else obtenerMetadatosImagen(rutaArchivo)

        if not datos["fecha"]:
            datos["fecha"] = obtenerFechaArchivo(rutaArchivo)
            datos["origenFecha"] = "Archivo"

        if not datos["fecha"]:
            return None, None, "Sin fecha detectada", datos

        fecha = datos["fecha"]
        anio = f"{fecha.year}"
        nombreMes = MESES[fecha.month]
        textoSugerencia = f"{anio} / {nombreMes} ({datos['origenFecha']})"

        return anio, nombreMes, textoSugerencia, datos
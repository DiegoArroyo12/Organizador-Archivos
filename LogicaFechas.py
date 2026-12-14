import os
import re
import subprocess
from datetime import datetime
from PIL import Image
import imageio_ffmpeg

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
}

def convertirCoordenadaGps(valores, referencia):
    try:
        grados = float(valores[0])
        minutos = float(valores[1])
        segundos = float(valores[2])
        decimal = grados + (minutos / 60.0) + (segundos / 3600.0)
        if referencia in ("S", "W"):
            decimal = -decimal
        return round(decimal, 5)
    except Exception:
        return None

class OrganizadorFechas:
    def __init__(self):
        self.rutaFfmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    def obtenerMetadatosImagen(self, rutaArchivo):
        datos = {
            "fecha": None,
            "origenFecha": "Archivo",
            "ubicacion": "Sin ubicación",
            "dispositivo": "Desconocido",
            "resolucion": "-"
        }

        try:
            with Image.open(rutaArchivo) as img:
                datos["resolucion"] = f"{img.width} x {img.height}"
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
                            datos["ubicacion"] = f"{lat}, {lon}"
        except Exception:
            pass

        return datos

    def obtenerMetadatosVideo(self, rutaArchivo):
        datos = {
            "fecha": None,
            "origenFecha": "Archivo",
            "ubicacion": "Sin ubicación",
            "dispositivo": "Desconocido",
            "resolucion": "-"
        }

        try:
            comando = [self.rutaFfmpeg, "-i", rutaArchivo]
            resultado = subprocess.run(
                comando,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="ignore",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            salida = resultado.stderr

            # Fecha de creacion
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
                datos["ubicacion"] = f"{lat}, {lon}"

            # Modelo de dispositivo si existe en QuickTime/MP4
            matchModelo = re.search(r"model\s*:\s*(.+)", salida)
            if matchModelo:
                datos["dispositivo"] = matchModelo.group(1).strip()

            # Resolucion de video
            matchRes = re.search(r"Video:.*?(\d{3,5}x\d{3,5})", salida)
            if matchRes:
                datos["resolucion"] = matchRes.group(1).replace("x", " x ")
        except Exception:
            pass

        return datos

    def obtenerFechaArchivo(self, rutaArchivo):
        try:
            timestamp = min(os.path.getmtime(rutaArchivo), os.path.getctime(rutaArchivo))
            return datetime.fromtimestamp(timestamp)
        except Exception:
            return None

    def analizarArchivo(self, rutaArchivo, esVideo=False):
        datos = self.obtenerMetadatosVideo(rutaArchivo) if esVideo else self.obtenerMetadatosImagen(rutaArchivo)

        if not datos["fecha"]:
            datos["fecha"] = self.obtenerFechaArchivo(rutaArchivo)
            datos["origenFecha"] = "Archivo"

        if not datos["fecha"]:
            return None, None, "Sin fecha detectada", datos

        fecha = datos["fecha"]
        anio = f"{fecha.year}"
        nombreMes = MESES[fecha.month]
        textoSugerencia = f"{anio} / {nombreMes} ({datos['origenFecha']})"

        return anio, nombreMes, textoSugerencia, datos
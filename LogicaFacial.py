import os
import pickle
import tempfile
import threading
import uuid
import cv2
import numpy as np
from deepface import DeepFace
from Rutas import obtenerRutaCache
from Helpers import log, EXTENSIONES_IMAGEN, EXTENSIONES_VIDEO, silenciarSalidaC

archivoFuente = "LogicaFacial"

def calcularDistanciaCoseno(origen, prueba):
    normaOrigen = np.linalg.norm(origen)
    normaPrueba = np.linalg.norm(prueba)
    if normaOrigen == 0 or normaPrueba == 0:
        return 1.0
    return 1.0 - (np.dot(origen, prueba) / (normaOrigen * normaPrueba))

def extraerFotogramasVideo(rutaVideo):  # type: ignore[IncorrectFormatting]
    rutasTemporales = []
    captura = None

    try:
        with silenciarSalidaC():
            captura = cv2.VideoCapture(rutaVideo)
            totalFotogramas = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))

            puntosExtraccion = [
                int(totalFotogramas * 0.2),
                int(totalFotogramas * 0.5),
                int(totalFotogramas * 0.8)
            ]

            for punto in puntosExtraccion:
                captura.set(cv2.CAP_PROP_POS_FRAMES, punto)
                exito, fotograma = captura.read()
                if exito:
                    rutaTemporal = os.path.join(tempfile.gettempdir(), f"temp_{uuid.uuid4().hex}.jpg")
                    cv2.imwrite(rutaTemporal, fotograma)
                    rutasTemporales.append(rutaTemporal)
    except Exception as e:
        log(archivoFuente, f"No se pudo procesar el video: {e}")
    finally:
        if captura is not None:
            captura.release()

    return rutasTemporales

class Rostros:
    def __init__(self, directorioSalida, progreso = None):
        self.directorioSalida = os.path.normpath(directorioSalida) if directorioSalida else ""
        self.listaConocidos = {}
        self.rutasReferencias = {}
        self.progreso = progreso
        self.estaCargando = False
        self.nombreModelo = "ArcFace"
        self.detector = "retinaface"
        self.umbral = 0.65
        self.umbralConfianza = 0.85
        self.limiteReferencias = 5
        self.archivoCache = obtenerRutaCache(self.directorioSalida)

    def cargarReferenciasAsync(self):
        hilo = threading.Thread(target = self.procesarCargaOptimizada, daemon = True)
        hilo.start()

    def extraerEmbedding(self, rutaImagen, validarConfianza = True):
        """Obtiene el embedding y valída confianza en una sola llamada."""
        try:
            representaciones = DeepFace.represent(
                img_path = rutaImagen,
                model_name = self.nombreModelo,
                enforce_detection = True,
                detector_backend = self.detector
            )
            if not representaciones: return None

            resultado = representaciones[0]
            if isinstance(resultado, list): resultado = resultado[0]
            confianza = resultado.get("face_confidence", 1.0)
            if validarConfianza and confianza < self.umbralConfianza:
                return None

            return resultado["embedding"]
        except Exception as e:
            log(archivoFuente, f"Error al extraerEmbedding: {e}")
            return None

    def procesarCargaOptimizada(self):
        self.estaCargando = True

        if self.progreso: self.progreso(-1, 100, "Iniciando Motor")

        if not self.directorioSalida or not os.path.exists(self.directorioSalida):
            log(archivoFuente, f"Carpeta destino no existe: '{self.directorioSalida}'")
            self.estaCargando = False
            if self.progreso: self.progreso(0, 100, "Carpeta Destino No Válida")
            return

        if os.path.exists(self.archivoCache):
            try:
                with open(self.archivoCache, "rb") as archivo:
                    datosCache = pickle.load(archivo)

                if isinstance(datosCache, dict) and "embeddings" in datosCache:
                    self.listaConocidos = datosCache.get("embeddings", {})
                    self.rutasReferencias = datosCache.get("rutas", {})
                else:
                    self.listaConocidos = datosCache
                    self.rutasReferencias = {}

                log(archivoFuente, f"Caché de Memoria Cargada")
                if self.progreso:
                    total = max(1, len(self.listaConocidos))
                    self.progreso(total, total, "Memoria Cargada")

                self.estaCargando = False
                return
            except Exception as e:
                log(archivoFuente, f"Error leyendo caché, recalculando: {e}")

        log(archivoFuente, f"Iniciando Motor {self.detector}")

        personas = [
            p for p in os.listdir(self.directorioSalida)
            if os.path.isdir(os.path.join(self.directorioSalida, p))
        ]
        totalPersonas = len(personas)

        for i, nombrePersona in enumerate(personas):
            if self.progreso:
                self.progreso(i, totalPersonas, f"Aprendiendo {nombrePersona}")

            directorioPersona = os.path.join(self.directorioSalida, nombrePersona)
            self.listaConocidos[nombrePersona] = []
            self.rutasReferencias[nombrePersona] = []
            imagenesCargadas = 0

            for nombreArchivo in os.listdir(directorioPersona):
                if imagenesCargadas >= self.limiteReferencias:
                    break
                if nombreArchivo.startswith('.') or nombreArchivo.startswith('._'):
                    continue

                rutaArchivo = os.path.join(directorioPersona, nombreArchivo)
                nombreMinuscula = nombreArchivo.lower()
                esImagen = nombreMinuscula.endswith(EXTENSIONES_IMAGEN)
                esVideo = nombreMinuscula.endswith(EXTENSIONES_VIDEO)

                if not (esImagen or esVideo):
                    continue

                rutasAProcesar = [rutaArchivo] if esImagen else extraerFotogramasVideo(rutaArchivo)

                for ruta in rutasAProcesar:
                    if imagenesCargadas >= self.limiteReferencias:
                        break

                    embedding = self.extraerEmbedding(ruta, validarConfianza = True)
                    if embedding is not None:
                        self.listaConocidos[nombrePersona].append(embedding)
                        if esImagen:
                            self.rutasReferencias[nombrePersona].append(ruta)
                        imagenesCargadas += 1

                if esVideo:
                    for rutaTemp in rutasAProcesar:
                        if os.path.exists(rutaTemp):
                            try:
                                os.remove(rutaTemp)
                            except Exception as e:
                                log(archivoFuente, f"Error eliminando ruta {rutaTemp} en procesarCargaOptimizada: {e}")

            if imagenesCargadas > 0:
                log(archivoFuente, f"Aprendido {nombrePersona}")

        self.guardarCache()
        self.estaCargando = False
        log(archivoFuente, f"Carga Finalizada")

        if self.progreso:
            self.progreso(totalPersonas, totalPersonas, "Inteligencia Activa")

    def reentrenarCarpeta(self, nombrePersona, rutasSeleccionadas = None):
        """Reentrena usando rutas elegidas manualmente o escaneando la carpeta."""
        log(archivoFuente, f"Reevaluando referencias para {nombrePersona}")
        self.listaConocidos[nombrePersona] = []
        self.rutasReferencias[nombrePersona] = []

        if rutasSeleccionadas:
            rutasAProcesar = list(rutasSeleccionadas)[:self.limiteReferencias]
            validarConfianza = False
        else:
            directorioPersona = os.path.join(self.directorioSalida, nombrePersona)
            if not os.path.exists(directorioPersona):
                return 0
            rutasAProcesar = [
                os.path.join(directorioPersona, f)
                for f in os.listdir(directorioPersona)
                if f.lower().endswith(EXTENSIONES_IMAGEN) and not f.startswith('.') and not f.startswith('._')
            ]
            validarConfianza = True

        imagenesCargadas = 0
        for rutaImagen in rutasAProcesar:
            if imagenesCargadas >= self.limiteReferencias:
                break

            embedding = self.extraerEmbedding(rutaImagen, validarConfianza = validarConfianza)
            if embedding is not None:
                self.listaConocidos[nombrePersona].append(embedding)
                self.rutasReferencias[nombrePersona].append(rutaImagen)
                imagenesCargadas += 1

        self.guardarCache()
        log(archivoFuente, f"{nombrePersona} reentrenada con {imagenesCargadas} imágenes")
        return imagenesCargadas

    def guardarCache(self):
        try:
            datosCache = {
                "embeddings": self.listaConocidos,
                "rutas": self.rutasReferencias
            }
            with open(self.archivoCache, "wb") as archivo:
                pickle.dump(datosCache, archivo)
            log(archivoFuente, f"Memoria Actualizada en Caché")
        except Exception as error:
            log(archivoFuente, f"Error al guardar caché: {error}")

    def obtenerRutasReferencias(self, nombrePersona):
        rutas = self.rutasReferencias.get(nombrePersona, [])
        return [ruta for ruta in rutas if os.path.exists(ruta)]

    def sugerirPersona(self, rutaImagen):
        if self.estaCargando:
            return "Cargando Motor"
        if not self.listaConocidos:
            return "Sin Referencias"

        embeddingObjetivo = self.extraerEmbedding(rutaImagen, validarConfianza = False)
        if embeddingObjetivo is None:
            return "Rostro No Visible"

        mejorCoincidencia = None
        distanciaMinima = float('inf')

        for nombre, listaEmbeddings in self.listaConocidos.items():
            for embeddingReferencia in listaEmbeddings:
                distancia = calcularDistanciaCoseno(embeddingObjetivo, embeddingReferencia)
                if distancia < distanciaMinima:
                    distanciaMinima = distancia
                    mejorCoincidencia = nombre

        if distanciaMinima < self.umbral:
            confianza = round((1 - distanciaMinima) * 100, 1)
            return f"{mejorCoincidencia} ({confianza}%)"

        return "Desconocido"

    def agregarImagenReferencia(self, nombrePersona, rutaImagen):
        if nombrePersona not in self.listaConocidos:
            self.listaConocidos[nombrePersona] = []

        if len(self.listaConocidos[nombrePersona]) >= self.limiteReferencias:
            return

        embedding = self.extraerEmbedding(rutaImagen, validarConfianza = True)
        if embedding is None:
            log(archivoFuente, f"Imagen ignorada por baja calidad: {rutaImagen}")
            return

        self.listaConocidos[nombrePersona].append(embedding)
        log(archivoFuente, f"Nuevo rostro aprendido para {nombrePersona}")
        self.guardarCache()
import os
import platform
import time
import traceback
import numpy as np
import cv2
import tempfile
import threading
import uuid
import pygame
from PIL import Image, ImageTk
from moviepy import VideoFileClip
from tkinter import Toplevel, Canvas, Frame, Label
from Helpers import crearBoton, log, COLOR_BG, COLOR_BLACK, COLOR_BORDER, COLOR_CUTTING, COLOR_OUT_SELECTION, \
    COLOR_SELECTION, COLOR_TEXT, COLOR_ACCENT, silenciarSalidaC, FONT_LABELS, COLOR_SURFACE, FONT_BUTTON, \
    estilizarVentana, mostrarDialogo

# Desactivar mensajes de FFmpeg de OpenCV
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "-8"
os.environ["OPENCV_LOG_LEVEL"] = "OFF"

sistema = platform.system()
archivoFuente = "EditorImagen"

def formatearTiempo(segundos):
    minutos = int(segundos // 60)
    resto = segundos % 60
    return f"{minutos:02d}:{resto:04.1f}"

def cargarIcono(ruta, tamano = (16, 16)):
    if os.path.exists(ruta):
        imagen = Image.open(ruta).resize(tamano, Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(imagen)
    return None

class EditorImagen:
    def __init__(self, ventanaPadre, rutaArchivo, alGuardar, modoVideo = False):
        self.lienzo = None
        self.imagenLienzoId = None
        self.etiquetaInfo = None
        self.botonGuardar = None
        self.cursor = 'hand2' if sistema != 'Darwin' else 'pointinghand'
        self.anguloRotacion = 0

        self.ventanaPadre = ventanaPadre
        self.rutaArchivo = rutaArchivo
        self.alGuardar = alGuardar
        self.modoVideo = modoVideo

        # Variables exclusivas de video
        self.capturaVideo = None
        self.fpsVideo = 30.0
        self.totalFrames = 0
        self.duracionVideo = 0.0
        self.tiempoInicio = 0.0
        self.tiempoFin = 0.0
        self.tiempoActual = 0.0
        self.reproduciendo = False
        self.idAfterVideo = None
        self.tiempoInicioReloj = 0.0
        self.tiempoBaseReloj = 0.0

        self.lienzoTiempo = None
        self.anchoLineaTiempo = 700
        self.altoLineaTiempo = 56
        self.miniaturasTk = []
        self.elementoArrastradoTiempo = None
        self.btnReproducir = None
        self.lblTiempo = None
        self.frameActualIdx = 0
        self.idsTiempo = {}

        # Variables exclusivas de audio
        self.audioListo = False
        self.detenerAudio = threading.Event()
        self.archivoAudioTemp = None
        self.clipAudio = None

        # Iconos
        self.iconoPlay = cargarIcono("iconos/play.png", (24, 24))
        self.iconoPausa = cargarIcono("iconos/pausa.png", (24, 24))

        self.ventana = Toplevel(ventanaPadre)
        self.ventana.title("Editar Video" if modoVideo else "Recortar Imagen")
        self.ventana.configure(bg = COLOR_BG)
        self.ventana.transient(ventanaPadre) # Ventana sobre la ventana padre
        self.ventana.grab_set() # Bloquea la interacción con la ventana padre
        self.ventana.focus_force() # Fuerza el foco del teclado a la ventana
        self.ventana.protocol("WM_DELETE_WINDOW", self.cancelar)

        anchoPadre = ventanaPadre.winfo_screenwidth()
        altoPadre = ventanaPadre.winfo_screenheight()
        anchoVentana = max(800, anchoPadre - 100)
        altoVentana = max(600, altoPadre - 100)
        posX = max(0, ventanaPadre.winfo_x() + (anchoPadre - anchoVentana) // 2)
        posY = max(10, ventanaPadre.winfo_y() + 15)
        self.ventana.geometry(f"{anchoVentana}x{altoVentana}+{posX}+{posY}")
        self.ventana.update()
        estilizarVentana(self.ventana, COLOR_BG, COLOR_BORDER)

        self.anchoLineaTiempo = min(400, anchoVentana - 280)

        # Carga de imagen o video
        self.imagenOriginal = None
        self.formatoOriginal = "WEBP"
        try:
            if self.modoVideo:
                with silenciarSalidaC():
                    self.capturaVideo = cv2.VideoCapture(rutaArchivo)
                    if not self.capturaVideo.isOpened():
                        raise RuntimeError("No se pudo abrir el archivo de video.")

                    self.fpsVideo = self.capturaVideo.get(cv2.CAP_PROP_FPS) or 30.0
                    self.totalFrames = int(self.capturaVideo.get(cv2.CAP_PROP_FRAME_COUNT))
                    self.duracionVideo = max(0.1, self.totalFrames / self.fpsVideo)
                    self.tiempoFin = self.duracionVideo

                    exito, primerFrame = self.capturaVideo.read()

                if not exito:
                    raise RuntimeError("No se pudo leer el primer fotograma.")

                self.altoOriginal, self.anchoOriginal = primerFrame.shape[:2]
                imagenBase = Image.fromarray(np.asarray(cv2.cvtColor(primerFrame, cv2.COLOR_BGR2RGB)))
            else:
                self.imagenOriginal = Image.open(rutaArchivo)
                self.formatoOriginal = self.imagenOriginal.format or "WEBP"
                self.anchoOriginal, self.altoOriginal = self.imagenOriginal.size
                imagenBase = self.imagenOriginal
        except Exception as error:
            log(archivoFuente, f"No se pudo cargar el archivo: {error}")
            mostrarDialogo(self.ventana, "Error", "No se pudo cargar el archivo", "error")
            self.cerrarVentana()
            return

        # Dimensiones de vista previa dejando espacio para la línea de tiempo en video
        margenVertical = 290 if self.modoVideo else 200
        self.anchoMaxPrev = anchoVentana - 100
        self.altoMaxPrev = max(250, altoVentana - margenVertical)
        proporcion = min(self.anchoMaxPrev / self.anchoOriginal, self.altoMaxPrev / self.altoOriginal)
        self.anchoNuevo = max(1, int(self.anchoOriginal * proporcion))
        self.altoNuevo = max(1, int(self.altoOriginal * proporcion))
        self.escalaX = self.anchoOriginal / self.anchoNuevo
        self.escalaY = self.altoOriginal / self.altoNuevo

        imagenPrevia = imagenBase.resize((self.anchoNuevo, self.altoNuevo), Image.Resampling.LANCZOS)
        self.imagenPreviaBase = imagenBase.resize((self.anchoNuevo, self.altoNuevo), Image.Resampling.LANCZOS)
        self.fotoTk = ImageTk.PhotoImage(imagenPrevia)

        # Variables de estado de selección espacial
        self.rectanguloId = None
        self.capasOscuras = []
        self.esquinas = []
        self.inicioX = 0
        self.inicioY = 0
        self.arrastrando = False
        self.redimensionando = False
        self.esquinaActiva = None
        self.arrastreInicioX = 0
        self.arrastreInicioY = 0
        self.coordsArrastre = []

        self.construirInterfaz()
        if self.modoVideo:
            self.ventana.update_idletasks()
            self.anchoLineaTiempo = max(200, self.lienzoTiempo.winfo_width())
            self.cargarMiniaturasLineaTiempo()
            self.dibujarLineaTiempo()
            self.extraerAudioAsync()
        self.vincularEventos()

    def construirInterfaz(self):
        encabezado = Frame(self.ventana, bg = COLOR_BG, height = 60)
        encabezado.pack(fill = "x", padx = 20, pady = (10, 0))

        textoAyuda = (
            "Recorta la duración o arrastra sobre el video para recortar tamaño (ESPACIO: reproducir, ENTER: aplicar)"
            if self.modoVideo
            else "Arrastra para seleccionar el área a conservar (Presiona ENTER para aplicar u oprime el botón azul)"
        )

        Label(
            encabezado,
            text = textoAyuda,
            bg = COLOR_BG,
            fg = COLOR_TEXT,
            font = FONT_LABELS
        ).pack(side = "left", pady = 10)

        self.etiquetaInfo = Label(
            encabezado,
            text = "",
            bg = COLOR_BG,
            fg = COLOR_TEXT,
            font = FONT_LABELS
        )
        self.etiquetaInfo.pack(side = "right", pady = 5)

        marcoLienzo = Frame(self.ventana, bg = COLOR_BLACK)
        marcoLienzo.pack(pady = 10, padx = 20)

        self.lienzo = Canvas(
            marcoLienzo,
            width = self.anchoNuevo,
            height = self.altoNuevo,
            cursor = "crosshair",
            bg = COLOR_BLACK,
            highlightthickness = 0
        )
        self.lienzo.pack()
        self.imagenLienzoId = self.lienzo.create_image(0, 0, anchor = "nw", image = self.fotoTk)

        pie = Frame(self.ventana, bg = COLOR_BG)
        pie.pack(fill = "x", side = "bottom", padx = 20, pady = (5, 15))

        if self.modoVideo: self.construirControlesVideo(pie)

        marcoAcciones = Frame(pie, bg = COLOR_BG)
        marcoAcciones.pack(side = "top", pady = 5)

        crearBoton(
            contenedorPadre = marcoAcciones,
            comando = self.rotar,
            colorFondo = COLOR_SURFACE,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BUTTON,
            rutaImagen = "iconos/rotar.png",
            tamanoImagen = (60, 60),
            relleno = (18, 12),
            empaquetar = False
        ).pack(side = "left", padx = 6)

        textoBoton = "Aplicar Recorte" if self.modoVideo else "Guardar"
        self.botonGuardar = crearBoton(
            contenedorPadre = marcoAcciones,
            texto = textoBoton,
            comando = self.guardar,
            colorFondo = COLOR_ACCENT,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BUTTON,
            rutaImagen = 'iconos/guardar.png',
            tamanoImagen = (40, 40),
            relleno = (20, 12),
            estado = 'disabled',
            empaquetar = False
        )
        self.botonGuardar.pack(side = "left", padx = 6)

    def construirControlesVideo(self, contenedor):
        marcoControles = Frame(contenedor, bg = COLOR_BORDER, padx = 12, pady = 10)
        marcoControles.pack(fill = "x", pady = (0, 8))

        self.btnReproducir = crearBoton(
            contenedorPadre = marcoControles,
            texto = '',
            comando = self.alternarReproduccion,
            colorFondo = COLOR_BORDER,
            rutaImagen = "iconos/play.png",
            tamanoImagen = (24, 24),
            relleno = (8, 8),
            expandir = False
        )
        self.btnReproducir.pack(side = "left", padx = (0, 12))

        self.lblTiempo = Label(
            marcoControles,
            text = self.obtenerTextoTiempo(),
            bg = COLOR_BORDER,
            fg = COLOR_TEXT,
            font = ("Segoe UI", 14, "bold"),
            justify = "right"
        )
        self.lblTiempo.pack(side = "right", padx = (12, 0))

        self.lienzoTiempo = Canvas(
            marcoControles,
            height = self.altoLineaTiempo,
            bg = COLOR_BLACK,
            highlightthickness = 0,
            cursor = "hand2"
        )
        self.lienzoTiempo.pack(side = "left", fill = "x", expand = True, padx = 5)

    def vincularEventos(self):
        self.lienzo.bind("<ButtonPress-1>", self.alPresionar)
        self.lienzo.bind("<B1-Motion>", self.alArrastrar)
        self.lienzo.bind("<ButtonRelease-1>", self.alSoltar)
        self.ventana.bind("<Return>", self.alPresionarEnter)
        self.ventana.bind("<Escape>", self.cancelar)

        if self.modoVideo and self.lienzoTiempo:
            self.ventana.bind("<space>", self.alternarReproduccion)
            self.lienzoTiempo.bind("<ButtonPress-1>", self.alPresionarTiempo)
            self.lienzoTiempo.bind("<B1-Motion>", self.alArrastrarTiempo)
            self.lienzoTiempo.bind("<ButtonRelease-1>", self.alSoltarTiempo)

    def obtenerTextoTiempo(self):
        duracionRecorte = max(0.0, self.tiempoFin - self.tiempoInicio)
        return f"{formatearTiempo(self.tiempoActual)} / {formatearTiempo(duracionRecorte)}"

    def tiempoAPixel(self, segundos):
        margen = 12
        anchoUtil = self.anchoLineaTiempo - (margen * 2)
        return margen + (segundos / self.duracionVideo) * anchoUtil

    def pixelATiempo(self, x):
        margen = 12
        anchoUtil = self.anchoLineaTiempo - (margen * 2)
        proporcion = (x - margen) / max(1, anchoUtil)
        return max(0.0, min(self.duracionVideo, proporcion * self.duracionVideo))

    def cargarMiniaturasLineaTiempo(self):
        cantidadMiniaturas = 10
        anchoMini = max(1, self.anchoLineaTiempo // cantidadMiniaturas)
        altoMini = self.altoLineaTiempo - 8
        self.miniaturasTk.clear()
        self.lienzoTiempo.delete("all")

        for i in range(cantidadMiniaturas):
            frameObj = int((i / cantidadMiniaturas) * max(1, self.totalFrames - 3))
            self.capturaVideo.set(cv2.CAP_PROP_POS_FRAMES, frameObj)
            exito, frame = self.capturaVideo.read()
            if exito:
                frameRedeem = cv2.resize(frame, (anchoMini, altoMini), interpolation=cv2.INTER_AREA)
                frameRgb = cv2.cvtColor(frameRedeem, cv2.COLOR_BGR2RGB)
                foto = ImageTk.PhotoImage(Image.fromarray(np.asarray(frameRgb)))
                self.miniaturasTk.append(foto)
                self.lienzoTiempo.create_image(i * anchoMini, 4, anchor="nw", image=foto)

        # Crea los elementos gráficos una sola vez
        self.idsTiempo = {
            "oscuroIzq": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_BLACK, stipple = COLOR_OUT_SELECTION, outline = ""),
            "oscuroDer": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_BLACK, stipple = COLOR_OUT_SELECTION, outline = ""),
            "bordeSup": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_CUTTING, outline = ""),
            "bordeInf": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_CUTTING, outline = ""),
            "manijaIzq": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_CUTTING, outline = ""),
            "manijaDer": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_CUTTING, outline = ""),
            "cabezal": self.lienzoTiempo.create_rectangle(0, 0, 0, 0, fill = COLOR_TEXT, outline = "")
        }

        self.mostrarFrameEnTiempo(0.0, forzarSalto = True)

    def dibujarLineaTiempo(self):
        if not self.lienzoTiempo or not self.idsTiempo:
            return

        xInicio = self.tiempoAPixel(self.tiempoInicio)
        xFin = self.tiempoAPixel(self.tiempoFin)
        xActual = self.tiempoAPixel(self.tiempoActual)
        alto = self.altoLineaTiempo

        self.lienzoTiempo.coords(self.idsTiempo["oscuroIzq"], 0, 0, xInicio, alto)
        self.lienzoTiempo.coords(self.idsTiempo["oscuroDer"], xFin, 0, self.anchoLineaTiempo, alto)
        self.lienzoTiempo.coords(self.idsTiempo["bordeSup"], xInicio, 0, xFin, 5)
        self.lienzoTiempo.coords(self.idsTiempo["bordeInf"], xInicio, alto - 5, xFin, alto)
        self.lienzoTiempo.coords(self.idsTiempo["manijaIzq"], xInicio - 10, 0, xInicio + 2, alto)
        self.lienzoTiempo.coords(self.idsTiempo["manijaDer"], xFin - 2, 0, xFin + 10, alto)
        self.lienzoTiempo.coords(self.idsTiempo["cabezal"], xActual - 2, 0, xActual + 2, alto)

        if self.lblTiempo:
            self.lblTiempo.config(text = self.obtenerTextoTiempo())

    def mostrarFrameEnTiempo(self, segundos, forzarSalto = False):
        if not self.capturaVideo:
            return

        self.tiempoActual = max(0.0, min(self.duracionVideo, segundos))
        frameObjetivo = int(self.tiempoActual * self.fpsVideo)

        if not forzarSalto and frameObjetivo == self.frameActualIdx:
            return

        if forzarSalto or frameObjetivo < self.frameActualIdx or frameObjetivo > self.frameActualIdx + 4:
            self.capturaVideo.set(cv2.CAP_PROP_POS_FRAMES, frameObjetivo)
            exito, frame = self.capturaVideo.read()
        else:
            exito, frame = False, None
            while self.frameActualIdx < frameObjetivo:
                exito, frame = self.capturaVideo.read()
                self.frameActualIdx += 1
                if not exito:
                    break

        if exito and frame is not None:
            self.frameActualIdx = frameObjetivo
            frameRotado = self.aplicarRotacionFrame(frame)
            frameRedeem = cv2.resize(frameRotado, (self.anchoNuevo, self.altoNuevo), interpolation = cv2.INTER_LINEAR)
            frameRgb = cv2.cvtColor(frameRedeem, cv2.COLOR_BGR2RGB)
            self.fotoTk = ImageTk.PhotoImage(Image.fromarray(np.asarray(frameRgb)))
            self.lienzo.itemconfig(self.imagenLienzoId, image = self.fotoTk)

    def alPresionarTiempo(self, evento):
        self.detenerReproduccion()
        x = evento.x
        xInicio = self.tiempoAPixel(self.tiempoInicio)
        xFin = self.tiempoAPixel(self.tiempoFin)

        if abs(x - xInicio) <= 14:
            self.elementoArrastradoTiempo = "inicio"
        elif abs(x - xFin) <= 14:
            self.elementoArrastradoTiempo = "fin"
        else:
            self.elementoArrastradoTiempo = "cabezal"
            self.actualizarPosicionCabezal(x)

    def alArrastrarTiempo(self, evento):
        if not self.elementoArrastradoTiempo: return

        tiempo = self.pixelATiempo(evento.x)
        duracionMinima = 0.2

        if self.elementoArrastradoTiempo == "inicio":
            self.tiempoInicio = min(tiempo, self.tiempoFin - duracionMinima)
            self.mostrarFrameEnTiempo(self.tiempoInicio, forzarSalto = True)
        elif self.elementoArrastradoTiempo == "fin":
            self.tiempoFin = max(tiempo, self.tiempoInicio + duracionMinima)
            self.mostrarFrameEnTiempo(self.tiempoFin, forzarSalto = True)
        elif self.elementoArrastradoTiempo == "cabezal":
            self.actualizarPosicionCabezal(evento.x)

        self.dibujarLineaTiempo()
        self.actualizarEstadoGuardar()

    def alSoltarTiempo(self, _evento = None):
        self.elementoArrastradoTiempo = None

    def actualizarPosicionCabezal(self, x):
        tiempo = max(self.tiempoInicio, min(self.tiempoFin, self.pixelATiempo(x)))
        self.mostrarFrameEnTiempo(tiempo, forzarSalto = True)

    def extraerAudioAsync(self):
        self.detenerAudio.clear()
        self.archivoAudioTemp = os.path.join(tempfile.gettempdir(), f"temp_edit_audio_{uuid.uuid4().hex}.mp3")

        def hiloAudio():
            try:
                self.clipAudio = VideoFileClip(self.rutaArchivo)
                if self.clipAudio.audio and not self.detenerAudio.is_set():
                    self.clipAudio.audio.write_audiofile(self.archivoAudioTemp, logger = None)
                    self.clipAudio.close()
                    self.clipAudio = None

                    if not self.detenerAudio.is_set() and os.path.exists(self.archivoAudioTemp):
                        pygame.mixer.music.load(self.archivoAudioTemp)
                        self.audioListo = True
                        if self.reproduciendo:
                            pygame.mixer.music.play(start = self.tiempoActual)
            except Exception as error:
                log(archivoFuente, f"Error extrayendo audio en editor: {error}")
            finally:
                if self.clipAudio:
                    try:
                        self.clipAudio.close()
                        self.clipAudio = None
                    except Exception as e:
                        log(archivoFuente, f"Error extrayendo audio en editor (finally): {e}")
                        pass

        threading.Thread(target = hiloAudio, daemon = True).start()

    def alternarReproduccion(self, _evento=None):
        if not self.modoVideo or not self.capturaVideo: return

        if self.reproduciendo:
            self.detenerReproduccion()
        else:
            if self.tiempoActual < self.tiempoInicio or self.tiempoActual >= self.tiempoFin - 0.05:
                self.mostrarFrameEnTiempo(self.tiempoInicio, forzarSalto = True)

            self.reproduciendo = True
            self.tiempoBaseReloj = self.tiempoActual
            self.tiempoInicioReloj = time.perf_counter()

            if self.btnReproducir:
                self.btnReproducir.config(image = self.iconoPausa)

            if self.audioListo:
                try:
                    pygame.mixer.music.play(start = self.tiempoActual)
                except Exception as error:
                    log(archivoFuente, f"Error al alternar reproducción: {error}")
                    pass

            self.bucleReproduccion()

    def detenerReproduccion(self):
        self.reproduciendo = False
        if self.idAfterVideo:
            try:
                self.ventana.after_cancel(self.idAfterVideo)
            except Exception as error:
                log(archivoFuente, f"Error al detener reproducción: {error}")
                pass
            self.idAfterVideo = None
        if self.btnReproducir:
            self.btnReproducir.config(image = self.iconoPlay)
        try:
            pygame.mixer.music.stop()
        except Exception as error:
            log(archivoFuente, f"Error al detener reproducción: {error}")
            pass

    def bucleReproduccion(self):
        if not self.reproduciendo or not self.capturaVideo: return

        tiempoNuevo = self.tiempoBaseReloj + (time.perf_counter() - self.tiempoInicioReloj)
        forzar = False
        if tiempoNuevo >= self.tiempoFin:
            if self.audioListo:
                try:
                    pygame.mixer.music.play(start = self.tiempoInicio)
                except Exception as error:
                    log(archivoFuente, f"Error en el bucle de reproducción: {error}")
                    pass
            tiempoNuevo = self.tiempoInicio
            self.tiempoBaseReloj = self.tiempoInicio
            self.tiempoInicioReloj = time.perf_counter()
            forzar = True

        self.mostrarFrameEnTiempo(tiempoNuevo, forzarSalto=forzar)
        self.dibujarLineaTiempo()
        self.idAfterVideo = self.ventana.after(15, self.bucleReproduccion)

    def recalcularDimensiones(self, anchoReal, altoReal):
        proporcion = min(self.anchoMaxPrev / anchoReal, self.altoMaxPrev / altoReal)
        self.anchoNuevo = max(1, int(anchoReal * proporcion))
        self.altoNuevo = max(1, int(altoReal * proporcion))
        self.escalaX = anchoReal / self.anchoNuevo
        self.escalaY = altoReal / self.altoNuevo

    def aplicarRotacionImagen(self, imagen):
        if self.anguloRotacion == 90:
            return imagen.transpose(Image.Transpose.ROTATE_270)
        if self.anguloRotacion == 180:
            return imagen.transpose(Image.Transpose.ROTATE_180)
        if self.anguloRotacion == 270:
            return imagen.transpose(Image.Transpose.ROTATE_90)
        return imagen

    def aplicarRotacionFrame(self, frame):
        if self.anguloRotacion == 90:
            return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        if self.anguloRotacion == 180:
            return cv2.rotate(frame, cv2.ROTATE_180)
        if self.anguloRotacion == 270:
            return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return frame

    def rotar(self):
        self.anguloRotacion = (self.anguloRotacion + 90) % 360
        self.limpiarSeleccion()

        if self.anguloRotacion in (90, 270):
            anchoActual, altoActual = self.altoOriginal, self.anchoOriginal
        else:
            anchoActual, altoActual = self.anchoOriginal, self.altoOriginal

        self.recalcularDimensiones(anchoActual, altoActual)
        self.lienzo.config(width = self.anchoNuevo, height = self.altoNuevo)

        if self.modoVideo:
            self.mostrarFrameEnTiempo(self.tiempoActual, forzarSalto = True)
        else:
            imagenRotada = self.aplicarRotacionImagen(self.imagenOriginal)
            imagenPrevia = imagenRotada.resize((self.anchoNuevo, self.altoNuevo), Image.Resampling.LANCZOS)
            self.fotoTk = ImageTk.PhotoImage(imagenPrevia)
            self.lienzo.itemconfig(self.imagenLienzoId, image = self.fotoTk)

        self.actualizarEstadoGuardar()

    def tieneRecorteDuracion(self):
        return self.modoVideo and (self.tiempoInicio > 0.05 or self.tiempoFin < self.duracionVideo - 0.05)

    def actualizarEstadoGuardar(self):
        hayCambios = bool(self.rectanguloId) or self.tieneRecorteDuracion() or self.anguloRotacion != 0
        self.botonGuardar.config(state = "normal" if hayCambios else "disabled")

    def alPresionarEnter(self, _evento = None):
        if self.botonGuardar["state"] == "normal":
            self.guardar()

    def alPresionar(self, evento):
        x = self.lienzo.canvasx(evento.x)
        y = self.lienzo.canvasy(evento.y)

        # Verifica si el clic fue en una esquina de redimension
        for indice, esquina in enumerate(self.esquinas):
            coords = self.lienzo.coords(esquina)
            if len(coords) == 4 and coords[0] <= x <= coords[2] and coords[1] <= y <= coords[3]:
                self.redimensionando = True
                self.esquinaActiva = indice
                return

        # Verifica si el clic fue dentro de la selección para moverla
        if self.rectanguloId:
            coordsRect = self.lienzo.coords(self.rectanguloId)
            if len(coordsRect) == 4 and coordsRect[0] <= x <= coordsRect[2] and coordsRect[1] <= y <= coordsRect[3]:
                self.arrastrando = True
                self.arrastreInicioX = x
                self.arrastreInicioY = y
                self.coordsArrastre = coordsRect.copy()
                return

        # Inicia una nueva selección
        self.inicioX = x
        self.inicioY = y
        self.limpiarSeleccion()
        self.rectanguloId = self.lienzo.create_rectangle(
            x, y, x, y,
            outline = COLOR_SELECTION,
            width = 3
        )

    def alArrastrar(self, evento):
        if not self.rectanguloId: return

        x = max(0, min(self.lienzo.canvasx(evento.x), self.anchoNuevo))
        y = max(0, min(self.lienzo.canvasy(evento.y), self.altoNuevo))

        if self.redimensionando and self.esquinaActiva is not None:
            coords = list(self.lienzo.coords(self.rectanguloId))
            if self.esquinaActiva == 0:
                coords[0], coords[1] = x, y
            elif self.esquinaActiva == 1:
                coords[2], coords[1] = x, y
            elif self.esquinaActiva == 2:
                coords[2], coords[3] = x, y
            elif self.esquinaActiva == 3:
                coords[0], coords[3] = x, y

            self.lienzo.coords(self.rectanguloId, *coords)
            self.actualizarCapasOscuras()
            self.actualizarEsquinas()
            self.actualizarInfo()

        elif self.arrastrando:
            desplazamientoX = x - self.arrastreInicioX
            desplazamientoY = y - self.arrastreInicioY

            anchoSel = self.coordsArrastre[2] - self.coordsArrastre[0]
            altoSel = self.coordsArrastre[3] - self.coordsArrastre[1]

            nuevoX1 = max(0, min(self.coordsArrastre[0] + desplazamientoX, self.anchoNuevo - anchoSel))
            nuevoY1 = max(0, min(self.coordsArrastre[1] + desplazamientoY, self.altoNuevo - altoSel))

            self.lienzo.coords(self.rectanguloId, nuevoX1, nuevoY1, nuevoX1 + anchoSel, nuevoY1 + altoSel)
            self.actualizarCapasOscuras()
            self.actualizarEsquinas()

        else:
            self.lienzo.coords(self.rectanguloId, self.inicioX, self.inicioY, x, y)
            self.actualizarCapasOscuras()
            self.actualizarInfo()

    def alSoltar(self, _evento = None):
        if self.rectanguloId:
            coords: list[float] = self.lienzo.coords(self.rectanguloId)
            if len(coords) == 4:
                x1, x2 = sorted((coords[0], coords[2]))
                y1, y2 = sorted((coords[1], coords[3]))

                if (x2 - x1) > 10 and (y2 - y1) > 10:
                    self.lienzo.coords(self.rectanguloId, x1, y1, x2, y2)
                    self.actualizarCapasOscuras()
                    self.crearEsquinas()
                    self.actualizarEstadoGuardar()
                else:
                    self.limpiarSeleccion()

        self.arrastrando = False
        self.redimensionando = False
        self.esquinaActiva = None
        self.actualizarInfo()

    def limpiarSeleccion(self):
        if self.rectanguloId:
            self.lienzo.delete(self.rectanguloId)
            self.rectanguloId = None

        for capaId in self.capasOscuras:
            self.lienzo.delete(capaId)
        self.capasOscuras.clear()

        for esquinaId in self.esquinas:
            self.lienzo.delete(esquinaId)
        self.esquinas.clear()

        self.actualizarEstadoGuardar()
        self.etiquetaInfo.config(text = "")

    def actualizarCapasOscuras(self):
        if not self.rectanguloId: return

        coords: list[float | int] = self.lienzo.coords(self.rectanguloId)
        if len(coords) != 4: return

        x1, x2 = sorted((coords[0], coords[2]))
        y1, y2 = sorted((coords[1], coords[3]))

        regiones = (
            (0, 0, self.anchoNuevo, y1),
            (0, y2, self.anchoNuevo, self.altoNuevo),
            (0, y1, x1, y2),
            (x2, y1, self.anchoNuevo, y2)
        )

        # Crea los 4 rectángulos una sola vez y luego solo actualiza coordenadas
        if not self.capasOscuras:
            for region in regiones:
                capaId = self.lienzo.create_rectangle(
                    *region,
                    fill = COLOR_BLACK,
                    stipple = COLOR_OUT_SELECTION,
                    outline = ""
                )
                self.capasOscuras.append(capaId)
        else:
            for capaId, region in zip(self.capasOscuras, regiones):
                self.lienzo.coords(capaId, *region)

        self.lienzo.tag_raise(self.rectanguloId)
        for esquinaId in self.esquinas:
            self.lienzo.tag_raise(esquinaId)

    def crearEsquinas(self):
        for esquinaId in self.esquinas:
            self.lienzo.delete(esquinaId)
        self.esquinas.clear()

        coords: list[float | int] = self.lienzo.coords(self.rectanguloId)
        if len(coords) != 4:
            return

        x1, y1, x2, y2 = coords
        radio = 12
        puntos = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))

        for cx, cy in puntos:
            esquinaId = self.lienzo.create_oval(
                cx - radio, cy - radio,
                cx + radio, cy + radio,
                fill = COLOR_SELECTION,
                outline = COLOR_TEXT,
                width = 2
            )
            self.esquinas.append(esquinaId)

    def actualizarEsquinas(self):
        if not self.rectanguloId or not self.esquinas:
            return

        coords = self.lienzo.coords(self.rectanguloId)
        if len(coords) != 4:
            return

        x1, y1, x2, y2 = coords
        radio = 12
        puntos = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))

        for esquinaId, (cx, cy) in zip(self.esquinas, puntos):
            self.lienzo.coords(esquinaId, cx - radio, cy - radio, cx + radio, cy + radio)

    def actualizarInfo(self):
        if not self.rectanguloId:
            self.etiquetaInfo.config(text = "")
            return

        coords = self.lienzo.coords(self.rectanguloId)
        if len(coords) != 4: return

        anchoReal = int(abs(coords[2] - coords[0]) * self.escalaX)
        altoReal = int(abs(coords[3] - coords[1]) * self.escalaY)
        self.etiquetaInfo.config(text = f"Tamaño: {anchoReal} x {altoReal} px")

    def cerrarVentana(self):
        self.detenerReproduccion()
        self.detenerAudio.set()
        self.audioListo = False

        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception as error:
            log(archivoFuente, f"Error al detener audio en cerrar ventana: {error}")
            pass

        if self.clipAudio:
            try:
                self.clipAudio.close()
            except Exception as error:
                log(archivoFuente, str(error))
                pass
            self.clipAudio = None

        if self.archivoAudioTemp:
            rutaAudio = self.archivoAudioTemp
            self.archivoAudioTemp = None

            def limpiarAudio():
                for _ in range(10):
                    try:
                        if os.path.exists(rutaAudio):
                            os.remove(rutaAudio)
                        break
                    except Exception as errorAudio:
                        log(archivoFuente, str(errorAudio))
                        time.sleep(0.2)

            threading.Thread(target = limpiarAudio, daemon = True).start()

        if self.capturaVideo:
            try:
                self.capturaVideo.release()
            except Exception as e:
                log(archivoFuente, f"Error al cerrar video: {e}")
                pass
            self.capturaVideo = None

        if self.imagenOriginal:
            try: self.imagenOriginal.close()
            except Exception as e:
                log(archivoFuente, f"Error al cerrar imagen: {e}")
                pass
            self.imagenOriginal = None

        try:
            if self.ventana.winfo_exists():
                self.ventana.grab_release()
                self.ventana.destroy()
        except Exception as e:
            log(archivoFuente, f"Error al cerrar ventana: {e}")
            pass

    def cancelar(self, _evento = None):
        if self.modoVideo and self.alGuardar:
            try:
                self.alGuardar(None)
            except Exception as e:
                log(archivoFuente, str(e))
                pass
        self.cerrarVentana()

    def guardar(self):
        try:
            if self.anguloRotacion in (90, 270):
                anchoLimite, altoLimite = self.altoOriginal, self.anchoOriginal
            else:
                anchoLimite, altoLimite = self.anchoOriginal, self.altoOriginal

            coordsReales = None
            if self.rectanguloId:
                coords: list[float] = self.lienzo.coords(self.rectanguloId)
                if len(coords) == 4:
                    x1, x2 = sorted((coords[0], coords[2]))
                    y1, y2 = sorted((coords[1], coords[3]))
                    if (x2 - x1) >= 5 and (y2 - y1) >= 5:
                        realX1 = max(0, int(x1 * self.escalaX))
                        realY1 = max(0, int(y1 * self.escalaY))
                        realX2 = min(anchoLimite, int(x2 * self.escalaX))
                        realY2 = min(altoLimite, int(y2 * self.escalaY))
                        if realX2 > realX1 and realY2 > realY1:
                            coordsReales = (realX1, realY1, realX2, realY2)

            if self.modoVideo:
                if not coordsReales and not self.tieneRecorteDuracion() and self.anguloRotacion == 0:
                    mostrarDialogo(self.ventana, "Advertencia", "Realiza un recorte o rotación antes de aplicar.", "advertencia")
                    return

                datosEdicion = {
                    "coords": coordsReales,
                    "inicio": round(self.tiempoInicio, 2),
                    "fin": round(self.tiempoFin, 2),
                    "recortarTiempo": self.tieneRecorteDuracion(),
                    "rotación": self.anguloRotacion
                }
                self.cerrarVentana()
                if self.alGuardar:
                    self.alGuardar(datosEdicion)
                return

            if not coordsReales and self.anguloRotacion == 0:
                mostrarDialogo(self.ventana, "Advertencia", "Primero selecciona un área o rota la imagen.", "advertencia")
                return

            if not self.imagenOriginal or not os.path.exists(self.rutaArchivo):
                raise FileNotFoundError(f"Archivo no disponible: {self.rutaArchivo}")

            imagenFinal = self.aplicarRotacionImagen(self.imagenOriginal)
            if coordsReales:
                imagenFinal = imagenFinal.crop(coordsReales)

            self.imagenOriginal.close()
            self.imagenOriginal = None

            try:
                imagenFinal.save(self.rutaArchivo, format = self.formatoOriginal)
            except PermissionError:
                rutaTemporal = f"{self.rutaArchivo}.tmp"
                imagenFinal.save(rutaTemporal, format = self.formatoOriginal)
                os.replace(rutaTemporal, self.rutaArchivo)

            self.cerrarVentana()
            mostrarDialogo(self.ventanaPadre, "Guardado", "Cambios aplicados correctamente", "info")

            if self.alGuardar:
                self.alGuardar()

        except Exception as error:
            traceback.print_exc()
            log(archivoFuente, f"No se pudieron guardar los cambios: {error}")
            mostrarDialogo(self.ventanaPadre, "Error", "No se pudieron guardar los cambios", "error")
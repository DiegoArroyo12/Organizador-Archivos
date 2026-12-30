import os
import warnings
import logging

# Oculta el saludo inicial de pygame
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

# Desactiva avisos de oneDNN y logs C++ de TensorFlow (3 = solo errores fatales)
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["ABSL_MIN_LOG_LEVEL"] = "3"

# Silencia advertencias de funciones deprecadas en tf_keras
warnings.filterwarnings("ignore", category = DeprecationWarning)
warnings.filterwarnings("ignore", category = FutureWarning)
logging.getLogger("tensorflow").setLevel(logging.ERROR)
logging.getLogger("absl").setLevel(logging.ERROR)

# Silenciar avisos internos de TensorFlow y FFmpeg/OpenCV antes de importarlos
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
os.environ['OPENCV_FFMPEG_LOGLEVEL'] = '-8'
os.environ['OPENCV_LOG_LEVEL'] = 'OFF'
os.environ["OPENCV_LOG_LEVEL"] = "SILENT"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "-8"  # -8 equivale a AV_LOG_QUIET en FFmpeg

import uuid
import tempfile
import traceback
import cv2
import pygame
import webbrowser
from typing import Any
from PIL import ImageSequence
from moviepy import VideoFileClip, vfx
from tkinter import Tk, filedialog, Canvas, LEFT, RIGHT, Scale
from pillow_heif import register_heif_opener

from Helpers import *
from LogicaFechas import OrganizadorFechas
from LogicaRenombramiento import Renombramiento
from LogicaFacial import Rostros, EXTENSIONES_IMAGEN, EXTENSIONES_VIDEO
from EditorImagen import EditorImagen

# Soporte HEIC
register_heif_opener()

sistema = platform.system()
teclaMod = "Command" if platform.system() == "Darwin" else "Control"
teclaMulti = "Cmd" if platform.system() == "Darwin" else "Ctrl"
archivoFuente = "OrganizadorArchivos"
urlSitioWeb = "https://diegoarroyo.netlify.app/index.html"

def archivoiCloudDescargando(ruta):
    if not os.path.exists(ruta): return False

    directorio = os.path.dirname(ruta)
    nombre = os.path.basename(ruta)
    archivoiCloud = os.path.join(directorio, f".{nombre}.icloud")

    if os.path.exists(archivoiCloud): return False

    try: return os.path.getsize(ruta) > 0
    except Exception as e:
        log(archivoFuente, f"Error archivando descargando {ruta}: {e}")
        return False

def formatearTiempo(segundos):
    minutos = int(segundos // 60)
    secs = int(segundos % 60)
    return f"{minutos:02d}:{secs:02d}"

def limpiarArchivosTempAntiguos():
    try:
        directorio_actual = os.getcwd()
        for archivo in os.listdir(directorio_actual):
            if archivo.startswith(("temp_frame_", "temp_ref_")) and archivo.endswith(".jpg"):
                try:
                    os.remove(os.path.join(directorio_actual, archivo))
                except Exception as e:
                    log(archivoFuente, f"No se pudo eliminar {archivo}: {e}")
    except Exception as e:
        log(archivoFuente, f"Error en limpieza inicial: {e}")

class Organizador:
    def __init__(self):
        self.ventana = Tk()
        self.ventana.report_callback_exception = lambda tipo, valor, traza: loggerApp.error(
            "Error en interfaz",
            exc_info = (tipo, valor, traza)
        )
        self.iconoApp = configurarIconoGlobal(self.ventana, iconos["app"])
        self.crearBarraMenu()
        self.ventana.update_idletasks()

        # Inicialización de Audio
        try: pygame.mixer.init()
        except Exception as error: log(archivoFuente, f"No se pudo iniciar el audio: {error}")

        # Inicialización de Archivos Importados
        self.renombrar = Renombramiento()
        self.organizadorFechas = OrganizadorFechas()
        self.modoClasificacion: str = "rostros"
        self.destinosPorModo: dict[str, str] = {
            "rostros": "",
            "fechas": ""
        }

        # Funciones IA
        self.ia = None
        self.sugerenciaIA = StringVar(value = "IA Inactiva")
        self.estadoCargaTexto = StringVar(value = "Esperando configuración...")
        self.currentJobID = 0
        self.iaLock = threading.Lock()
        self.iaAnalizando = False
        self.btnAccionIA = None
        self.btnRecalcularIA = None
        self.archivosTempActivos = set()
        self.tempCleanupLock = threading.Lock()
        limpiarArchivosTempAntiguos()

        # Variables de inicio
        self.lista = []
        self.indiceActual = 0
        self.etiquetaElemento = None
        self.carpetaOrigen = ""
        self.carpetaDestino = ""
        self.carpetasDestino: dict[str, str] = {}
        self.imagenValida = EXTENSIONES_IMAGEN
        self.videoValido = EXTENSIONES_VIDEO
        self.historialMovimientos = []
        self.MAX_HISTORIAL = 50
        self.carpetaSugeridaActual = None
        self.menuActivo = None

        # Variables Editables
        self.btnModoRostros = None
        self.btnModoFechas = None
        self.btnDeshacer = None
        self.lblHistorial = None
        self.lblNombreArchivo = None
        self.lblMetadatos = None
        self.lblTituloMotor = None
        self.barraCarga = None
        self.entradaFiltro = None
        self.ventanaHerramientas = None
        self.entradaBusquedaHerramientas = None
        self.frameImagen = None
        self.lblContador = None
        self.scrollFrame = None
        self.canvas = None
        self.ventanaScrollID = None

        # Estado de reproducción inline
        self.reproduciendoInline = False
        self.videoPausado = False
        self.videoSilenciado = False
        self.arrastrandoBarra = False
        self.audioListo = False
        self.idAfterReproduccion = None
        self.capVideoActual = None
        self.clipMoviePy = None
        self.detenerAudio = threading.Event()
        self.archivoAudioTemp = None
        self.framesAnimacion = []
        self.duracionesAnimacion = []

        # Variables de Video
        self.duracionVideo = 0.0
        self.fpsVideo = 30.0
        self.tiempoInicioReloj = 0.0
        self.tiempoBaseVideo = 0.0
        self.ultimoFrameMostrado = -1
        self.frameControlesVideo = None
        self.barraProgresoVideo = None
        self.btnPausaVideo = None
        self.btnSilencioVideo = None
        self.lblTiempoVideo = None

        # Iconos pre cargados
        self.iconoPlay = cargarIcono(iconos["play"], (20, 20))
        self.iconoPausa = cargarIcono(iconos["pausa"], (20, 20))
        self.iconoActivarAudio = cargarIcono(iconos["activarAudio"], (20, 20))
        self.iconoSilenciarAudio = cargarIcono(iconos["desactivarAudio"], (20, 20))
        self.iconoPDF = cargarIcono(iconos["pdf"], (120, 120))
        self.iconoTXT = cargarIcono(iconos["txt"], (120, 120))
        self.iconoExcel = cargarIcono(iconos["excel"], (120, 120))

        # Configuraciones de Ventana Principal
        self.ventana.title("Organizador de Archivos")
        self.ventana.configure(bg = COLOR_BG)
        self.ventana.resizable(True, True)
        self.ventana.minsize(1100, 940)
        self.ventana.protocol("WM_DELETE_WINDOW", self.cerrarAplicacion)

        # Variables por Sistema Operativo
        self.cursor = 'hand2' if sistema != 'Darwin' else 'pointinghand'
        if sistema in ("Windows", "Darwin"): self.ventana.state("zoomed")
        else: self.ventana.attributes("-zoomed", True)

        # Estilos ttk (Scrollbar, Progressbar y TreeView)
        estilo = ttk.Style()
        estilo.theme_use('clam')
        estilo.configure(
            "Vertical.TScrollbar",
            gripcount = 0,
            background = COLOR_BTN_INACTIVE,
            darkcolor = COLOR_BTN_INACTIVE,
            lightcolor = COLOR_BTN_INACTIVE,
            troughcolor = COLOR_SIDEBAR,
            bordercolor = COLOR_SIDEBAR,
            arrowcolor = COLOR_TEXT_MUTED,
            width = 10
        )
        estilo.map("Vertical.TScrollbar", background = [("active", COLOR_ACCENT), ("pressed", COLOR_ACCENT)])
        estilo.configure(
            "Horizontal.TScrollbar",
            gripcount = 0,
            background = COLOR_BTN_INACTIVE,
            darkcolor = COLOR_BTN_INACTIVE,
            lightcolor = COLOR_BTN_INACTIVE,
            troughcolor = COLOR_SIDEBAR,
            bordercolor = COLOR_SIDEBAR,
            arrowcolor = COLOR_TEXT_MUTED
        )
        estilo.map("Horizontal.TScrollbar", background = [("active", COLOR_ACCENT), ("pressed", COLOR_ACCENT)])

        estilo.configure(
            "green.Horizontal.TProgressbar",
            troughcolor = COLOR_SURFACE,
            background = COLOR_SUCCESS,
            darkcolor = COLOR_SUCCESS,
            lightcolor = COLOR_SUCCESS,
            bordercolor = COLOR_SURFACE,
            thickness = 8
        )
        estilo.configure(
            "Lista.Treeview",
            background = COLOR_SIDEBAR,
            fieldbackground = COLOR_SIDEBAR,
            foreground = COLOR_TEXT_LIGHT,
            font = FONT_BOLD,
            rowheight = 32,
            borderwidth = 0
        )
        estilo.map("Lista.Treeview", background = [("selected", COLOR_ACCENT)], foreground = [("selected", COLOR_TEXT)])

        estilizarVentana(self.ventana, COLOR_BG, COLOR_BORDER)
        self.setup_ui()
        self.ventana.mainloop()

    def crearBarraMenu(self):
        barraMenu = Frame(
            self.ventana,
            bg = COLOR_SIDEBAR,
            height = 30,
            highlightbackground = COLOR_BORDER,
            highlightthickness = 3
        )
        barraMenu.pack(side = "top", fill = "x")

        def agregarBotonMenu(titulo, opciones):
            menu = MenuDesplegable(self.ventana, opciones, fuente = FONT_MAIN)
            boton = Label(
                barraMenu,
                text = titulo,
                bg = COLOR_SIDEBAR,
                fg = COLOR_TEXT,
                font = FONT_MAIN,
                padx = 12,
                pady = 5,
                cursor = "hand2"
            )
            boton.pack(side = "left")

            def alClick(_evento):
                if self.menuActivo and self.menuActivo is not menu:
                    self.menuActivo.cerrar()
                self.menuActivo = menu
                menu.mostrar(boton)
                return "break"

            boton.bind("<Enter>", lambda _e: boton.config(bg = COLOR_ACCENT))
            boton.bind("<Leave>", lambda _e: boton.config(bg = COLOR_SIDEBAR))
            boton.bind("<Button-1>", alClick)

        agregarBotonMenu("Archivo", [
            (f"Seleccionar Carpeta Origen ({teclaMulti} + O)", self.seleccionarCarpeta),
            (f"Seleccionar Carpeta Destino ({teclaMulti} + D)", self.carpetaPrincipalDestino),
            None,
            ("Recalcular Memoria IA", self.recalcularMemoriaIA)
        ])

        agregarBotonMenu("Ayuda", [
            ("Atajos de Teclado", self.mostrarAyuda)
        ])

        agregarBotonMenu("Créditos", [
            ("Acerca de...", self.mostrarCreditos)
        ])

    def mostrarAyuda(self):
        ventanaAyuda = Toplevel(self.ventana)
        ventanaAyuda.title("Atajos y Ayuda")
        ventanaAyuda.configure(bg = COLOR_BG)
        ventanaAyuda.resizable(False, False)
        ventanaAyuda.transient(self.ventana)
        ventanaAyuda.grab_set()
        ventanaAyuda.focus_force()
        centrarVentana(ventanaAyuda, 580, 390)
        estilizarVentana(ventanaAyuda, COLOR_BG, COLOR_BORDER)

        contenedor = Frame(ventanaAyuda, bg = COLOR_BG, padx = 24, pady = 20)
        contenedor.pack(fill = "both", expand = True)

        Label(
            contenedor,
            text = "Atajos de Teclado y Controles",
            bg = COLOR_BG,
            fg = COLOR_TEXT,
            font = FONT_TITLE,
            anchor = "w"
        ).pack(fill = "x")

        Label(
            contenedor,
            text = "Navega y edita tus archivos de forma rápida.",
            bg = COLOR_BG,
            fg = COLOR_TEXT_MUTED,
            font = FONT_MAIN,
            anchor = "w"
        ).pack(fill = "x", pady = (2, 14))

        tarjetaAtajos = Frame(
            contenedor,
            bg = COLOR_CARD,
            highlightbackground = COLOR_BORDER,
            highlightthickness = 1,
            padx = 12,
            pady = 10
        )
        tarjetaAtajos.pack(fill = "both", expand = True)

        canvasAtajos = Canvas(tarjetaAtajos, bg = COLOR_CARD, highlightthickness = 0)
        scrollAtajos = ScrollAuto(
            tarjetaAtajos,
            orient = "vertical",
            command = canvasAtajos.yview,
            style = "Vertical.TScrollbar",
            widgetHermano = canvasAtajos
        )
        canvasAtajos.configure(yscrollcommand = scrollAtajos.set)
        canvasAtajos.pack(side = "left", fill = "both", expand = True)

        marcoListaAtajos = Frame(canvasAtajos, bg = COLOR_CARD, padx = 4)
        ventanaListaId = canvasAtajos.create_window((0, 0), window = marcoListaAtajos, anchor = "nw")

        def actualizarScrollAtajos(_evento = None):
            canvasAtajos.itemconfig(ventanaListaId, width = canvasAtajos.winfo_width())
            canvasAtajos.configure(scrollregion = canvasAtajos.bbox("all"))

        marcoListaAtajos.bind("<Configure>", actualizarScrollAtajos)
        canvasAtajos.bind("<Configure>", actualizarScrollAtajos)

        atajos = [
            ("Escape", "Cancelar Edición o Cerrar Ventana"),
            ("Enter", "Aplicar Cambios"),
            ("Espacio", "Reproducir o Pausar Video"),
            ("Suprimir", "Eliminar Archivo Actual"),
            ("Izq / Der", "Cambiar Entre Archivos"),
            ("I", "Aceptar Sugerencia de IA"),
            ("R", "Abrir Editor de Imagen o Video"),
            ("M", "Activar o Desactivar Audio"),
            (f"{teclaMulti} + O", "Seleccionar Carpeta de Origen"),
            (f"{teclaMulti} + D", "Seleccionar Carpeta de Destino"),
            (f"{teclaMulti} + M", "Alternar Modo de Configuración"),
            (f"{teclaMulti} + N", "Crear Nueva Carpeta"),
            (f"{teclaMulti} + H", "Abrir Menú de Herramientas"),
            (f"{teclaMulti} + Z", "Deshacer Último Movimiento"),
            (f"{teclaMulti} + B", "Barra de Búsqueda"),
            ("Clic Der. en IA o Carpeta", "Vista Previa de la Carpeta"),
        ]

        for indice, (tecla, descripcion) in enumerate(atajos):
            fila = Frame(marcoListaAtajos, bg = COLOR_CARD)
            fila.pack(fill = "x", pady = 5)

            Label(
                fila,
                text = tecla,
                bg = COLOR_SIDEBAR,
                fg = COLOR_TEXT,
                font = FONT_BOLD,
                width = 20,
                pady = 4,
                highlightbackground = COLOR_BORDER,
                highlightthickness = 1
            ).pack(side = "left", padx = (0, 14))

            Label(
                fila,
                text = descripcion,
                bg = COLOR_CARD,
                fg = COLOR_TEXT,
                font = FONT_MAIN,
                anchor = "w"
            ).pack(side = "left", fill = "x", expand = True)

            if indice < len(atajos) - 1:
                Frame(marcoListaAtajos, bg = COLOR_BORDER, height = 1).pack(fill = "x", pady = 2)

        def scrollRuedaAyuda(evento):
            if canvasAtajos.yview() == (0.0, 1.0):
                return
            direccion = obtenerDireccionScroll(evento)
            if direccion != 0: canvasAtajos.yview_scroll(direccion, "units")

        ventanaAyuda.bind("<MouseWheel>", scrollRuedaAyuda)
        ventanaAyuda.bind("<Button-4>", scrollRuedaAyuda)
        ventanaAyuda.bind("<Button-5>", scrollRuedaAyuda)
        ventanaAyuda.bind("<Escape>", lambda _e: ventanaAyuda.destroy())

    def mostrarCreditos(self):
        ventanaCreditos = Toplevel(self.ventana)
        ventanaCreditos.title("Créditos")
        ventanaCreditos.configure(bg = COLOR_BG)
        ventanaCreditos.resizable(False, False)
        ventanaCreditos.transient(self.ventana)
        ventanaCreditos.grab_set()
        ventanaCreditos.focus_force()

        centrarVentana(ventanaCreditos, 420, 220)
        estilizarVentana(ventanaCreditos, COLOR_BG, COLOR_BORDER)

        contenedor = Frame(ventanaCreditos, bg = COLOR_BG, padx = 24, pady = 22)
        contenedor.pack(fill = "both", expand = True)

        Label(
            contenedor,
            text = "Organizador de Archivos",
            bg = COLOR_BG,
            fg = COLOR_TEXT,
            font = FONT_TITLE,
            anchor = "center",
            justify = "center"
        ).pack(fill = "x", pady = (0, 10))

        Label(
            contenedor,
            text = "Desarrollado por Diego Arroyo Palacios con:\nPython, Tkinter, OpenCV, MoviePy y TensorFlow.",
            bg = COLOR_BG,
            fg = COLOR_TEXT_MUTED,
            font = FONT_MAIN,
            anchor = "center",
            justify = "center"
        ).pack(fill = "x", pady = (0, 22))

        crearBoton(
            contenedorPadre = contenedor,
            texto = "Visitar mi sitio web",
            comando = lambda: webbrowser.open(urlSitioWeb),
            colorFondo = COLOR_ACCENT,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BOLD,
            relleno = (16, 10),
            empaquetar = False
        ).pack(fill = "x", side = "bottom")

        ventanaCreditos.bind("<Escape>", lambda _e: ventanaCreditos.destroy())

    def setup_ui(self):
        # PANEL IZQUIERDO
        panelIzquierdo = Frame(self.ventana, bg = COLOR_SIDEBAR, width = 250)
        panelIzquierdo.pack(side='left', fill='y')
        panelIzquierdo.pack_propagate(False)

        # CONFIGURACIÓN
        Label(panelIzquierdo, text = "CONFIGURACIÓN", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(pady = (20, 5), anchor = "w", padx = 15)

        crearBoton(contenedorPadre = panelIzquierdo, texto = "Origen", comando = self.seleccionarCarpeta, colorFondo = COLOR_ACCENT, rutaImagen = iconos["carpeta"])
        crearBoton(contenedorPadre = panelIzquierdo, texto = "Destino", comando = self.carpetaPrincipalDestino, colorFondo = COLOR_ACCENT, rutaImagen = iconos["carpeta"])

        # Separador
        Frame(panelIzquierdo, bg = COLOR_SURFACE, height = 2).pack(fill = 'x', padx = 15, pady = 15)

        # MODO DE ORGANIZACIÓN
        Label(panelIzquierdo, text = "MODO DE ORGANIZACIÓN", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(pady = (10, 5), anchor = "w", padx = 15)

        frameModo = Frame(panelIzquierdo, bg = COLOR_SIDEBAR)
        frameModo.pack(fill = "x", padx = 15, pady = (0, 10))

        self.btnModoRostros = crearBoton(
            contenedorPadre = frameModo,
            texto = "Rostros",
            comando = lambda: self.cambiarModo("rostros"),
            colorFondo = COLOR_ACCENT
        )
        self.btnModoRostros.pack(side = "left", fill = "x", expand = True, padx = (0, 3))

        self.btnModoFechas = crearBoton(
            contenedorPadre = frameModo,
            texto = "Fechas",
            comando = lambda: self.cambiarModo("fechas"),
            colorFondo = COLOR_BTN_SEC
        )
        self.btnModoFechas.pack(side = "right", fill = "x", expand = True, padx = (3, 0))

        # Separador
        Frame(panelIzquierdo, bg = COLOR_SURFACE, height = 2).pack(fill = 'x', padx = 15, pady = 15)

        # ACCIONES
        Label(panelIzquierdo, text = "ACCIONES", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(pady = (5, 5), anchor = "w", padx = 15)

        crearBoton(contenedorPadre = panelIzquierdo, texto = "Nueva Carpeta", comando = self.nuevaCarpetaPopup, colorFondo = COLOR_BTN_SEC, rutaImagen = iconos["agregar"])
        crearBoton(contenedorPadre = panelIzquierdo, texto = "Herramientas", comando = self.menuHerramientas, colorFondo = COLOR_WARNING, rutaImagen = iconos["herramientas"])
        self.btnDeshacer = crearBoton(
            contenedorPadre = panelIzquierdo,
            texto = "Deshacer Último",
            comando = self.deshacerUltimoMovimiento,
            colorFondo = COLOR_DANGER,
            rutaImagen = iconos["deshacer"]
        )
        self.btnDeshacer.config(state = 'disabled')
        self.lblHistorial = Label(panelIzquierdo, text = "0 movimientos", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_MUTED, font = FONT_MAIN)
        self.lblHistorial.pack(anchor = "w", padx = 15, pady = (0, 5))

        # Separador
        Frame(panelIzquierdo, bg = COLOR_SURFACE, height = 2).pack(fill = 'x', padx = 15, pady = 15)

        # ARCHIVO ACTUAL Y METADATOS
        frameArchivoActual = Frame(panelIzquierdo, bg = COLOR_CARD, padx = 10, pady = 10)
        frameArchivoActual.pack(side = "bottom", fill = "x", padx = 10, pady = 20)

        Label(frameArchivoActual, text = "ARCHIVO ACTUAL", bg = COLOR_CARD, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(side = "top", anchor = "w", pady = (0, 5))

        btnEliminar = crearBoton(
            contenedorPadre = frameArchivoActual,
            texto = "Eliminar",
            comando = self.eliminarArchivoActual,
            colorFondo = COLOR_DANGER,
            rutaImagen = iconos["eliminar"],
            tamanoImagen = (20, 20),
            empaquetar = False
        )
        btnEliminar.pack(side = "bottom", fill = "x", pady = (10, 0))

        # Contenedor desplazable para nombre y metadatos
        marcoInfoArchivo = Frame(frameArchivoActual, bg = COLOR_CARD)
        marcoInfoArchivo.pack(side = "top", fill = "x")

        canvasInfo = Canvas(marcoInfoArchivo, bg = COLOR_CARD, highlightthickness = 0, height = 110)
        scrollInfo = ScrollAuto(
            marcoInfoArchivo,
            orient = "vertical",
            command = canvasInfo.yview,
            style = "Vertical.TScrollbar",
            widgetHermano = canvasInfo
        )
        canvasInfo.configure(yscrollcommand = scrollInfo.set)
        canvasInfo.pack(side = "left", fill = "both", expand = True)

        frameTextoArchivo = Frame(canvasInfo, bg = COLOR_CARD)
        idVentanaInfo = canvasInfo.create_window((0, 0), window = frameTextoArchivo, anchor = "nw")

        self.lblNombreArchivo = Label(
            frameTextoArchivo,
            text = "...",
            bg = COLOR_CARD,
            fg = COLOR_TEXT,
            font = FONT_MAIN,
            wraplength = 195,
            justify = "left"
        )
        self.lblNombreArchivo.pack(anchor = "w", pady = (0, 8))

        self.lblMetadatos = Label(
            frameTextoArchivo,
            text = "",
            bg = COLOR_CARD,
            fg = COLOR_TEXT_SEC,
            font = FONT_DESC,
            wraplength = 195,
            justify = "left"
        )
        self.lblMetadatos.pack(anchor = "w")

        def ajustarAnchoCanvas(evento):
            canvasInfo.itemconfig(idVentanaInfo, width = evento.width)
            canvasInfo.configure(scrollregion = canvasInfo.bbox("all"))

        def actualizarScrollInfo(_evento = None):
            canvasInfo.configure(scrollregion = canvasInfo.bbox("all"))

        frameTextoArchivo.bind("<Configure>", actualizarScrollInfo)
        canvasInfo.bind("<Configure>", ajustarAnchoCanvas)

        def scrollRuedaInfo(evento):
            if canvasInfo.yview() != (0.0, 1.0):
                direccion = obtenerDireccionScroll(evento)
                if direccion != 0: canvasInfo.yview_scroll(direccion, "units")

        def activarScrollInfo(_evento = None):
            canvasInfo.bind_all("<MouseWheel>", scrollRuedaInfo)
            canvasInfo.bind_all("<Button-4>", scrollRuedaInfo)
            canvasInfo.bind_all("<Button-5>", scrollRuedaInfo)

        def desactivarScrollInfo(_evento = None):
            canvasInfo.unbind_all("<MouseWheel>")
            canvasInfo.unbind_all("<Button-4>")
            canvasInfo.unbind_all("<Button-5>")

        marcoInfoArchivo.bind("<Enter>", activarScrollInfo)
        marcoInfoArchivo.bind("<Leave>", desactivarScrollInfo)

        # PANEL CENTRAL
        panelCentral = Frame(self.ventana, bg = COLOR_BG)
        panelCentral.pack(side = 'left', fill = 'both', expand = True)

        self.frameImagen = Frame(panelCentral, bg = COLOR_BG)
        self.frameImagen.pack(fill = 'both', expand = True, padx = 20, pady = 20)
        self.frameImagen.pack_propagate(False)

        self.etiquetaElemento = Label(self.frameImagen, bg = COLOR_BLACK, text = "Sin Imagen Cargada", fg = COLOR_TEXT_DARK, font = FONT_TITLE)
        self.etiquetaElemento.pack(fill = 'both', expand = True)

        frameInferior = Frame(panelCentral, bg = COLOR_BG)
        frameInferior.pack(side = 'bottom', fill = 'x', pady = 15, padx = 20)

        crearBoton(
            contenedorPadre = frameInferior,
            texto = " Anterior",
            comando = self.elementoAnterior,
            colorFondo = COLOR_SURFACE,
            fuente = FONT_BUTTON,
            rutaImagen = iconos["anterior"],
            tamanoImagen = (30, 30),
            relleno = (20, 12),
            posicionImagen = "left",
            empaquetar = False
        ).pack(side = LEFT)

        crearBoton(
            contenedorPadre = frameInferior,
            texto = "Siguiente ",
            comando = self.elementoSiguiente,
            colorFondo = COLOR_SURFACE,
            fuente = FONT_BUTTON,
            rutaImagen = iconos["siguiente"],
            tamanoImagen = (30, 30),
            relleno = (20, 12),
            posicionImagen = "right",
            empaquetar = False
        ).pack(side = RIGHT)

        frameInfo = Frame(frameInferior, bg = COLOR_BG)
        frameInfo.pack(side = LEFT, fill = 'both', expand = True)

        self.lblContador = Label(frameInfo, text = "0 / 0", bg = COLOR_BG, fg = COLOR_TEXT, font = FONT_TITLE)
        self.lblContador.pack(expand = True)

        # PANEL DERECHO
        panelDerecho = Frame(self.ventana, bg = COLOR_SIDEBAR, width = 340)
        panelDerecho.pack(side = 'right', fill = 'y')
        panelDerecho.pack_propagate(False)

        # SECCIÓN IA
        cardIA = Frame(panelDerecho, bg = COLOR_CARD, padx = 10, pady = 10)
        cardIA.pack(fill = 'x', padx = 10, pady = 20)

        self.lblTituloMotor = Label(cardIA, text = "MOTOR DE IA", bg = COLOR_CARD, fg = COLOR_TEXT_SEC, font = FONT_LABELS)
        self.lblTituloMotor.pack(anchor = "w")

        self.barraCarga = ttk.Progressbar(cardIA, orient = "horizontal", mode = "determinate", style = "green.Horizontal.TProgressbar")
        self.barraCarga.pack(fill = 'x', pady = 5)
        Label(cardIA, textvariable = self.estadoCargaTexto, bg = COLOR_CARD, fg = COLOR_TEXT_LIGHT, font = FONT_MAIN).pack(anchor = "w")

        # Separador
        Frame(cardIA, bg = COLOR_SURFACE, height = 2).pack(fill = 'x', padx = 15, pady = 15)

        Label(cardIA, text = "SUGERENCIA:", bg = COLOR_CARD, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(anchor = "w")
        Label(cardIA, textvariable = self.sugerenciaIA, bg = COLOR_CARD, fg = COLOR_SUCCESS, font = FONT_TITLE, wraplength = 290, justify = "left").pack(anchor = "w", pady = 2)

        self.btnAccionIA = crearBoton(
            contenedorPadre = cardIA,
            texto = "Mover Aquí",
            fuente = FONT_BUTTON,
            colorFondo = COLOR_ACCENT
        )
        self.btnAccionIA.pack_forget()

        registrarAtajo(self.btnAccionIA, ("<Button-3>", "<Button-2>"), self.vistaPreviaSugerencia)

        # self.btnRecalcularIA = crearBoton(
        #     contenedorPadre = cardIA,
        #     texto = "Recalcular Memoria IA",
        #     comando = self.recalcularMemoriaIA,
        #     colorFondo = COLOR_DANGER_ALT
        # )
        # self.btnRecalcularIA.pack_forget()

        # Separador
        Frame(panelDerecho, bg = COLOR_SURFACE, height = 2).pack(fill = 'x', padx = 5, pady = 5)

        # SECCIÓN DE CARPETAS Y BUSCADOR
        Label(panelDerecho, text = "MOVER A:", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_SEC, font = FONT_LABELS).pack(pady = (10, 5), anchor = "w", padx = 15)

        # BUSCADOR
        self.entradaFiltro = crearBarraBusqueda(
            contenedorPadre = panelDerecho,
            alCambiar = self.aplicarFiltro,
            textoPlaceholder = "Buscar Carpeta...",
            colorFondoMarco = COLOR_SIDEBAR
        )

        # Lista desplazable de carpetas
        frameLista = Frame(panelDerecho, bg = COLOR_SIDEBAR)
        frameLista.pack(fill = "both", expand = True, padx = 5, pady = 5)

        self.canvas = Canvas(frameLista, bg = COLOR_SIDEBAR, highlightthickness = 0)
        scrollbar = ScrollAuto(frameLista, orient = "vertical", command = self.canvas.yview, style = "Vertical.TScrollbar", widgetHermano = self.canvas)
        self.scrollFrame = Frame(self.canvas, bg = COLOR_SIDEBAR)

        self.ventanaScrollID = self.canvas.create_window((0, 0), window = self.scrollFrame, anchor = "nw")
        self.canvas.configure(yscrollcommand = scrollbar.set)

        scrollbar.pack(side = "right", fill = "y")
        self.canvas.pack(side = "left", fill = "both", expand = True)

        registrarAtajo(self.scrollFrame, "<Configure>", self.actualizarRegionScroll)
        registrarAtajo(self.canvas, "<Configure>", self.actualizarRegionScroll)
        self.mouseScrollBind(self.canvas)

        # Atajos Globales
        def quitarFoco(event):
            try:
                elemento_actual = self.ventana.focus_get()
                if not elemento_actual or elemento_actual.winfo_class() not in ('Entry', 'Text'):
                    return
                if event.widget.winfo_toplevel() == self.ventana and event.widget.winfo_class() not in ('Entry', 'Text'):
                    self.ventana.after(10, self.ventana.focus_set)
            except Exception as e:
                log(archivoFuente, f"Error al quitarFoco: {e}")
                pass

        def atajoDeshacer(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            if self.btnDeshacer['state'] == 'normal': self.deshacerUltimoMovimiento()

        registrarAtajo(self.ventana, (f'<{teclaMod}-z>', f'<{teclaMod}-Z>'), atajoDeshacer)

        if sistema == 'Darwin':
            registrarAtajo(self.ventana, ('<Command-z>', '<Command-Z>'), atajoDeshacer)

        def atajoAnterior(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.elementoAnterior()

        registrarAtajo(self.ventana, '<Left>', atajoAnterior)

        def atajoSiguiente(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.elementoSiguiente()

        registrarAtajo(self.ventana, '<Right>', atajoSiguiente)

        registrarAtajo(self.ventana, (f'<{teclaMod}-m>', f'<{teclaMod}-M>'), self.alternarModoClasificacion)
        registrarAtajo(self.ventana, (f'<{teclaMod}-b>', f'<{teclaMod}-B>'), self.enfocarBarraBusqueda, ignorarInputs = False)
        registrarAtajo(self.entradaFiltro, "<Escape>", quitarFocoBusqueda, ignorarInputs = False)

        def atajoCarpetaOrigen(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.seleccionarCarpeta()

        registrarAtajo(self.ventana, (f'<{teclaMod}-o>', f'<{teclaMod}-O>'), atajoCarpetaOrigen)

        def atajoCarpetaDestino(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.carpetaPrincipalDestino()

        registrarAtajo(self.ventana, (f'<{teclaMod}-d>', f'<{teclaMod}-D>'), atajoCarpetaDestino)

        def atajoNuevaCarpeta(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.nuevaCarpetaPopup()

        registrarAtajo(self.ventana, (f'<{teclaMod}-n>', f'<{teclaMod}-N>'), atajoNuevaCarpeta)

        def atajoHerramientas(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.menuHerramientas()

        registrarAtajo(self.ventana, (f'<{teclaMod}-h>', f'<{teclaMod}-H>'), atajoHerramientas)

        def atajoEliminar(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.eliminarArchivoActual()

        registrarAtajo(self.ventana, ('<Delete>', '<BackSpace>'), atajoEliminar)

        self.ventana.bind_all("<Button-1>", quitarFoco)

    def alternarModoClasificacion(self):
        nuevoModo = "fechas" if self.modoClasificacion == "rostros" else "rostros"
        self.cambiarModo(nuevoModo)

    def enfocarBarraBusqueda(self, entradaObjetivo = None):
        barra = entradaObjetivo if hasattr(entradaObjetivo, "winfo_exists") else None

        if barra is None:
            if (
                getattr(self, "ventanaHerramientas", None)
                and self.ventanaHerramientas.winfo_exists()
                and getattr(self, "entradaBusquedaHerramientas", None)
                and self.entradaBusquedaHerramientas.winfo_exists()
            ):
                barra = self.entradaBusquedaHerramientas
            else:
                barra = getattr(self, "entradaFiltro", None)

        if barra and barra.winfo_exists():
            barra.focus_set()
            barra.select_range(0, "end")
            barra.icursor("end")

    def actualizarRegionScroll(self, _evento = None):
        anchoCanvas = self.canvas.winfo_width()
        anchoContenido = self.scrollFrame.winfo_reqwidth()
        self.canvas.itemconfig(self.ventanaScrollID, width = max(anchoCanvas, anchoContenido))
        self.canvas.configure(scrollregion = self.canvas.bbox("all"))

    def mouseScrollBind(self, widget):
        registrarAtajo(widget, ("<MouseWheel>", "<Button-4>", "<Button-5>"), self.scrollMouse)
        registrarAtajo(widget, ("<Shift-MouseWheel>", "<Shift-Button-4>", "<Shift-Button-5>"), self.scrollHorizontal)

    def scrollMouse(self, event):
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")

    def scrollHorizontal(self, evento):
        direccion = obtenerDireccionScroll(evento)
        if direccion != 0: self.canvas.xview_scroll(direccion, "units")

    def cambiarModo(self, nuevoModo: str):
        if self.modoClasificacion == nuevoModo: return

        self.modoClasificacion = nuevoModo
        self.carpetaDestino = self.destinosPorModo[nuevoModo]
        self.carpetaSugeridaActual = None

        self.btnAccionIA.pack_forget()
        self.ventana.unbind("<i>")
        self.ventana.unbind("<I>")

        if nuevoModo == "rostros":
            self.btnModoRostros.colorBase = COLOR_ACCENT
            self.btnModoRostros.config(bg = COLOR_ACCENT, fg = COLOR_TEXT, activebackground = COLOR_ACCENT, activeforeground = COLOR_TEXT)
            self.btnModoFechas.colorBase = COLOR_BTN_INACTIVE
            self.btnModoFechas.config(bg = COLOR_BTN_INACTIVE, fg = COLOR_TEXT_SEC, activebackground = COLOR_BTN_INACTIVE, activeforeground = COLOR_TEXT_SEC)
            self.lblTituloMotor.config(text = "MOTOR DE IA")

            if self.ia:
                if getattr(self.ia, "estaCargando", False):
                    self.estadoCargaTexto.set("Cargando Motor IA...")
                else:
                    self.barraCarga.stop()
                    self.barraCarga.config(mode = "determinate")
                    self.barraCarga["value"] = 100
                    self.estadoCargaTexto.set("IA Activa y Lista")
            else:
                self.barraCarga.stop()
                self.barraCarga.config(mode = "determinate")
                self.barraCarga["value"] = 0
                self.estadoCargaTexto.set("Esperando Carpeta Destino...")
        else:
            self.btnModoFechas.colorBase = COLOR_ACCENT
            self.btnModoFechas.config(bg = COLOR_ACCENT, fg = COLOR_TEXT, activebackground = COLOR_ACCENT, activeforeground = COLOR_TEXT)
            self.btnModoRostros.colorBase = COLOR_BTN_INACTIVE
            self.btnModoRostros.config(bg = COLOR_BTN_INACTIVE, fg = COLOR_TEXT_SEC, activebackground = COLOR_BTN_INACTIVE, activeforeground = COLOR_TEXT_SEC)
            self.lblTituloMotor.config(text = "METADATOS DE FECHA")
            #self.btnRecalcularIA.pack_forget()

            self.barraCarga.stop()
            self.barraCarga.config(mode = "determinate")
            if self.carpetaDestino:
                self.barraCarga["value"] = 100
                self.estadoCargaTexto.set("Modo Fechas Activo")
            else:
                self.barraCarga["value"] = 0
                self.estadoCargaTexto.set("Selecciona Carpeta Destino...")

        self.cargarCarpetasDestino()

        if not self.lista:
            self.sugerenciaIA.set("IA Inactiva" if nuevoModo == "rostros" and not self.ia else "-")
            return

        if nuevoModo == "rostros" and not self.ia:
            self.sugerenciaIA.set("IA Inactiva")
            return

        self.currentJobID += 1
        jobID = self.currentJobID
        self.sugerenciaIA.set("Analizando...")
        threading.Thread(
            target = self.predecirActual,
            args = (self.lista[self.indiceActual], jobID),
            daemon = True
        ).start()

    def cargarMetadatosAsync(self, rutaArchivo, esVideo, jobId):
        def tarea():
            _, _, _, datos = self.organizadorFechas.analizarArchivo(rutaArchivo, esVideo)
            if jobId == self.currentJobID:
                self.ventana.after(0, lambda: self.actualizarPanelMetadatos(datos))

        threading.Thread(target = tarea, daemon = True).start()

    def actualizarPanelMetadatos(self, datos):
        fechaTxt = datos["fecha"].strftime("%d/%m/%Y %H:%M") if datos.get("fecha") else "Sin fecha"
        texto = (
            f"Fecha: {fechaTxt} ({datos.get('origenFecha', '-')})\n"
            f"Ubicación: {datos.get('ubicación', 'Sin ubicación')}\n"
            f"Dispositivo: {datos.get('dispositivo', 'Desconocido')}\n"
            f"Resolución: {datos.get('resolución', '-')}"
        )
        self.lblMetadatos.config(text=texto)

    def cargarCarpetasDestino(self):
        self.carpetasDestino = {}
        if not self.carpetaDestino or not os.path.exists(self.carpetaDestino):
            self.actualizarBotones()
            return

        for carpeta in sorted(os.listdir(self.carpetaDestino)):
            rutaNivel1 = os.path.join(self.carpetaDestino, carpeta)
            if not os.path.isdir(rutaNivel1): continue

            if self.modoClasificacion == "fechas":
                subcarpetas = [
                    sub for sub in sorted(os.listdir(rutaNivel1))
                    if os.path.isdir(os.path.join(rutaNivel1, sub))
                ]
                if subcarpetas:
                    for sub in subcarpetas:
                        clave = f"{carpeta} / {sub}"
                        self.carpetasDestino[clave] = os.path.join(rutaNivel1, sub)
                else:
                    self.carpetasDestino[carpeta] = rutaNivel1
            else:
                self.carpetasDestino[carpeta] = rutaNivel1

        self.actualizarBotones()

    def actualizarBotones(self):
        for widget in self.scrollFrame.winfo_children(): widget.destroy()

        if not self.carpetasDestino:
            Label(self.scrollFrame, text = "No hay subcarpetas", bg = COLOR_SIDEBAR, fg = COLOR_TEXT_MUTED).pack(pady = 10)
            self.actualizarRegionScroll()
            return

        self.mouseScrollBind(self.scrollFrame)

        for carpeta in sorted(self.carpetasDestino.keys()):
            btnCarpeta = crearBoton(
                self.scrollFrame,
                f"  {carpeta}",
                comando = lambda c = carpeta: self.clasificar(c),
                rutaImagen = iconos["carpeta"]
            )
            btnCarpeta.config(anchor = "w", padx = 8, pady = 6)
            btnCarpeta.pack(fill = 'x', padx = 2, pady = 1)

            registrarAtajo(btnCarpeta, ("<Button-3>", "<Button-2>"), lambda c = carpeta: self.mostrarVistaPrevia(c))
            self.mouseScrollBind(btnCarpeta)

            def onEnter(_e, btn = btnCarpeta):
                btn.config(bg = COLOR_ACCENT, fg = COLOR_TEXT)

            def onLeave(_e, btn = btnCarpeta):
                btn.config(bg = COLOR_BTN_INACTIVE, fg = COLOR_TEXT_LIGHT)

            btnCarpeta.bind("<Enter>", onEnter, add = '+')
            btnCarpeta.bind("<Leave>", onLeave, add = '+')

        self.actualizarRegionScroll()

    def vistaPreviaSugerencia(self, _evento = None):
        if self.carpetaSugeridaActual:
            self.mostrarVistaPrevia(self.carpetaSugeridaActual)

    def mostrarVistaPrevia(self, nombreCarpeta):
        rutaCarpeta = self.carpetasDestino[nombreCarpeta]

        archivosImagen = [
            os.path.join(rutaCarpeta, f) for f in os.listdir(rutaCarpeta)
            if f.lower().endswith(self.imagenValida) and not f.startswith("._")
        ]

        if not archivosImagen:
            mostrarDialogo(self.ventana, "Vista Previa", f"La carpeta **'{nombreCarpeta}'** no tiene imágenes aún.", "info")
            return

        rutasActuales = []
        if self.ia and hasattr(self.ia, "obtenerRutasReferencias"):
            rutasActuales = list(self.ia.obtenerRutasReferencias(nombreCarpeta))[:5]

        for ruta in archivosImagen:
            if len(rutasActuales) >= 5: break
            if ruta not in rutasActuales: rutasActuales.append(ruta)

        vistaPrevia = Toplevel(self.ventana)
        vistaPrevia.title(f"Referencias de {nombreCarpeta}")
        vistaPrevia.configure(bg = COLOR_BG)
        vistaPrevia.transient(self.ventana)
        vistaPrevia.grab_set()
        vistaPrevia.focus_force()
        vistaPrevia.resizable(False, False)
        vistaPrevia.bind('<Escape>', lambda e: vistaPrevia.destroy())

        # Declarar la lista local y vincularla al popup para evitar que el recolector de basura libere las fotos
        listaFotos: list[ImageTk.PhotoImage | None] = [None] * len(rutasActuales)
        setattr(vistaPrevia, "listaFotos", listaFotos)

        Label(vistaPrevia, text = f"Referencias activas de {nombreCarpeta}", bg = COLOR_BG, fg = COLOR_TEXT, font = FONT_TITLE).pack(pady = (12, 6), padx = 15)

        galeriaFrame = Frame(vistaPrevia, bg = COLOR_BG)
        galeriaFrame.pack(pady = 10, padx = 10)

        listaFotos: list[ImageTk.PhotoImage | None] = [None] * len(rutasActuales)
        setattr(vistaPrevia, "listaFotos", listaFotos)
        etiquetasImagen = []

        def cargarMiniatura(rutaImagen):
            with Image.open(rutaImagen) as imgOpen:
                imgRgb = imgOpen.convert('RGB') if imgOpen.mode != 'RGB' else imgOpen.copy()
                imgRgb.thumbnail((220, 220), Image.Resampling.LANCZOS)
                return ImageTk.PhotoImage(imgRgb)

        def cambiarImagen(indice):
            nuevaRuta = filedialog.askopenfilename(
                parent = vistaPrevia,
                initialdir = rutaCarpeta,
                title = f"Seleccionar nueva imagen para posición {indice + 1}",
                filetypes = [("Imágenes", "*.jpg *.jpeg *.png *.webp")]
            )

            if not nuevaRuta: return

            try:
                fotoNueva = cargarMiniatura(nuevaRuta)
                rutasActuales[indice] = nuevaRuta
                listaFotos[indice] = fotoNueva
                etiquetasImagen[indice].config(image = fotoNueva, text = "")
                btnGuardar.config(state = "active", bg = COLOR_SUCCESS, text = "Guardar Cambios y Reentrenar IA")
            except Exception as e:
                log(archivoFuente, f"No se pudo cargar la nueva imagen de referencia: {e}")
                mostrarDialogo(vistaPrevia,"Error", "No se pudo cargar la imagen", "error")

        for i, imgPath in enumerate(rutasActuales):
            tarjeta = Frame(galeriaFrame, bg = COLOR_SIDEBAR, padx = 6, pady = 6)
            tarjeta.pack(side = 'left', padx = 6, fill = 'y')
            lblImg = Label(tarjeta, bg = COLOR_BLACK, width = 220, height = 220)

            try:
                foto = cargarMiniatura(imgPath)
                listaFotos[i] = foto
                lblImg.config(image = foto, width = 0, height = 0)
            except Exception as error:
                log(archivoFuente, f"{error}")
                lblImg.config(text = f"Error al cargar la vista previa", fg = COLOR_DANGER, width = 25, height = 12)

            lblImg.pack(pady = (0, 6))
            etiquetasImagen.append(lblImg)

            crearBoton(
                contenedorPadre = tarjeta,
                texto = "Cambiar",
                comando = lambda idx = i: cambiarImagen(idx),
                colorFondo = COLOR_BTN_SEC,
                expandir = True
            )

        def guardarYReentrenar():
            if not self.ia:
                mostrarDialogo(vistaPrevia, "Atención", "El motor de IA no está activo.", "advertencia")
                return

            btnGuardar.config(text = "Reentrenando...", state = "disabled", bg = COLOR_WARNING)
            self.ventana.update_idletasks()

            def finalizarReentrenamiento(totalCargadas):
                if vistaPrevia.winfo_exists():
                    vistaPrevia.destroy()

                mostrarDialogo(
                    self.ventana,
                    "Éxito",
                    f"Memoria de **{nombreCarpeta}** actualizada con **{totalCargadas}** rostro(s) válido(s).",
                    "info"
                )

            def hiloTrabajo():
                totalCargadas = self.ia.reentrenarCarpeta(nombreCarpeta, rutasActuales)
                self.ventana.after(0, finalizarReentrenamiento, totalCargadas)

            threading.Thread(target = hiloTrabajo, daemon = True).start()

        marcoBoton = Frame(vistaPrevia, bg = COLOR_BG)
        marcoBoton.pack(fill = 'x', pady = (6, 14))

        btnGuardar = crearBoton(
            contenedorPadre = marcoBoton,
            texto = "Cambiar Referencias",
            comando = guardarYReentrenar,
            colorFondo = COLOR_ACCENT,
            rutaImagen = iconos["cambio"],
            tamanoImagen = (16, 16),
            relleno = (12, 8),
            expandir = False
        )
        btnGuardar.pack_forget()
        btnGuardar.config(state = "disabled")
        btnGuardar.pack(anchor = "center", pady = 5)

        vistaPrevia.update_idletasks()
        estilizarVentana(vistaPrevia, COLOR_BG, COLOR_BORDER)
        centrarVentana(vistaPrevia)

    def recalcularMemoriaIA(self):
        if not self.ia:
            mostrarDialogo(self.ventana, "Sin Memoria de IA", "Seleccione una Carpeta Destino primero", "info")
            return

        if mostrarDialogo(self.ventana, "Recalcular Memoria", "¿Deseas borrar la memoria actual y recalcular todas las referencias desde cero?", "pregunta"):
            if os.path.exists(self.ia.archivoCache):
                try: os.remove(self.ia.archivoCache)
                except Exception as error:
                    log(archivoFuente, f"Error borrando caché: {error}")

            self.ia.listaConocidos.clear()
            if hasattr(self.ia, "rutasReferencias"): self.ia.rutasReferencias.clear()
            self.estadoCargaTexto.set("Recalculando Motor IA")
            self.ia.cargarReferenciasAsync()

    def actualizarBarraIA(self, actual, total, texto = ""):
        def aplicarEnHiloPrincipal():
            if actual == -1:
                self.barraCarga.config(mode = 'indeterminate')
                self.barraCarga.start(10)
                self.estadoCargaTexto.set("Cargando Motor RetinaFace...")
                return

            self.barraCarga.stop()
            self.barraCarga.config(mode = 'determinate')

            if total > 0:
                porcentaje = (actual / total) * 100
                self.barraCarga['value'] = porcentaje
                self.estadoCargaTexto.set(f"{texto} ({actual}/{total})")
            if actual >= total:
                self.barraCarga['value'] = 100
                self.estadoCargaTexto.set("IA Activa y Lista")
                if self.lista and self.modoClasificacion == "rostros":
                    self.sugerenciaIA.set("Re-Analizando...")
                    self.currentJobID += 1
                    threading.Thread(
                        target = self.predecirActual,
                        args = (self.lista[self.indiceActual], self.currentJobID),
                        daemon = True
                    ).start()

        self.ventana.after(0, aplicarEnHiloPrincipal)

    def aplicarFiltro(self, textoBusqueda = ""):
        if not hasattr(self, 'scrollFrame') or not hasattr(self, 'carpetasDestino'): return

        busquedaLimpia = normalizarTexto(textoBusqueda)
        hayResultados = False

        for widget in self.scrollFrame.winfo_children():
            if isinstance(widget, Label): widget.destroy()
            elif isinstance(widget, Button): widget.pack_forget()

        for widget in self.scrollFrame.winfo_children():
            if isinstance(widget, Button):
                if busquedaLimpia in normalizarTexto(widget.cget("text")):
                    widget.pack(fill = 'x', padx = 2, pady = 1)
                    hayResultados = True

        if not hayResultados and self.carpetasDestino and busquedaLimpia:
            Label(self.scrollFrame, text = f"No se encontró: {textoBusqueda}", bg = COLOR_SIDEBAR, fg = COLOR_WARNING, font = FONT_BOLD).pack(pady = 20)

        self.actualizarRegionScroll()

    def seleccionarCarpeta(self):
        self.carpetaOrigen = filedialog.askdirectory(title = 'Seleccione Carpeta Origen')
        self.cargarElementos()

    def carpetaPrincipalDestino(self):
        rutaSeleccionada = filedialog.askdirectory(title = 'Seleccione Carpeta Destino')
        if not rutaSeleccionada: return

        self.carpetaDestino = rutaSeleccionada
        self.destinosPorModo[self.modoClasificacion] = rutaSeleccionada

        if self.modoClasificacion == "rostros":
            self.barraCarga['value'] = 0
            self.estadoCargaTexto.set("Iniciando Motor IA...")
            self.ia = Rostros(rutaSeleccionada, progreso = self.actualizarBarraIA)
            self.ia.cargarReferenciasAsync()
        else:
            self.estadoCargaTexto.set("Modo Fechas Activo")

        self.cargarCarpetasDestino()

        if self.lista:
            self.currentJobID += 1
            threading.Thread(
                target = self.predecirActual,
                args = (self.lista[self.indiceActual], self.currentJobID),
                daemon = True
            ).start()

    def cargarElementos(self):
        if not self.carpetaOrigen: return
        try:
            self.lista = [
                os.path.join(self.carpetaOrigen, f) for f in os.listdir(self.carpetaOrigen)
                if f.lower().endswith(self.imagenValida + self.videoValido) and not f.startswith('._')
            ]
        except Exception as e:
            log(archivoFuente, f"No se pudo leer la carpeta: {e}")
            mostrarDialogo(self.ventana, "Error", f"No se pudo leer la Carpeta de Origen", "error")
            return

        if not self.lista: mostrarDialogo(self.ventana, 'Carpeta Vacía', 'Carpeta sin contenido multimedia.', "info")
        else:
            self.indiceActual = 0
            self.mostrarContenido()

    def crearControlesVideo(self):
        self.frameControlesVideo = Frame(self.frameImagen, bg = COLOR_CARD, pady = 6, padx = 10)
        self.frameControlesVideo.place(relx = 0.5, rely = 0.98, anchor = "s", relwidth = 0.95)

        self.btnPausaVideo = crearBoton(
            contenedorPadre = self.frameControlesVideo,
            comando = self.alternarPausaVideo,
            colorFondo = COLOR_CARD,
            rutaImagen = iconos["pausa"],
            tamanoImagen = (20, 20),
            relleno = (8, 8),
            expandir = False
        )
        self.btnPausaVideo.pack(side = "left", padx = (0, 8))

        iconoAudioInicial = iconos["activarAudio"] if self.videoSilenciado else iconos["desactivarAudio"]
        self.btnSilencioVideo = crearBoton(
            contenedorPadre = self.frameControlesVideo,
            comando = self.alternarSilencioVideo,
            colorFondo = COLOR_CARD,
            rutaImagen = iconoAudioInicial,
            tamanoImagen = (20, 20),
            relleno = (8, 8),
            expandir = False
        )
        self.btnSilencioVideo.pack(side = "left", padx = (0, 10))

        self.barraProgresoVideo = Scale(
            self.frameControlesVideo,
            from_ = 0,
            to = max(1.0, self.duracionVideo),
            resolution = 0.1,
            orient = "horizontal",
            showvalue = False,
            bg = COLOR_CARD,
            fg = COLOR_TEXT,
            troughcolor = COLOR_SURFACE,
            highlightthickness = 0,
            bd = 0,
            activebackground = COLOR_ACCENT
        )
        self.barraProgresoVideo.pack(side = "left", fill = "x", expand = True, padx = 10)

        self.barraProgresoVideo.bind("<ButtonPress-1>", lambda _e: setattr(self, "arrastrandoBarra", True))
        self.barraProgresoVideo.bind("<ButtonRelease-1>", self.soltarBarraVideo)

        self.lblTiempoVideo = Label(
            self.frameControlesVideo,
            text = "00:00 / 00:00",
            bg = COLOR_CARD,
            fg = COLOR_TEXT_LIGHT,
            font = FONT_MAIN
        )
        self.lblTiempoVideo.pack(side = "right", padx = (10, 0))

    def obtenerTiempoActualVideo(self):
        if self.videoPausado:
            return self.tiempoBaseVideo
        return self.tiempoBaseVideo + (time.perf_counter() - self.tiempoInicioReloj)

    def alternarPausaVideo(self, _event = None):
        if not self.reproduciendoInline or not self.capVideoActual: return

        if not self.videoPausado:
            self.tiempoBaseVideo = self.obtenerTiempoActualVideo()
            self.videoPausado = True
            if self.btnPausaVideo:
                self.btnPausaVideo.config(image = self.iconoPlay)
            if self.audioListo:
                try: pygame.mixer.music.pause()
                except Exception as error:
                    log(archivoFuente, f"Error al obtener pausa: {error}")
                    pass
        else:
            self.tiempoInicioReloj = time.perf_counter()
            self.videoPausado = False
            if self.btnPausaVideo:
                self.btnPausaVideo.config(image = self.iconoPausa)
            if self.audioListo:
                try: pygame.mixer.music.unpause()
                except Exception as error:
                    log(archivoFuente, f"Error al obtener pausa: {error}")
                    pass

    def alternarSilencioVideo(self, _event = None):
        self.videoSilenciado = not self.videoSilenciado
        volumen = 0.0 if self.videoSilenciado else 1.0
        try: pygame.mixer.music.set_volume(volumen)
        except Exception as error:
            log(archivoFuente, f"Error al silenciar volume: {error}")
            pass

        if self.btnSilencioVideo:
            imagen = self.iconoActivarAudio if self.videoSilenciado else self.iconoSilenciarAudio
            self.btnSilencioVideo.config(image = imagen)

    def soltarBarraVideo(self, _event):
        self.arrastrandoBarra = False
        nuevoSegundo = float(self.barraProgresoVideo.get())
        self.saltarTiempoVideo(nuevoSegundo)

    def saltarTiempoVideo(self, segundoObjetivo):
        if not self.capVideoActual: return

        segundoObjetivo = max(0.0, min(segundoObjetivo, self.duracionVideo))
        frameObjetivo = int(segundoObjetivo * self.fpsVideo)

        if frameObjetivo > self.ultimoFrameMostrado + 1:
            self.capVideoActual.set(cv2.CAP_PROP_POS_FRAMES, frameObjetivo)
        self.tiempoBaseVideo = segundoObjetivo
        self.tiempoInicioReloj = time.perf_counter()
        self.ultimoFrameMostrado = -1

        if self.audioListo:
            try:
                pygame.mixer.music.play(start = segundoObjetivo)
                pygame.mixer.music.set_volume(0.0 if self.videoSilenciado else 1.0)
                if self.videoPausado: pygame.mixer.music.pause()
            except Exception as error:
                log(archivoFuente, f"Error al adelantar tiempo: {error}")
                pass

    def mostrarContenido(self):
        self.detenerReproduccionInline()
        if not self.lista: return

        self.currentJobID += 1
        jobID = self.currentJobID
        contenido = self.lista[self.indiceActual]
        ext = os.path.splitext(contenido)[1].lower()
        nombreArchivo = os.path.basename(contenido)

        def atajoRecorte(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            if ext in self.imagenValida: self.abrirEditor(contenido)
            elif ext in self.videoValido: self.abrirEditorVideo(contenido)

        self.ventana.unbind('<r>')
        self.ventana.unbind('<R>')

        def atajoReproducir(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.alternarPausaVideo()

        self.ventana.unbind('<space>')

        def atajoSilencio(event = None):
            if event and event.widget.winfo_class() in ('Entry', 'Text'): return
            self.alternarSilencioVideo()

        self.ventana.unbind('<m>')
        self.ventana.unbind('<M>')

        if not archivoiCloudDescargando(contenido):
            self.etiquetaElemento.config(
                image = "",
                text = f"Archivo descargándose desde iCloud\n\n{nombreArchivo}\n\nEspera un momento...",
                compound = "none",
                fg = COLOR_TEXT_SEC
            )
            self.lblContador.config(text = f"{self.indiceActual + 1} / {len(self.lista)}")
            self.lblNombreArchivo.config(text = f"{nombreArchivo} (descargando...)")
            self.ventana.after(
                2000,
                lambda: self.mostrarContenido if jobID == self.currentJobID else None
            )
            return

        registrarAtajo(self.ventana, ('<r>', '<R>'), atajoRecorte)

        if ext in self.videoValido:
            self.ventana.bind('<space>', atajoReproducir)
            registrarAtajo(self.ventana, ('<m>', '<M>'), atajoSilencio)

        self.lblContador.config(text = f"{self.indiceActual + 1} / {len(self.lista)}")
        self.lblNombreArchivo.config(text = nombreArchivo)

        esVideoActual = ext in self.videoValido
        if ext in self.imagenValida or esVideoActual:
            self.cargarMetadatosAsync(contenido, esVideoActual, jobID)
        else:
            self.lblMetadatos.config(text = "Sin metadatos multimedia")

        self.ventana.update_idletasks()

        anchoFrame = self.frameImagen.winfo_width()
        altoFrame = self.frameImagen.winfo_height()
        if anchoFrame < 50: anchoFrame = 800
        if altoFrame < 50: altoFrame = 600

        for widget in self.frameImagen.winfo_children():
            if isinstance(widget, Button): widget.destroy()

        if ext in self.imagenValida:
            try:
                with Image.open(contenido) as img:
                    esAnimada = getattr(img, "is_animated", False) and getattr(img, "n_frames", 1) > 1

                    if esAnimada:
                        self.framesAnimacion = []
                        self.duracionesAnimacion = []

                        for frame in ImageSequence.Iterator(img):
                            frameCopia = frame.convert('RGB')
                            frameCopia.thumbnail((anchoFrame, altoFrame), Image.Resampling.LANCZOS)
                            self.framesAnimacion.append(ImageTk.PhotoImage(frameCopia))
                            duracion = frame.info.get('duration', 80)
                            self.duracionesAnimacion.append(max(20, duracion))

                        self.reproduciendoInline = True
                        self.reproducirAnimacionInline(0)
                    else:
                        imgEstatica = img.convert('RGB') if img.mode != 'RGB' else img.copy()
                        imgEstatica.thumbnail((anchoFrame, altoFrame), Image.Resampling.LANCZOS)
                        foto = ImageTk.PhotoImage(imgEstatica)
                        self.etiquetaElemento.config(image = foto, text = "", compound = "none")
                        self.etiquetaElemento.image = foto

                btnEdit = crearBoton(
                    contenedorPadre = self.frameImagen,
                    texto = "Recortar Imagen",
                    comando = lambda: self.abrirEditor(contenido),
                    colorFondo = COLOR_SURFACE,
                    rutaImagen = iconos["recortar"]
                )
                btnEdit.place(relx=0.95, rely=0.05, anchor="ne")
            except Exception as error:
                log(archivoFuente, f"No se pudo cargar la imagen: {error}")
                self.etiquetaElemento.config(
                    image = "",
                    text = f"No se pudo cargar la imagen",
                    compound = "none",
                    fg = COLOR_DANGER
                )

        elif ext in self.videoValido:
            self.iniciarVideoInline(contenido, anchoFrame, altoFrame)

            btnCrop = crearBoton(
                contenedorPadre = self.frameImagen,
                texto = "Recortar Video",
                comando = lambda: self.abrirEditorVideo(contenido),
                colorFondo = COLOR_SURFACE,
                rutaImagen = iconos["recortar"]
            )
            btnCrop.place(relx=0.95, rely=0.05, anchor="ne")

        else:
            self.ventana.unbind('<r>')
            self.ventana.unbind('<R>')

            if ext == '.pdf':
                self.etiquetaElemento.config(
                    image = self.iconoPDF,
                    text = f"Este archivo es un PDF\n\n{nombreArchivo}",
                    compound = "top",
                    font = FONT_BOLD,
                    fg = COLOR_TEXT_SEC
                )
                self.etiquetaElemento.image = self.iconoPDF
            elif ext in ('.xls', '.xlsx', '.csv'):
                self.etiquetaElemento.config(
                    image = self.iconoExcel,
                    text = f"Este archivo es un EXCEL\n\n{nombreArchivo}",
                    compound = "top",
                    font = FONT_BOLD,
                    fg = COLOR_TEXT_SEC
                )
                self.etiquetaElemento.image = self.iconoExcel
            else:
                self.etiquetaElemento.config(
                    image = self.iconoTXT,
                    text = f"Este archivo es un {ext.upper()}\n\n{nombreArchivo}",
                    compound = "none",
                    font = FONT_BOLD,
                    fg = COLOR_TEXT_SEC
                )

        self.carpetaSugeridaActual = None
        self.btnAccionIA.pack_forget()

        if self.modoClasificacion == "fechas" or self.ia:
            self.sugerenciaIA.set("Analizando...")

            def iniciarAnalisisDelay():
                if esVideoActual and self.modoClasificacion != "fechas":
                    # Espera breve para que MoviePy termine de extraer el audio sin saturar disco/CPU
                    esperaMax = 1.5
                    inicioEspera = time.time()
                    while not self.audioListo and (time.time() - inicioEspera) < esperaMax:
                        if jobID != self.currentJobID:
                            return
                        time.sleep(0.1)
                else:
                    time.sleep(0.15 if self.modoClasificacion == "fechas" else 0.3)

                if jobID == self.currentJobID:
                    threading.Thread(
                        target = self.predecirActual,
                        args = (contenido, jobID),
                        daemon = True
                    ).start()

            threading.Thread(target = iniciarAnalisisDelay, daemon = True).start()
        else:
            self.sugerenciaIA.set("IA Inactiva")

    def abrirEditor(self, rutaImagen):
        if not os.path.exists(rutaImagen):
            mostrarDialogo(self.ventana, "Error", f"El archivo no existe:\n**{rutaImagen}**", "error")
            return

        ext = os.path.splitext(rutaImagen)[1].lower()
        if ext in self.videoValido:
            mostrarDialogo(self.ventana, "Error", "Este es un archivo de video, no una imagen.", "error")
            return

        if not archivoiCloudDescargando(rutaImagen):
            mostrarDialogo(
                self.ventana,
                "Descargando",
                "El archivo aún se está descargando desde iCloud.\nEspera a que termine la descarga e intenta de nuevo.",
                "advertencia"
            )
            return

        try:
            with Image.open(rutaImagen) as imagenPrueba:
                width, height = imagenPrueba.size
            if width == 0 or height == 0:
                raise ValueError("La imagen no tiene dimensiones válidas")
        except Exception as e:
            log(archivoFuente, f"No se puede abrir la imagen: {e}")
            mostrarDialogo(self.ventana, "Error", f"No se puede abrir la imagen", "error")
            return

        self.currentJobID += 1

        def alTerminar(_coords = None):
            try:
                time.sleep(0.3)
                self.mostrarContenido()

                if (self.modoClasificacion == "fechas" or self.ia) and os.path.exists(rutaImagen):
                    self.currentJobID += 1
                    nuevoJobID = self.currentJobID
                    self.sugerenciaIA.set("Analizando...")

                    def analizarImagenEditada():
                        time.sleep(0.4)
                        if self.lista and self.indiceActual < len(self.lista) and self.lista[self.indiceActual] == rutaImagen:
                            self.predecirActual(rutaImagen, nuevoJobID)

                    threading.Thread(target = analizarImagenEditada, daemon = True).start()
                else:
                    self.sugerenciaIA.set("IA Inactiva" if not self.ia else "-")
            except Exception as error:
                log(archivoFuente, f"Error en abrir editor: {error}")
                traceback.print_exc()
        try:
            EditorImagen(self.ventana, rutaImagen, alTerminar, modoVideo = False)
        except Exception as e:
            traceback.print_exc()
            log(archivoFuente, f"No se puede abrir la imagen: {e}")
            mostrarDialogo(self.ventana, "Error", f"No se pudo abrir el editor", "error")

    def abrirEditorVideo(self, rutaVideo):
        self.detenerReproduccionInline()

        if not os.path.exists(rutaVideo):
            mostrarDialogo(self.ventana, "Error", f"El archivo no existe:\n**{rutaVideo}**", "error")
            return

        def alRecibirEdicion(datos):
            if not datos:
                self.mostrarContenido()
                return

            coords = datos.get("coords")
            inicio = datos.get("inicio", 0.0)
            fin = datos.get("fin", 0.0)
            recortarTiempo = datos.get("recortarTiempo", False)
            rotacion = datos.get("rotación", 0)

            def procesar():
                popup = None
                clip = None
                clipEditado = None
                try:
                    popup = Toplevel(self.ventana)
                    popup.title("Procesando Video...")
                    popup.geometry("350x120")
                    popup.configure(bg = COLOR_BG)
                    estilizarVentana(popup, COLOR_BG, COLOR_BORDER)

                    Label(
                        popup,
                        text = "Aplicando cambios al video, espera...",
                        font = ("Arial", 10),
                        bg = COLOR_BG,
                        fg = COLOR_TEXT
                    ).pack(pady = 35)

                    nombreBase = os.path.basename(rutaVideo)
                    rutaSalidaTemp = os.path.join(tempfile.gettempdir(), f"temp_edit_{uuid.uuid4().hex}_{nombreBase}")

                    clip = VideoFileClip(rutaVideo)
                    clipEditado = clip

                    if recortarTiempo:
                        finSeguro = min(fin, clip.duration)
                        clipEditado = clipEditado.subclipped(inicio, finSeguro)

                    if rotacion:
                        clipEditado = clipEditado.with_effects([vfx.Rotate(-rotacion)])

                    if coords:
                        x1, y1, x2, y2 = coords
                        clipEditado = clipEditado.cropped(x1 = x1, y1 = y1, x2 = x2, y2 = y2)

                    clipEditado.write_videofile(
                        rutaSalidaTemp,
                        codec = "libx264",
                        audio_codec = "aac",
                        logger = None
                    )

                    if clipEditado is not clip:
                        clipEditado.close()
                    clip.close()
                    clipEditado = None
                    clip = None
                    gc.collect()

                    moverArchivoSeguro(rutaSalidaTemp, rutaVideo)

                    self.ventana.after(0, lambda: mostrarDialogo(self.ventana, "Éxito", "Video Editado Correctamente.", "info"))
                    self.ventana.after(0, self.mostrarContenido)

                except Exception as errorProceso:
                    log(archivoFuente, f"Error al abrir editor de video: {errorProceso}")
                    self.ventana.after(0, lambda msg = "Error en editor de video": mostrarDialogo(self.ventana, "Error", msg, "error"))
                finally:
                    for recurso in (clipEditado, clip):
                        if recurso:
                            try:
                                recurso.close()
                            except Exception as error:
                                log(archivoFuente, f"Error al cerrar editor de video: {error}")
                                pass
                    if popup:
                        self.ventana.after(0, popup.destroy)

            threading.Thread(target = procesar, daemon = True).start()

        EditorImagen(self.ventana, rutaVideo, alRecibirEdicion, modoVideo = True)

    def predecirActual(self, rutaImagen, jobID):
        if jobID != self.currentJobID or not os.path.exists(rutaImagen): return

        # MODO FECHAS
        if self.modoClasificacion == "fechas":
            extension = os.path.splitext(rutaImagen)[1].lower()
            esVideo = extension in self.videoValido
            anio, mesAnio, textoSugerencia, datos = self.organizadorFechas.analizarArchivo(rutaImagen, esVideo)

            if jobID != self.currentJobID: return

            def actualizarUiFecha():
                self.actualizarPanelMetadatos(datos)
                self.sugerenciaIA.set(textoSugerencia)

                if not anio or not mesAnio or not self.carpetaDestino:
                    self.btnAccionIA.pack_forget()
                    self.carpetaSugeridaActual = None
                    self.ventana.unbind("<i>")
                    self.ventana.unbind("<I>")
                    return

                claveCarpeta = f"{anio} / {mesAnio}"
                existeCarpeta = claveCarpeta in self.carpetasDestino
                self.carpetaSugeridaActual = claveCarpeta
                textoBoton = f"Mover a: {claveCarpeta}" if existeCarpeta else f"Crear y Mover a: {claveCarpeta}"

                def ejecutarMovimientoFecha(event = None):
                    if event and event.widget.winfo_class() in ("Entry", "Text"): return
                    if jobID != self.currentJobID: return

                    if claveCarpeta not in self.carpetasDestino:
                        rutaNueva = os.path.join(self.carpetaDestino, anio, mesAnio)
                        os.makedirs(rutaNueva, exist_ok = True)
                        self.cargarCarpetasDestino()

                    self.ventana.unbind("<i>")
                    self.ventana.unbind("<I>")
                    self.clasificar(claveCarpeta)

                actualizarTextoBoton(self.btnAccionIA, textoBoton)
                self.btnAccionIA.config(command = ejecutarMovimientoFecha)
                self.btnAccionIA.pack(fill = "x", pady = 5)
                registrarAtajo(self.ventana, ("<i>", "<I>"), ejecutarMovimientoFecha)

            self.ventana.after(0, actualizarUiFecha)
            return

        # MODO ROSTROS
        if not self.ia: return

        if not self.iaLock.acquire(blocking = False): return

        res = None
        try:
            self.iaAnalizando = True
            analizarImagen = rutaImagen
            rutaTemporalFrame = None
            extension = os.path.splitext(rutaImagen)[1].lower()

            if extension in self.videoValido:
                captura = None
                try:
                    with silenciarSalidaC():
                        captura = cv2.VideoCapture(rutaImagen)
                        length = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
                        if length > 10:
                            captura.set(cv2.CAP_PROP_POS_FRAMES, int(length * 0.15))
                        exito, fotograma = captura.read()

                    if exito:
                        rutaTemporalFrame = f"temp_frame_{uuid.uuid4().hex}.jpg"
                        cv2.imwrite(rutaTemporalFrame, fotograma)
                        self.registrarArchivoTemp(rutaTemporalFrame)
                        analizarImagen = rutaTemporalFrame
                    else:
                        return
                except Exception as e:
                    log(archivoFuente, f"Error al extraer frame de video: {e}")
                    return
                finally:
                    if captura is not None:
                        captura.release()

            elif extension in ('.webp', '.gif'):
                try:
                    with Image.open(rutaImagen) as imagenAnimada:
                        imagenAnimada.seek(0)
                        frameRgb = imagenAnimada.convert('RGB')
                        rutaTemporalFrame = f"temp_frame_{uuid.uuid4().hex}.jpg"
                        frameRgb.save(rutaTemporalFrame, "JPEG")
                        self.registrarArchivoTemp(rutaTemporalFrame)
                        analizarImagen = rutaTemporalFrame
                except Exception as error:
                    log(archivoFuente, f"Error convirtiendo imagen animada para IA: {error}")
                    return

            if jobID != self.currentJobID:
                if rutaTemporalFrame:
                    self.eliminarArchivoTemp(rutaTemporalFrame)
                return

            maxIntentos = 3
            for intento in range(maxIntentos):
                if jobID != self.currentJobID:
                    if rutaTemporalFrame:
                        self.eliminarArchivoTemp(rutaTemporalFrame)
                    return

                try:
                    if not os.path.exists(analizarImagen):
                        break
                    res = self.ia.sugerirPersona(analizarImagen)
                    break
                except (PermissionError, IOError):
                    if intento < maxIntentos - 1:
                        time.sleep(0.5)
                    else:
                        res = "Error: Archivo en uso"
                except Exception as e:
                    if "Retval" in str(e) or "INTERNAL" in str(e):
                        time.sleep(0.5)
                        continue
                    log(archivoFuente, f"Error en análisis de IA: {e}")
                    res = "Error en análisis"
                    break

            if rutaTemporalFrame:
                self.eliminarArchivoTemp(rutaTemporalFrame)

            if jobID != self.currentJobID:
                return

            if res:
                if isinstance(res, str):
                    def actualizarIA(resultado: str):
                        if any(k in resultado for k in ("Desconocido", "No Detectó", "Rostro No Visible", "Error")):
                            self.btnAccionIA.pack_forget()
                            self.carpetaSugeridaActual = None
                            self.ventana.unbind('<i>')
                            self.ventana.unbind('<I>')
                        else:
                            nombreCarpeta = resultado.split(" (")[0]
                            if nombreCarpeta in self.carpetasDestino:
                                #self.btnRecalcularIA.pack(fill = 'x', pady = 5)
                                self.carpetaSugeridaActual = nombreCarpeta
                                actualizarTextoBoton(self.btnAccionIA, f"Mover a: {nombreCarpeta}")
                                self.btnAccionIA.config(command = lambda: self.clasificar(nombreCarpeta))
                                self.btnAccionIA.pack(fill = 'x', pady = 5)

                                def aceptarSugerenciaIA(event = None):
                                    if event and event.widget.winfo_class() in ('Entry', 'Text'):
                                        return
                                    if jobID == self.currentJobID:
                                        self.clasificar(nombreCarpeta)
                                        self.ventana.unbind('<i>')
                                        self.ventana.unbind('<I>')
                                registrarAtajo(self.ventana, ('<i>', '<I>'), aceptarSugerenciaIA)
                        self.sugerenciaIA.set(resultado)
                    self.ventana.after(0, actualizarIA, res)
        finally:
            self.iaAnalizando = False
            self.iaLock.release()

            if jobID != self.currentJobID and res is None:
                def limpiarEstado():
                    if self.sugerenciaIA.get() == "Analizando...": self.sugerenciaIA.set("-")
                self.ventana.after(0, limpiarEstado)

    def elementoSiguiente(self):
        if self.lista:
            self.indiceActual = (self.indiceActual + 1) % len(self.lista)
            self.mostrarContenido()

    def elementoAnterior(self):
        if self.lista:
            self.indiceActual = (self.indiceActual - 1) % len(self.lista)
            self.mostrarContenido()

    def eliminarArchivoActual(self):
        if not self.lista:
            return

        archivoActual = self.lista[self.indiceActual]
        nombreArchivo = os.path.basename(archivoActual)

        if mostrarDialogo(self.ventana, "Confirmar Eliminación", f"¿Estás seguro de que deseas eliminar permanentemente este archivo del disco?\n\n**{nombreArchivo}**", "pregunta"):
            try:
                self.detenerReproduccionInline()
                os.remove(archivoActual)
                self.lista.pop(self.indiceActual)

                if self.lista:
                    self.indiceActual %= len(self.lista)
                    self.mostrarContenido()
                else:
                    self.etiquetaElemento.config(image = "", text = "No hay más archivos.", compound = "none", fg = COLOR_TEXT_DARK)
                    self.lblContador.config(text = "0 / 0")
                    self.lblNombreArchivo.config(text = "...")
                    self.lblMetadatos.config(text = "")
                    self.btnAccionIA.pack_forget()
                    self.carpetaSugeridaActual = None
                    self.sugerenciaIA.set("-")
            except Exception as errorEliminacion:
                log(archivoFuente, f"Error - No se pudo eliminar el archivo: {errorEliminacion}")
                mostrarDialogo(
                    self.ventana,
                    "Error de Sistema",
                    "No se pudo eliminar el archivo. Puede que esté abierto en otro programa"
                    "error"
                )

    def clasificar(self, carpeta):
        if not self.lista: return

        contenido = self.lista[self.indiceActual]
        nombreArchivo = os.path.basename(contenido)
        carpetaOrigen = os.path.dirname(contenido)
        destino = os.path.join(self.carpetasDestino[carpeta], nombreArchivo)
        esVideo = contenido.lower().endswith(self.videoValido)

        self.currentJobID += 1
        self.detenerReproduccionInline()

        try:
            if not os.path.exists(contenido):
                mostrarDialogo(self.ventana, "Error", f"El archivo ya no existe:\n**{nombreArchivo}**", "error")
                return

            gc.collect()
            intentos = 0
            maxIntentos = 8 if esVideo else 4
            delay_base = 0.4 if esVideo else 0.2

            while intentos < maxIntentos:
                try:
                    with open(contenido, 'r+b'):
                        pass
                    break
                except (PermissionError, IOError):
                    intentos += 1
                    gc.collect()
                    if intentos < maxIntentos:
                        time.sleep(delay_base * (1 + intentos * 0.1))
                    else:
                        if mostrarDialogo(
                                self.ventana,
                                "Archivo en uso",
                                f"El archivo **'{nombreArchivo}'** sigue en uso por el sistema (o sincronizando con iCloud).\n\n"
                                "¿Deseas esperar 3 segundos y reintentar?",
                                "pregunta"
                        ):
                            time.sleep(3)
                            intentos = 0
                        else:
                            return

            self.historialMovimientos.append({
                'origen': carpetaOrigen,
                'destino': destino,
                'nombre': nombreArchivo,
                'carpeta_nombre': carpeta,
                'indice_original': self.indiceActual
            })

            if len(self.historialMovimientos) > self.MAX_HISTORIAL:
                self.historialMovimientos.pop(0)

            moverArchivoSeguro(contenido, destino)

            extension = os.path.splitext(contenido)[1].lower()
            if self.modoClasificacion == "rostros" and self.ia and extension in self.imagenValida:
                threading.Thread(
                    target = self.ia.agregarImagenReferencia,
                    args = (carpeta, destino),
                    daemon = True
                ).start()

            self.lista.pop(self.indiceActual)
            self.btnDeshacer.config(state = 'normal', bg = COLOR_DANGER)
            self.lblHistorial.config(text = f"{len(self.historialMovimientos)} movimientos")

            if self.lista:
                self.indiceActual %= len(self.lista)
                self.mostrarContenido()
            else:
                self.etiquetaElemento.config(image = "", text = "¡Carpeta terminada!", fg = COLOR_TEXT_DARK)
                self.lblContador.config(text = "0 / 0")
                self.lblNombreArchivo.config(text = "...")
                self.lblMetadatos.config(text = "")
                self.sugerenciaIA.set("-")
                self.carpetaSugeridaActual = None
                self.btnAccionIA.pack_forget()

        except Exception as e:
            if self.historialMovimientos and self.historialMovimientos[-1]['nombre'] == nombreArchivo:
                self.historialMovimientos.pop()
            traceback.print_exc()
            log(archivoFuente, f"Error al mover archivo: {e}")
            mostrarDialogo(self.ventana, 'Error', f'Error al mover', "error")

    def nuevaCarpetaPopup(self):
        if not self.carpetaDestino:
            mostrarDialogo(self.ventana, "Atención", "Selecciona primero la carpeta de destino.", "advertencia")
            return

        nuevaCarpeta = Toplevel(self.ventana)
        nuevaCarpeta.title("Nueva Carpeta")
        nuevaCarpeta.transient(self.ventana)  # Ventana sobre la ventana padre
        nuevaCarpeta.grab_set()  # Bloquea la interacción con la ventana padre
        nuevaCarpeta.focus_force()  # Fuerza el foco del teclado a la ventana
        nuevaCarpeta.bind('<Escape>', lambda e: nuevaCarpeta.destroy())
        centrarVentana(nuevaCarpeta, 650, 100, True)
        nuevaCarpeta.configure(bg = COLOR_BG)
        estilizarVentana(nuevaCarpeta, COLOR_BG, COLOR_BORDER)

        contenedorPrincipal = Frame(nuevaCarpeta, bg = COLOR_BG)
        contenedorPrincipal.pack(fill = "x", expand = True, padx = 15)

        Label(contenedorPrincipal, text = "Nombre de la carpeta:", bg = COLOR_BG, fg = COLOR_TEXT, font = FONT_LABELS).pack(side = "left", padx = (0, 8))

        contenedor = Frame(contenedorPrincipal, bg = COLOR_SURFACE)
        contenedor.pack(side = "left", fill = "x", expand = True, padx = (0, 6))
        nombreCarpeta = Entry(contenedor, bg = COLOR_SURFACE, fg = COLOR_TEXT, insertbackground = COLOR_TEXT, bd = 0, font = FONT_MAIN)
        nombreCarpeta.pack(side = "left", fill = "x", expand = True, padx = 10, ipady = 6)
        nombreCarpeta.focus()

        def confirmar(_event = None):
            nombre = nombreCarpeta.get().strip()
            if nombre:
                path = os.path.join(self.carpetaDestino, nombre)
                try:
                    os.makedirs(path, exist_ok = True)
                    self.cargarCarpetasDestino()
                    nuevaCarpeta.destroy()
                except Exception as e:
                    log(archivoFuente, f"Error en Nueva Carpeta: {e}")
                    mostrarDialogo(self.ventana, "Error", "Ocurrió un error al crear la nueva carpeta", "error")

        nuevaCarpeta.bind('<Return>', confirmar)
        btnCrear = crearBoton(
            contenedorPadre = contenedorPrincipal,
            texto = "Crear",
            comando = confirmar,
            colorFondo = COLOR_ACCENT,
            relleno = (16, 6),
            expandir = False
        )
        btnCrear.pack_forget()
        btnCrear.pack(side = "right")

    def menuHerramientas(self):
        self.ventanaHerramientas = Toplevel(self.ventana)
        self.ventanaHerramientas.withdraw()
        self.ventanaHerramientas.title("Herramientas Avanzadas")
        self.ventanaHerramientas.transient(self.ventana)
        self.ventanaHerramientas.configure(bg = COLOR_BG)
        self.ventanaHerramientas.resizable(False, False)
        self.ventanaHerramientas.bind('<Escape>', lambda _e: self.ventanaHerramientas.destroy())

        # Encabezado
        marcoHeader = Frame(self.ventanaHerramientas, bg = COLOR_BG)
        marcoHeader.pack(fill = "x", padx = 20, pady = (18, 10))

        Label(
            marcoHeader,
            text = "Limpieza y Renombrado",
            bg = COLOR_BG,
            fg = COLOR_TEXT,
            font = FONT_TITLE
        ).pack(anchor = "w")

        Label(
            marcoHeader,
            text = "Elimina duplicados por hash y renombra archivos secuencialmente.",
            bg = COLOR_BG,
            fg = COLOR_TEXT_SEC,
            font = FONT_MAIN
        ).pack(anchor = "w", pady = (2, 0))

        # Barra de estado y progreso en la parte inferior
        marcoProgreso = Frame(self.ventanaHerramientas, bg = COLOR_CARD, padx = 15, pady = 12)
        marcoProgreso.pack(side = "bottom", fill = "x", padx = 20, pady = (10, 18))

        marcoEstado = Frame(marcoProgreso, bg = COLOR_CARD)
        marcoEstado.pack(fill = "x", pady = (0, 6))

        etiquetaEstado = Text(
            marcoEstado,
            height = 1,
            bg = COLOR_CARD,
            fg = COLOR_TEXT_MUTED,
            font = FONT_BOLD,
            wrap = "none",
            bd = 0,
            highlightthickness = 0,
            relief = "flat",
            cursor = "arrow"
        )
        etiquetaEstado.pack(side = "top", fill = "x")

        scrollbar = ScrollAuto(marcoEstado, orient = "horizontal", command = etiquetaEstado.xview, style = "Horizontal.TScrollbar", widgetHermano = etiquetaEstado)
        etiquetaEstado.config(xscrollcommand = scrollbar.set)

        etiquetaEstado.insert("1.0", "Esperando...")
        etiquetaEstado.config(state = "disabled")

        barraProgreso = ttk.Progressbar(
            marcoProgreso,
            orient = "horizontal",
            mode = "determinate",
            style = "green.Horizontal.TProgressbar"
        )
        barraProgreso.pack(fill = "x")

        def actualizarEstado(mensaje, color = None):
            etiquetaEstado.config(state = "normal")
            if color: etiquetaEstado.config(fg = color)
            etiquetaEstado.delete("1.0", "end")
            etiquetaEstado.insert("1.0", mensaje)
            etiquetaEstado.see("1.0")
            etiquetaEstado.config(state = "disabled")

        def actualizarInterfaz(actual, total, mensaje):
            if not self.ventanaHerramientas.winfo_exists():
                return
            barraProgreso["maximum"] = total if total > 0 else 100
            barraProgreso["value"] = actual
            textoEstado = f"{mensaje} ({int(actual / total * 100)}%)" if total > 0 else mensaje
            actualizarEstado(textoEstado)

        self.renombrar.progresoLlamada = lambda c, t, m = "": self.ventanaHerramientas.after(0, actualizarInterfaz, c, t, m)

        def correrProceso(rutas):
            if not isinstance(rutas, list):
                rutas = [rutas]
            if not rutas:
                mostrarDialogo(self.ventanaHerramientas, "Atención", "No hay carpetas disponibles para procesar.", "advertencia")
                return

            if mostrarDialogo(self.ventanaHerramientas, "Confirmar", "El proceso iniciará ahora. ¿Deseas continuar?", "pregunta"):
                barraProgreso["value"] = 0
                actualizarEstado("Iniciando proceso...", COLOR_TEXT_LIGHT)

                def trabajador():
                    for ruta in rutas:
                        self.renombrar.procesarCarpeta(ruta)

                    def alFinalizar():
                        if self.ventanaHerramientas.winfo_exists():
                            mostrarDialogo(self.ventanaHerramientas, "Listo", "Proceso Finalizado Correctamente.", "info")
                        self.cargarElementos()
                        self.cargarCarpetasDestino()

                    self.ventanaHerramientas.after(0, alFinalizar)

                threading.Thread(target = trabajador, daemon = True).start()

        # Mensaje si no hay carpetas cargadas
        if not self.carpetaDestino:
            mostrarDialogo(self.ventana, "Sin Carpeta Destino", "Selecciona una Carpeta Destino para habilitar las herramientas", "info")
            return

        # Tarjeta de acciones rápidas
        marcoAcciones = Frame(self.ventanaHerramientas, bg = COLOR_CARD, padx = 12, pady = 12)
        marcoAcciones.pack(fill = "x", padx = 20, pady = (0, 12))

        Label(
            marcoAcciones,
            text = "ACCIONES RÁPIDAS",
            bg = COLOR_CARD,
            fg = COLOR_TEXT_SEC,
            font = FONT_BOLD
        ).pack(anchor = "w", padx = 4, pady = (0, 6))

        if self.carpetaOrigen:
            btnOrigen = crearBoton(
                marcoAcciones,
                "Limpiar Carpeta Origen (Actual)",
                lambda: correrProceso(self.carpetaOrigen),
                colorFondo = COLOR_BTN_INACTIVE,
                relleno = (12, 8)
            )
            btnOrigen.pack(fill = "x", padx = 4, pady = 3)

        if self.carpetaDestino:
            rutasDestino = list(self.carpetasDestino.values())
            btnTodas = crearBoton(
                marcoAcciones,
                "Limpiar TODAS las Subcarpetas Destino",
                lambda: correrProceso(rutasDestino),
                colorFondo = COLOR_WARNING,
                relleno = (12, 8)
            )
            btnTodas.pack(fill = "x", padx = 4, pady = 3)

            # Tarjeta de selección específica
            marcoSeleccion = Frame(self.ventanaHerramientas, bg = COLOR_CARD, padx = 12, pady = 10)
            marcoSeleccion.pack(fill = "both", expand = True, padx = 20, pady = (0, 4))

            Label(
                marcoSeleccion,
                text = "SELECCIONAR SUBCARPETA ESPECÍFICA",
                bg = COLOR_CARD,
                fg = COLOR_TEXT_SEC,
                font = FONT_BOLD
            ).pack(anchor = "w", pady = (0, 2))

            Label(
                marcoSeleccion,
                text = f"Doble clic para procesar una, o {teclaMulti}/Shift + clic para varias.",
                bg = COLOR_CARD,
                fg = COLOR_TEXT_SEC,
                font = FONT_MAIN
            ).pack(anchor = "w", pady = (0, 6))

            # BUSCADOR
            todasLasCarpetas = sorted(self.carpetasDestino.keys())

            def actualizarBotonSeleccion(_evento = None):
                cantidad = len(listaCarpetas.selection())
                if cantidad >= 2:
                    btnProcesar.colorBase = COLOR_ACCENT
                    btnProcesar.config(
                        text = f"Procesar {cantidad} carpetas",
                        state = "normal",
                        bg = COLOR_ACCENT,
                        fg = COLOR_TEXT,
                        activebackground = COLOR_ACCENT,
                        activeforeground = COLOR_TEXT
                    )
                elif cantidad == 1:
                    btnProcesar.colorBase = COLOR_ACCENT
                    btnProcesar.config(
                        text = "Procesar carpeta seleccionada",
                        state = "normal",
                        bg = COLOR_ACCENT,
                        fg = COLOR_TEXT,
                        activebackground = COLOR_ACCENT,
                        activeforeground = COLOR_TEXT
                    )
                else:
                    btnProcesar.colorBase = COLOR_BTN_INACTIVE
                    btnProcesar.config(
                        text = "Procesar Selección",
                        state = "disabled",
                        bg = COLOR_BTN_INACTIVE,
                        fg = COLOR_TEXT_MUTED,
                        activebackground = COLOR_BTN_INACTIVE,
                        activeforeground = COLOR_TEXT_MUTED
                    )

            def filtrarLista(textoBusqueda = ""):
                listaCarpetas.delete(*listaCarpetas.get_children())
                busquedaLimpia = normalizarTexto(textoBusqueda)
                for nombreCarpeta in todasLasCarpetas:
                    if busquedaLimpia in normalizarTexto(nombreCarpeta):
                        listaCarpetas.insert("", END, text = nombreCarpeta, values = (nombreCarpeta,))
                actualizarBotonSeleccion()

            self.entradaBusquedaHerramientas = crearBarraBusqueda(
                contenedorPadre = marcoSeleccion,
                alCambiar = filtrarLista,
                textoPlaceholder = "Buscar Carpeta...",
                colorFondoMarco = COLOR_CARD,
                margenX = 4,
                margenY = (0, 8)
            )

            def procesarDobleClic(evento):
                itemId = listaCarpetas.identify_row(evento.y)
                if not itemId:
                    return
                nombreCarpeta = listaCarpetas.item(itemId, "values")[0]
                correrProceso(self.carpetasDestino[nombreCarpeta])

            def procesarSeleccionMultiple():
                seleccion = listaCarpetas.selection()
                if not seleccion:
                    mostrarDialogo(
                        self.ventanaHerramientas,
                        "Atención",
                        "Selecciona al menos una carpeta de la lista.",
                        "info"
                    )
                    return

                rutasSeleccionadas = [
                    self.carpetasDestino[listaCarpetas.item(item, "values")[0]]
                    for item in seleccion
                ]
                correrProceso(rutasSeleccionadas)

            # Botón fijado abajo antes de la lista para que no se oculte
            btnProcesar = crearBoton(
                marcoSeleccion,
                "Procesar Selección",
                procesarSeleccionMultiple,
                colorFondo = COLOR_BTN_INACTIVE,
                relleno = (12, 8),
                empaquetar = False
            )
            btnProcesar.config(state = "disabled")
            btnProcesar.pack(side = "bottom", fill = "x", padx = 4, pady = (8, 0))

            filasVisibles = 10
            marcoLista = Frame(marcoSeleccion, bg = COLOR_SIDEBAR, padx = 2, pady = 2)
            marcoLista.pack(fill = "x", padx = 4)

            listaCarpetas = ttk.Treeview(
                marcoLista,
                show = "tree",
                selectmode = "extended",
                style = "Lista.Treeview",
                height = 10,
                cursor = self.cursor
            )
            barraScroll = ScrollAuto(marcoLista, orient = "vertical", command = listaCarpetas.yview,
                                     style = "Vertical.TScrollbar", widgetHermano = listaCarpetas)
            barraScroll.pack(side = "right", fill = "y")
            listaCarpetas.configure(yscrollcommand = barraScroll.set)
            listaCarpetas.pack(side = "left", fill = "both", expand = True)

            for carpeta in todasLasCarpetas:
                listaCarpetas.insert("", END, text = carpeta, values = (carpeta,))

            itemsLista = listaCarpetas.get_children()
            if itemsLista:
                self.ventanaHerramientas.update_idletasks()
                cajaFila = listaCarpetas.bbox(itemsLista[0])
                if isinstance(cajaFila, tuple) and len(cajaFila) == 4:
                    margenInterno = int(cajaFila[1])
                    altoFilaReal = int(cajaFila[3])
                    altoExactoLista = (filasVisibles * altoFilaReal) + (margenInterno * 2) + 4
                    marcoLista.configure(height = altoExactoLista)
                    marcoLista.pack_propagate(False)

            listaCarpetas.bind("<Double-Button-1>", procesarDobleClic)
            listaCarpetas.bind("<<TreeviewSelect>>", actualizarBotonSeleccion)
            registrarAtajo(self.ventanaHerramientas, (f'<{teclaMod}-b>', f'<{teclaMod}-B>'), self.enfocarBarraBusqueda, ignorarInputs = False)
            registrarAtajo(self.entradaBusquedaHerramientas, "<Escape>", quitarFocoBusqueda, ignorarInputs = False)

        self.ventanaHerramientas.update_idletasks()
        altoNecesario = self.ventanaHerramientas.winfo_reqheight()
        centrarVentana(self.ventanaHerramientas, 500, altoNecesario)
        estilizarVentana(self.ventanaHerramientas, COLOR_BG, COLOR_BORDER)
        self.ventanaHerramientas.deiconify()
        self.ventanaHerramientas.grab_set()
        self.ventanaHerramientas.focus_force()

    def deshacerUltimoMovimiento(self):
        if not self.historialMovimientos:
            mostrarDialogo(self.ventana, "Info", "No hay movimientos para deshacer", "info")
            return

        ultimo = self.historialMovimientos.pop()
        self.lblHistorial.config(text = f"{len(self.historialMovimientos)} movimientos")

        archivoActual = ultimo['destino']
        rutaOrigen = os.path.join(ultimo['origen'], ultimo['nombre'])

        try:
            if not os.path.exists(archivoActual):
                mostrarDialogo(self.ventana, "Error", f"El archivo **'{ultimo['nombre']}'** ya no existe en la carpeta destino.\nNo se puede deshacer.", "error")
                return

            if os.path.exists(rutaOrigen):
                if not mostrarDialogo(self.ventana, "Conflicto", "Ya existe un archivo con ese nombre en la carpeta origen.\n¿Sobreescribir?", "pregunta"):
                    self.historialMovimientos.append(ultimo)
                    return

            moverArchivoSeguro(archivoActual, rutaOrigen)

            if self.carpetaOrigen == ultimo['origen']:
                self.cargarElementos()
                try:
                    self.indiceActual = self.lista.index(rutaOrigen)
                except ValueError:
                    self.indiceActual = 0
                self.mostrarContenido()

            self.ventana.after(100, lambda: mostrarDialogo(self.ventana, "Deshecho", f"**'{ultimo['nombre']}'** restaurado a su ubicación original", "info"))

            if not self.historialMovimientos:
                self.btnDeshacer.config(state = 'disabled', bg = COLOR_BTN_SEC)

        except Exception as e:
            self.historialMovimientos.append(ultimo)
            log(archivoFuente, f"No se pudo deshacer el último movimiento: {e}")
            mostrarDialogo(self.ventana, 'Error', f"No se pudo deshacer el último movimiento.", "error")

    def iniciarVideoInline(self, rutaVideo, anchoMax, altoMax):
        with silenciarSalidaC():
            self.capVideoActual = cv2.VideoCapture(rutaVideo)

        if not self.capVideoActual.isOpened():
            self.etiquetaElemento.config(text = "Video sin vista previa", image = "", compound = "none", fg = COLOR_TEXT_DARK)
            return

        self.fpsVideo = self.capVideoActual.get(cv2.CAP_PROP_FPS) or 30.0
        totalFrames = int(self.capVideoActual.get(cv2.CAP_PROP_FRAME_COUNT))
        self.duracionVideo = totalFrames / self.fpsVideo if totalFrames > 0 else 1.0

        anchoOrig = int(self.capVideoActual.get(cv2.CAP_PROP_FRAME_WIDTH))
        altoOrig = int(self.capVideoActual.get(cv2.CAP_PROP_FRAME_HEIGHT))
        escala = min(anchoMax / max(1, anchoOrig), (altoMax - 55) / max(1, altoOrig))
        anchoDestino = max(1, int(anchoOrig * escala))
        altoDestino = max(1, int(altoOrig * escala))

        self.reproduciendoInline = True
        self.videoPausado = False
        self.audioListo = False
        self.tiempoBaseVideo = 0.0
        self.ultimoFrameMostrado = -1

        self.detenerAudio.clear()
        self.archivoAudioTemp = os.path.join(tempfile.gettempdir(), f"temp_audio_{uuid.uuid4().hex}.wav")

        self.crearControlesVideo()

        # Muestra el primer fotograma antes de arrancar el reloj para evitar saltos iniciales
        exitoInicial, frameInicial = self.capVideoActual.read()
        if exitoInicial:
            self.ultimoFrameMostrado = 0
            frameRedim = cv2.resize(frameInicial, (anchoDestino, altoDestino), interpolation = cv2.INTER_LINEAR)
            frameRgb: Any = cv2.cvtColor(frameRedim, cv2.COLOR_BGR2RGB)
            fotoInicial = ImageTk.PhotoImage(Image.fromarray(frameRgb))
            self.etiquetaElemento.config(image = fotoInicial, text = "", compound = "none")
            self.etiquetaElemento.image = fotoInicial

        self.tiempoInicioReloj = time.perf_counter()

        rutaAudioLocal = self.archivoAudioTemp

        def hiloAudio():
            clipLocal = None
            try:
                if self.detenerAudio.is_set():
                    return

                clipLocal = VideoFileClip(rutaVideo)
                self.clipMoviePy = clipLocal

                if self.detenerAudio.is_set():
                    return

                if clipLocal.audio and rutaAudioLocal:
                    clipLocal.audio.write_audiofile(
                        rutaAudioLocal,
                        codec = "pcm_s16le",
                        logger = None
                    )

                    if getattr(clipLocal, "audio", None):
                        clipLocal.audio.close()
                    clipLocal.close()
                    if self.clipMoviePy is clipLocal:
                        self.clipMoviePy = None
                    clipLocal = None

                    if not self.detenerAudio.is_set() and os.path.exists(rutaAudioLocal):
                        pygame.mixer.music.load(rutaAudioLocal)
                        pygame.mixer.music.set_volume(0.0 if self.videoSilenciado else 1.0)
                        segundoActual = self.obtenerTiempoActualVideo()
                        pygame.mixer.music.play(start = segundoActual)
                        if self.videoPausado:
                            pygame.mixer.music.pause()
                        self.audioListo = True
            except Exception as error:
                log(archivoFuente, f"Error en audio inline: {error}")
            finally:
                if clipLocal is not None:
                    try:
                        if getattr(clipLocal, "audio", None):
                            clipLocal.audio.close()
                        clipLocal.close()
                    except Exception as error:
                        log(archivoFuente, f"Error al cerrar clipLocal: {error}")
                    if self.clipMoviePy is clipLocal:
                        self.clipMoviePy = None
                gc.collect()

        threading.Thread(target = hiloAudio, daemon = True).start()

        intervaloMs = max(10, int(1000 / self.fpsVideo))

        def actualizarFrame():
            if not self.reproduciendoInline or not self.capVideoActual:
                return

            if self.videoPausado:
                self.idAfterReproduccion = self.ventana.after(40, actualizarFrame)
                return

            tiempoActual = self.obtenerTiempoActualVideo()

            if tiempoActual >= self.duracionVideo:
                self.saltarTiempoVideo(0.0)
                tiempoActual = 0.0

            frameObjetivo = int(tiempoActual * self.fpsVideo)

            if frameObjetivo != self.ultimoFrameMostrado:
                saltoFrames = frameObjetivo - self.ultimoFrameMostrado

                if 1 < saltoFrames <= 30:
                    for _ in range(saltoFrames - 1):
                        self.capVideoActual.grab()
                elif saltoFrames > 30 or saltoFrames < 0:
                    self.capVideoActual.set(cv2.CAP_PROP_POS_FRAMES, frameObjetivo)

                exito, frame = self.capVideoActual.read()

                if exito:
                    self.ultimoFrameMostrado = frameObjetivo
                    fRedim = cv2.resize(frame, (anchoDestino, altoDestino), interpolation = cv2.INTER_LINEAR)
                    fRgb: Any = cv2.cvtColor(fRedim, cv2.COLOR_BGR2RGB)
                    foto = ImageTk.PhotoImage(Image.fromarray(fRgb))

                    self.etiquetaElemento.config(image = foto, text = "", compound = "none")
                    self.etiquetaElemento.image = foto

            if not self.arrastrandoBarra and self.barraProgresoVideo:
                self.barraProgresoVideo.set(tiempoActual)
            if self.lblTiempoVideo:
                self.lblTiempoVideo.config(
                    text = f"{formatearTiempo(tiempoActual)} / {formatearTiempo(self.duracionVideo)}"
                )

            self.idAfterReproduccion = self.ventana.after(intervaloMs, actualizarFrame)

        self.idAfterReproduccion = self.ventana.after(intervaloMs, actualizarFrame)

    def detenerReproduccionInline(self):
        self.reproduciendoInline = False
        self.videoPausado = False
        self.arrastrandoBarra = False
        self.audioListo = False
        self.ultimoFrameMostrado = -1

        if self.idAfterReproduccion:
            try:
                self.ventana.after_cancel(self.idAfterReproduccion)
            except Exception as error:
                log(archivoFuente, f"Error en after: {error}")
                pass
            self.idAfterReproduccion = None

        if self.frameControlesVideo:
            try:
                self.frameControlesVideo.destroy()
            except Exception as error:
                log(archivoFuente, f"Error en frameControlesVideo: {error}")
                pass
            self.frameControlesVideo = None

        self.framesAnimacion.clear()
        self.duracionesAnimacion.clear()

        self.detenerAudio.set()
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception as error:
            log(archivoFuente, f"Error en musica: {error}")
            pass

        if self.capVideoActual:
            try:
                self.capVideoActual.release()
            except Exception as error:
                log(archivoFuente, f"Error en captura: {error}")
                pass
            self.capVideoActual = None

        if self.clipMoviePy:
            try:
                if getattr(self.clipMoviePy, "audio", None):
                    self.clipMoviePy.audio.close()
                self.clipMoviePy.close()
            except Exception as error:
                log(archivoFuente, f"Error en clipMoviePy: {error}")
            self.clipMoviePy = None

        gc.collect()

        if self.archivoAudioTemp:
            rutaAudio = self.archivoAudioTemp
            self.archivoAudioTemp = None

            def limpiarAudio():
                for _ in range(10):
                    try:
                        if os.path.exists(rutaAudio):
                            os.remove(rutaAudio)
                        break
                    except Exception as errorDetener:
                        log(archivoFuente, f"Error en limpiar: {errorDetener}")
                        time.sleep(0.2)

            threading.Thread(target = limpiarAudio, daemon = True).start()

    def reproducirAnimacionInline(self, indiceFrame):
        if not self.reproduciendoInline or not self.framesAnimacion:
            return

        fotoActual = self.framesAnimacion[indiceFrame]
        self.etiquetaElemento.config(image = fotoActual, text = "", compound = "none")
        self.etiquetaElemento.image = fotoActual

        siguienteIndice = (indiceFrame + 1) % len(self.framesAnimacion)
        esperaMs = self.duracionesAnimacion[indiceFrame]
        self.idAfterReproduccion = self.ventana.after(
            esperaMs,
            lambda: self.reproducirAnimacionInline(siguienteIndice)
        )

    def registrarArchivoTemp(self, ruta):
        with self.tempCleanupLock:
            self.archivosTempActivos.add(ruta)

    def eliminarArchivoTemp(self, ruta):
        if os.path.exists(ruta):
            try:
                os.remove(ruta)
            except Exception as e:
                log(archivoFuente, f"No se pudo eliminar {ruta}: {e}")
        with self.tempCleanupLock:
            self.archivosTempActivos.discard(ruta)

    def limpiarTemporales(self):
        with self.tempCleanupLock:
            archivos_a_limpiar = list(self.archivosTempActivos)
            self.archivosTempActivos.clear()

        for ruta in archivos_a_limpiar:
            if os.path.exists(ruta):
                try:
                    os.remove(ruta)
                except Exception as e:
                    log(archivoFuente, f"No se pudo eliminar {ruta}: {e}")

    def cerrarAplicacion(self):
        try:
            self.detenerReproduccionInline()
            self.limpiarTemporales()
            try:
                pygame.mixer.quit()
            except Exception as error:
                log(archivoFuente, f"Error al cerrar: {error}")
                pass
        except Exception as e:
            log(archivoFuente, f"Error al cerrar: {e}")
        finally:
            try:
                self.ventana.destroy()
            except Exception as error:
                log(archivoFuente, f"Error al cerrar: {error}")
                pass


if __name__ == "__main__":
    instalarCapturaErrores()
    Organizador()
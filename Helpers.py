import inspect
import os
import shutil
import threading
import time
import ctypes
import platform
import re
import math
import gc
import sys
import logging
from logging.handlers import RotatingFileHandler
from PIL import Image, ImageTk
from contextlib import contextmanager
from tkinter import Button, END, Entry, Frame, StringVar, ttk, Toplevel, Label, Text
from tkinter import font as tkFont
from typing import Literal

# Paleta de Colores
COLOR_BG = "#202124"
COLOR_SIDEBAR = "#2f3136"
COLOR_BORDER = "#2c2c2e"
COLOR_CARD = "#202225"
COLOR_SURFACE = "#40444b"
COLOR_BTN_INACTIVE = "#36393f"
COLOR_BTN_SEC = "#4f545c"
COLOR_BTN_HOVER = "#585d66"
COLOR_ACCENT = "#5865F2"
COLOR_SELECTION = "#007aff"
COLOR_SUCCESS = "#3ba55c"
COLOR_WARNING = "#faa61a"
COLOR_CUTTING = "#ffcc00"
COLOR_DANGER = "#ed4245"
COLOR_DANGER_ALT = "#f44336"
COLOR_TEXT = "#ffffff"
COLOR_TEXT_LIGHT = "#dcddde"
COLOR_TEXT_SEC = "#b9bbbe"
COLOR_TEXT_MUTED = "#8e8e93"
COLOR_OUT_SELECTION = "gray50"
COLOR_TEXT_DARK = "#555555"
COLOR_BLACK = "#000000"

bloqueoStderr = threading.RLock()
sistemaActual = platform.system()

# Fuentes
FUENTE_BASE = "Helvetica Neue" if sistemaActual == "Darwin" else "Segoe UI"
FONT_DESC = (FUENTE_BASE, 8)
FONT_MAIN = (FUENTE_BASE, 10)
FONT_BOLD = (FUENTE_BASE, 11, "bold")
FONT_LABELS = (FUENTE_BASE, 12, "bold")
FONT_BUTTON = (FUENTE_BASE, 16, "bold")
FONT_TITLE = (FUENTE_BASE, 20, "bold")

EXTENSIONES_IMAGEN = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.heic', '.heif', '.webp')
EXTENSIONES_VIDEO = ('.mp4', '.avi', '.mov', '.mkv')
ARCHIVOS_BASURA = {".ds_store", "thumbs.db"}

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
}

iconos = {
    "app" : "iconos/app.ico",
    "play" : "iconos/play.png",
    "pausa" : "iconos/pausa.png",
    "activarAudio" : "iconos/activarAudio.png",
    "desactivarAudio" : "iconos/silenciarAudio.png",
    "pdf" : "iconos/pdf.png",
    "txt" : "iconos/txt.png",
    "excel" : "iconos/excel.png",
    "carpeta" : "iconos/carpetaIcono.png",
    "agregar" : "iconos/agregarIcono.png",
    "herramientas" : "iconos/herramientasIcono.png",
    "deshacer" : "iconos/deshacer.png",
    "eliminar" : "iconos/eliminar.png",
    "anterior" : "iconos/anterior.png",
    "siguiente" : "iconos/siguiente.png",
    "recortar" : "iconos/recortarIcono.png",
    "rotar" : "iconos/rotar.png",
    "guardar" : 'iconos/guardar.png',
    "cerrar" : "iconos/cerrar.png",
    "cambio" : "iconos/cambio.png"
}

def hexAColorWin(colorHex: str) -> int:
    colorHex = colorHex.lstrip("#")
    r = int(colorHex[0:2], 16)
    g = int(colorHex[2:4], 16)
    b = int(colorHex[4:6], 16)
    return (b << 16) | (g << 8) | r

def estilizarVentana(ventana, colorBarra: str = COLOR_BG, colorBorde: str = COLOR_BORDER):
    if platform.system() != "Windows": return

    try:
        ventana.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id())
        if not hwnd:
            hwnd = ventana.winfo_id()

        dWapi = ctypes.windll.dwmapi

        # Activa, modo oscuro en la barra de título (Windows 10 y 11)
        modoOscuro = ctypes.c_int(1)
        dWapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(modoOscuro), ctypes.sizeof(modoOscuro))

        # Personaliza color de barra de título y borde (Windows 11)
        valorBarra = ctypes.c_int(hexAColorWin(colorBarra))
        valorBorde = ctypes.c_int(hexAColorWin(colorBorde))
        dWapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(valorBarra), ctypes.sizeof(valorBarra))
        dWapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(valorBorde), ctypes.sizeof(valorBorde))
    except Exception as error:
        log("Helpers", f"No se pudo estilizar la ventana: {error}")

class MenuDesplegable:
    def __init__(self, ventanaPadre, opciones, fuente = FONT_MAIN):
        self.ventanaPadre = ventanaPadre
        self.opciones = opciones
        self.fuente = fuente
        self.popup = None
        self.idClickGlobal = None

    def mostrar(self, botonOrigen):
        if self.popup and self.popup.winfo_exists():
            self.cerrar()
            return

        self.popup = Toplevel(self.ventanaPadre)
        self.popup.overrideredirect(True)
        self.popup.configure(
            bg = COLOR_CARD,
            highlightbackground = COLOR_BORDER,
            highlightthickness = 3
        )

        contenedor = Frame(self.popup, bg = COLOR_CARD, padx = 4, pady = 4)
        contenedor.pack(fill = "both", expand = True)

        for opcion in self.opciones:
            if opcion is None:
                separador = Frame(contenedor, bg = COLOR_BORDER, height = 1)
                separador.pack(fill = "x", padx = 6, pady = 4)
                continue

            texto, comando = opcion
            item = Label(
                contenedor,
                text = texto,
                bg = COLOR_CARD,
                fg = COLOR_TEXT,
                font = self.fuente,
                anchor = "w",
                padx = 12,
                pady = 6,
                cursor = "hand2"
            )
            item.pack(fill = "x")

            item.bind("<Enter>", lambda _e, lbl = item: lbl.config(bg = COLOR_ACCENT))
            item.bind("<Leave>", lambda _e, lbl = item: lbl.config(bg = COLOR_CARD))
            item.bind("<Button-1>", lambda _e, cmd = comando: self.ejecutar(cmd))

        self.popup.update_idletasks()
        x = botonOrigen.winfo_rootx()
        y = botonOrigen.winfo_rooty() + botonOrigen.winfo_height() + 1
        self.popup.geometry(f"+{x}+{y}")
        self.popup.transient(self.ventanaPadre)
        self.popup.lift()

        self.popup.bind("<Escape>", lambda _e: self.cerrar())
        self.idClickGlobal = self.ventanaPadre.bind("<Button-1>", self.verificarClickExterno, add = "+")

    def ejecutar(self, comando):
        self.cerrar()
        if comando: comando()

    def verificarClickExterno(self, evento):
        if not self.popup or not self.popup.winfo_exists(): return

        x1 = self.popup.winfo_rootx()
        y1 = self.popup.winfo_rooty()
        x2 = x1 + self.popup.winfo_width()
        y2 = y1 + self.popup.winfo_height()

        if not (x1 <= evento.x_root <= x2 and y1 <= evento.y_root <= y2):
            self.cerrar()

    def cerrar(self):
        if self.idClickGlobal:
            try:
                self.ventanaPadre.unbind("<Button-1>", self.idClickGlobal)
            except Exception as error:
                log("Helpers", f"No se pudo cerrar la ventana: {error}")
                pass
            self.idClickGlobal = None

        if self.popup and self.popup.winfo_exists():
            self.popup.destroy()
        self.popup = None

def obtenerDireccionScroll(evento):
    if evento.num == 4:
        return -1
    if evento.num == 5:
        return 1
    if evento.delta == 0:
        return 0
    if platform.system() == "Darwin":
        return -1 if evento.delta > 0 else 1
    return int(-1 * (evento.delta / 120))

def obtenerRutaRecurso(rutaRelativa: str) -> str:
    rutaBase = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(rutaBase, rutaRelativa)

def configurarIconoGlobal(ventana, rutaIcono: str):
    if platform.system() == "Windows":
        try:
            versionApp = obtenerVersionApp()
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                f"organizador.archivos.app.{versionApp}"
            )
        except Exception as error:
            log("Helpers", f"No se pudo estilizar la ventana: {error}")

    rutaResuelta = rutaIcono if os.path.isabs(rutaIcono) else obtenerRutaRecurso(rutaIcono)

    if not os.path.exists(rutaResuelta):
        log("Helpers", f"No se encontró el icono en: {rutaResuelta}")
        return None

    try:
        with Image.open(rutaResuelta) as imagenIcono:
            iconoTk = ImageTk.PhotoImage(imagenIcono.copy())

        # Aplica el icono a la ventana principal y a todos los Toplevel y popups
        ventana.iconphoto(True, iconoTk)
        return iconoTk
    except Exception as error:
        log("Helpers", f"No se pudo cargar el icono: {error}")
        return None

def obtenerVersionApp() -> str:
    rutaVersion = obtenerRutaRecurso("version.txt")
    try:
        with open(rutaVersion, "r", encoding = "utf-8") as archivo:
            return archivo.read().strip()
    except Exception as error:
        log("Helpers", f"No se pudo cargar el version: {error}")
        return "0.0.0"

def obtenerRutaLog() -> str:
    rutaBase = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    rutaCarpeta = os.path.join(rutaBase, "OrganizadorArchivos")
    os.makedirs(rutaCarpeta, exist_ok = True)
    return os.path.join(rutaCarpeta, "app.log")

def configurarLogger() -> logging.Logger:
    logger = logging.getLogger("OrganizadorArchivos")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formato = logging.Formatter(
        "%(asctime)s | %(message)s",
        datefmt = "%Y-%m-%d %H:%M:%S"
    )

    # Limita el archivo a 2 MB y conserva 1 respaldo anterior
    manejadorArchivo = RotatingFileHandler(
        obtenerRutaLog(),
        maxBytes = 2 * 1024 * 1024,
        backupCount = 1,
        encoding = "utf-8"
    )
    manejadorArchivo.setFormatter(formato)
    logger.addHandler(manejadorArchivo)
    return logger

loggerApp = configurarLogger()

def instalarCapturaErrores():
    def capturarExcepcion(tipo, valor, traza):
        loggerApp.error("Error no controlado", exc_info = (tipo, valor, traza))

    def capturarExcepcionHilo(args):
        loggerApp.error(
            f"Error en hilo {args.thread.name}",
            exc_info = (args.exc_type, args.exc_value, args.exc_traceback)
        )

    sys.excepthook = capturarExcepcion
    threading.excepthook = capturarExcepcionHilo

def log(origen: str, mensaje: str):
    linea = f"[{origen}] {mensaje}"
    loggerApp.info(linea)

    # Solo imprime en consola si existe (modo desarrollo)
    if sys.stdout is not None:
        print(linea)

@contextmanager
def silenciarSalidaC():
    if sys.stderr is None or sys.stdout is None:
        yield
        return

    try:
        fdSalida = sys.stdout.fileno()
        fdError = sys.stderr.fileno()
        copiaSalida = os.dup(fdSalida)
        copiaError = os.dup(fdError)
    except Exception as error:
        log("Helpers", f"Error al silenciar salida: {error}")
        yield
        return

    try:
        with open(os.devnull, "w") as nulo:
            os.dup2(nulo.fileno(), fdSalida)
            os.dup2(nulo.fileno(), fdError)
            yield
    finally:
        os.dup2(copiaSalida, fdSalida)
        os.dup2(copiaError, fdError)
        os.close(copiaSalida)
        os.close(copiaError)


def limpiarBasuraSistema(rutaCarpeta: str, recursivo: bool = True) -> int:
    eliminados = 0

    def esBasura(nombreArchivo: str) -> bool:
        nombreLower = nombreArchivo.lower()
        return nombreArchivo.startswith("._") or nombreLower in ARCHIVOS_BASURA

    if recursivo:
        for raiz, _, archivos in os.walk(rutaCarpeta):
            for nombre in archivos:
                if esBasura(nombre):
                    rutaCompleta = os.path.join(raiz, nombre)
                    try:
                        os.remove(rutaCompleta)
                        eliminados += 1
                    except Exception as error:
                        log("Helpers", f"No se pudo eliminar {rutaCompleta}: {error}")
    else:
        for nombre in os.listdir(rutaCarpeta):
            rutaCompleta = os.path.join(rutaCarpeta, nombre)
            if os.path.isfile(rutaCompleta) and esBasura(nombre):
                try:
                    os.remove(rutaCompleta)
                    eliminados += 1
                except Exception as error:
                    log("Helpers", f"No se pudo eliminar {rutaCompleta}: {error}")

    if eliminados > 0:
        log("Helpers", f"Archivos temporales de sistema eliminados: {eliminados}")

    return eliminados

def centrarVentana(ventana, ancho = None, alto = None, tamanoMinimo = False):
    ventana.update_idletasks()

    anchoFinal = ancho if ancho is not None else max(ventana.winfo_width(), ventana.winfo_reqwidth())
    altoFinal = alto if alto is not None else max(ventana.winfo_height(), ventana.winfo_reqheight())

    posX = max(0, (ventana.winfo_screenwidth() - anchoFinal) // 2)
    posY = max(0, (ventana.winfo_screenheight() - altoFinal) // 2)

    if ancho is not None and alto is not None:
        ventana.geometry(f"{anchoFinal}x{altoFinal}+{posX}+{posY}")
    else:
        ventana.geometry(f"+{posX}+{posY}")

    if tamanoMinimo:
        ventana.minsize(anchoFinal, altoFinal)

def moverArchivoSeguro(origen: str, destino: str, reintentos: int = 8, espera: float = 0.35):
    ultimoError = None

    for _ in range(reintentos):
        try:
            shutil.move(origen, destino)
            return True
        except PermissionError as error:
            ultimoError = error
            log("Helpers", str(ultimoError))
            gc.collect()
            time.sleep(espera)

    if os.path.exists(origen) and os.path.exists(destino):
        try:
            os.remove(destino)
        except OSError as error:
            log("Helpers", str(error))
            pass

    raise ultimoError

def cargarIcono(ruta: str, tamano: tuple[int, int] = (16, 16)) -> ImageTk.PhotoImage | None:
    if not ruta: return None

    rutaResuelta = ruta if os.path.isabs(ruta) else obtenerRutaRecurso(ruta)

    if not os.path.exists(rutaResuelta):
        log("Helpers", f"No se encontró el icono en: {rutaResuelta}")
        return None

    try:
        with Image.open(rutaResuelta) as imagen:
            imagenRedim = imagen.resize(tamano, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(imagenRedim)
    except Exception as error:
        log("Helpers", f"Error al cargar icono: {error}")
        return None

def normalizarTexto(texto):
    return " ".join(texto.lower().replace("_", " ").replace("-", " ").split())

def registrarAtajo(contenedor, teclas, accion, ignorarInputs = True):
    parametros = inspect.signature(accion).parameters.values()
    requiereEvento = any(
        p.default is inspect.Parameter.empty and p.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.VAR_POSITIONAL
        )
        for p in parametros
    )

    def manejador(evento = None):
        if ignorarInputs and evento and evento.widget.winfo_class() in ('Entry', 'TEntry', 'Text'): return
        if requiereEvento: accion(evento)
        else: accion()

    listaTeclas = (teclas,) if isinstance(teclas, str) else teclas
    for tecla in listaTeclas:
        contenedor.bind(tecla, manejador)

def quitarFocoBusqueda(evento):
    ventanaActiva = evento.widget.winfo_toplevel()
    ventanaActiva.focus_set()

class ScrollAuto(ttk.Scrollbar):
    def __init__(self, contenedor = None, orient = "vertical", widgetHermano = None, **kwargs):
        super().__init__(contenedor, orient = orient, **kwargs)
        self.orientacion = orient
        self.widgetHermano = widgetHermano

    def set(self, first, last):
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.pack_forget()
        elif not self.winfo_ismapped():
            if self.orientacion == "horizontal":
                self.pack(side = "bottom", fill = "x", pady = (2, 0))
            else:
                if self.widgetHermano:
                    self.pack(side = "right", fill = "y", before = self.widgetHermano)
                else:
                    self.pack(side = "right", fill = "y")
        super().set(first, last)


class BotonModerno(Button):
    def __init__(self, master = None, colorBase = COLOR_BTN_INACTIVE, **kwargs):
        super().__init__(master, **kwargs)
        self.colorBase: str = colorBase
        self.image = None  # Declara el atributo oficialmente para PyCharm

def ajusteBrilloColor(colorHex, factor):
    try:
        r, g, b = int(colorHex[1:3], 16), int(colorHex[3:5], 16), int(colorHex[5:7], 16)
        r = min(255, int(r * factor))
        g = min(255, int(g * factor))
        b = min(255, int(b * factor))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception as e:
        log("Helpers", f"Error ajustando color {colorHex}: {e}")
        return colorHex

def actualizarTextoBoton(boton, texto, fuenteBase = FONT_BUTTON, tamanoMin = 7, anchoFallback = 220):
    boton.update_idletasks()
    anchoDisponible = boton.winfo_width() - 24
    if anchoDisponible <= 20: anchoDisponible = anchoFallback

    familia: str = str(fuenteBase[0])
    tamanoActual: int = int(fuenteBase[1])
    estilo: Literal['normal', 'bold'] = fuenteBase[2] if len(fuenteBase) > 2 else "normal"

    fuenteMedida = tkFont.Font(family = familia, size = tamanoActual, weight = estilo)

    while fuenteMedida.measure(texto) > anchoDisponible and tamanoActual > tamanoMin:
        tamanoActual -= 1
        fuenteMedida.configure(size = tamanoActual)

    boton.config(text = texto, font = (familia, tamanoActual, estilo))

def crearBoton(
    contenedorPadre, # Contenedor Principal
    texto = '',
    comando = None,
    colorFondo = COLOR_BTN_INACTIVE,
    colorTexto = COLOR_TEXT,
    fuente = FONT_LABELS,
    rutaImagen = None,
    tamanoImagen = (24, 24),
    relleno = (20, 12),
    expandir = True,
    posicionImagen: Literal['top', 'left', 'center', 'right', 'bottom', 'none'] = 'left',
    cursor = 'hand2',
    estado: Literal['normal', 'active', 'disabled'] = 'normal',  # Permite iniciarlo en "disabled"
    empaquetar = True,  # Posicionarlo manual
) -> BotonModerno:
    boton = BotonModerno(contenedorPadre, text = texto, command = comando, bg = colorFondo, fg = colorTexto, font = fuente, bd = 0, padx = relleno[0], pady = relleno[1], cursor = cursor, state = estado, activebackground = colorFondo, activeforeground = colorTexto, colorBase = colorFondo)
    foto = cargarIcono(rutaImagen, tamanoImagen) if rutaImagen else None
    if foto:
        boton.config(image = foto, compound = posicionImagen if texto else 'center')
        boton.image = foto

    if empaquetar:
        if expandir:
            boton.pack(fill = 'x', padx = 15, pady = 5)
        else:
            boton.pack(side = 'left', padx = 5, pady = 5)

    # Solo aplica el efecto hover si el botón está habilitado
    boton.bind(
        '<Enter>',
        lambda _evento: boton.config(
            bg = ajusteBrilloColor(boton.colorBase, 1.2)
        )
        if boton['state'] == 'normal'
        else None,
    )
    boton.bind(
        '<Leave>',
        lambda _evento: boton.config(bg = boton.colorBase)
        if boton['state'] == 'normal'
        else None,
    )

    return boton

def crearBarraBusqueda(contenedorPadre, alCambiar, textoPlaceholder = "Buscar...", colorFondoMarco = COLOR_SIDEBAR, margenX = 15, margenY = (0, 10)):
    marcoFiltro = Frame(contenedorPadre, bg = colorFondoMarco)
    marcoFiltro.pack(fill = "x", padx = margenX, pady = margenY)

    contenedorEntrada = Frame(marcoFiltro, bg = COLOR_SURFACE)
    contenedorEntrada.pack(side = "left", fill = "x", expand = True, padx = (0, 6))

    variableTexto = StringVar()
    entrada = Entry(
        contenedorEntrada,
        textvariable = variableTexto,
        bg = COLOR_SURFACE,
        fg = COLOR_TEXT_MUTED,
        font = FONT_MAIN,
        bd = 0,
        insertbackground = COLOR_TEXT,
        relief = "flat"
    )
    entrada.pack(fill = "x", expand = True, padx = 10, ipady = 5)
    entrada.insert(0, textoPlaceholder)

    def alEntrar(_event):
        if entrada.get() == textoPlaceholder:
            entrada.delete(0, END)
            entrada.config(fg = COLOR_TEXT)

    def alSalir(_event):
        if entrada.get() == "":
            entrada.insert(0, textoPlaceholder)
            entrada.config(fg = COLOR_TEXT_MUTED)

    def limpiar():
        entrada.delete(0, END)
        entrada.config(fg = COLOR_TEXT)
        entrada.focus()

    def notificarCambio(*_args):
        texto = variableTexto.get().lower().strip()
        if texto == textoPlaceholder.lower():
            texto = ""
        alCambiar(texto)

    entrada.bind("<FocusIn>", alEntrar)
    entrada.bind("<FocusOut>", alSalir)
    variableTexto.trace_add("write", notificarCambio)

    btnLimpiar = crearBoton(
        contenedorPadre = marcoFiltro,
        comando = limpiar,
        colorFondo = colorFondoMarco,
        rutaImagen = iconos["cerrar"],
        expandir = True,
        empaquetar = False
    )
    btnLimpiar.pack(side = "right")
    btnLimpiar.bind("<Enter>", lambda _e: btnLimpiar.config(fg = COLOR_TEXT))
    btnLimpiar.bind("<Leave>", lambda _e: btnLimpiar.config(fg = COLOR_TEXT_MUTED))

    return entrada

def mostrarDialogo(ventanaPadre, titulo, mensaje, tipo = "info"):
    resultado = {"valor": False}

    coloresTipo = {
        "info": COLOR_ACCENT,
        "pregunta": COLOR_ACCENT,
        "advertencia": COLOR_WARNING,
        "error": COLOR_DANGER
    }
    colorAcento = coloresTipo.get(tipo, COLOR_ACCENT)

    while ventanaPadre is not None and not ventanaPadre.winfo_exists():
        ventanaPadre = getattr(ventanaPadre, "master", None)

    dialogo = Toplevel(ventanaPadre)
    dialogo.title(titulo)
    dialogo.configure(bg = COLOR_BG)
    dialogo.resizable(False, False)
    if ventanaPadre is not None: dialogo.transient(ventanaPadre)
    dialogo.grab_set()
    dialogo.focus_force()

    # Barra superior de acento según el tipo de mensaje
    Frame(dialogo, bg = colorAcento, height = 3).pack(fill = "x", side = "top")

    contenedor = Frame(dialogo, bg = COLOR_BG, padx = 24, pady = 20)
    contenedor.pack(fill = "both", expand = True)

    Label(
        contenedor,
        text = titulo,
        bg = COLOR_BG,
        fg = COLOR_TEXT,
        font = FONT_TITLE,
        anchor = "w"
    ).pack(fill = "x", pady = (0, 8))

    textoMensaje = Text(
        contenedor,
        width = 50,
        height = 1,
        bg = COLOR_BG,
        fg = COLOR_TEXT_MUTED,
        font = FONT_MAIN,
        wrap = "word",
        bd = 0,
        highlightthickness = 0,
        relief = "flat",
        cursor = "arrow",
        pady = 4,
        spacing3 = 2
    )
    textoMensaje.tag_configure("negrita", font = FONT_BOLD, foreground = COLOR_TEXT)

    partesMensaje = re.split(r"(\*\*.*?\*\*)", mensaje)
    for parte in partesMensaje:
        if parte.startswith("**") and parte.endswith("**"):
            textoMensaje.insert("end", parte[2:-2], "negrita")
        else:
            textoMensaje.insert("end", parte)

    textoPlano = mensaje.replace("**", "")
    lineasCalculadas = sum(
        max(1, math.ceil(len(linea) / 48))
        for linea in textoPlano.split("\n")
    )

    textoMensaje.config(height = lineasCalculadas, state = "disabled")
    textoMensaje.pack(fill = "x", pady = (0, 20))

    pie = Frame(contenedor, bg = COLOR_BG)
    pie.pack(fill = "x")

    def confirmar(_evento = None):
        resultado["valor"] = True
        dialogo.destroy()

    def cancelar(_evento = None):
        resultado["valor"] = False
        dialogo.destroy()

    if tipo == "pregunta":
        crearBoton(
            contenedorPadre = pie,
            texto = "Estoy de acuerdo",
            comando = confirmar,
            colorFondo = colorAcento,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BOLD,
            relleno = (22, 8),
            empaquetar = False
        ).pack(side = "right")

        crearBoton(
            contenedorPadre = pie,
            texto = "Cancelar",
            comando = cancelar,
            colorFondo = COLOR_BTN_SEC,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BOLD,
            relleno = (22, 8),
            empaquetar = False
        ).pack(side = "right", padx = (0, 10))
    else:
        crearBoton(
            contenedorPadre = pie,
            texto = "Entendido",
            comando = confirmar,
            colorFondo = colorAcento,
            colorTexto = COLOR_TEXT,
            fuente = FONT_BOLD,
            relleno = (22, 8),
            empaquetar = False
        ).pack(side = "right")

    dialogo.bind("<Return>", confirmar)
    dialogo.bind("<Escape>", cancelar)
    dialogo.protocol("WM_DELETE_WINDOW", cancelar)

    centrarVentana(dialogo)
    estilizarVentana(dialogo, COLOR_BG, COLOR_BORDER)

    if ventanaPadre is not None: ventanaPadre.wait_window(dialogo)
    else: dialogo.wait_window()

    return resultado["valor"]
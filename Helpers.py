import inspect
import os
import shutil
import threading
import time
from contextlib import contextmanager
from PIL import Image, ImageTk
from tkinter import Button, END, Entry, Frame, StringVar, ttk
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

# Fuentes
FONT_DESC = ("Segoe UI", 8)
FONT_MAIN = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 11, "bold")
FONT_LABELS = ("Segoe UI", 12, "bold")
FONT_BUTTON = ("Segoe UI", 16, "bold")
FONT_TITLE = ("Segoe UI", 20, "bold")

EXTENSIONES_IMAGEN = ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.heic', '.heif', '.webp')
EXTENSIONES_VIDEO = ('.mp4', '.avi', '.mov', '.mkv')
ARCHIVOS_BASURA = {".ds_store", "thumbs.db"}

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
}

bloqueoStderr = threading.RLock()

def log(fuenteLog: str, mensaje: str):
    try:
        print(f"{fuenteLog} - {mensaje}")
    except Exception as e:
        print(f"{fuenteLog} - Error en el log {e}")

@contextmanager
def silenciarSalidaC():
    with bloqueoStderr:
        stderrOriginal = os.dup(2)
        try:
            with open(os.devnull, "w") as nulo:
                os.dup2(nulo.fileno(), 2)
                yield
        finally:
            os.dup2(stderrOriginal, 2)
            os.close(stderrOriginal)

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

def moverArchivoSeguro(origen: str, destino: str, reintentos: int = 8, espera: float = 0.35):
    ultimoError = None
    for _ in range(reintentos):
        try:
            shutil.move(origen, destino)
            return True
        except PermissionError as error:
            ultimoError = error
            time.sleep(espera)
    raise ultimoError

def cargarIcono(ruta: str, tamano: tuple[int, int] = (16, 16)) -> ImageTk.PhotoImage | None:
    if os.path.exists(ruta):
        try:
            with Image.open(ruta) as img:
                imagen = img.resize(tamano, Image.Resampling.LANCZOS)
                return ImageTk.PhotoImage(imagen)
        except Exception as e:
            log("Helpers", f"Error cargando icono {ruta}: {e}")
    return None

def normalizarTexto(texto):
    return " ".join(texto.lower().replace("_", " ").replace("-", " ").split())

def registrarAtajo(contenedor, teclas, accion):
    def manejador(evento = None):
        parametros = inspect.signature(accion).parameters
        if evento and evento.widget.winfo_class() in ('Entry', 'TEntry', 'Text'):
            return
        if parametros: accion(evento)
        else: accion()

    listaTeclas = (teclas,) if isinstance(teclas, str) else teclas
    for tecla in listaTeclas:
        contenedor.bind(tecla, manejador)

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
        rutaImagen = "iconos/cerrar.png",
        expandir = True,
        empaquetar = False
    )
    btnLimpiar.pack(side = "right")
    btnLimpiar.bind("<Enter>", lambda _e: btnLimpiar.config(fg = COLOR_TEXT))
    btnLimpiar.bind("<Leave>", lambda _e: btnLimpiar.config(fg = COLOR_TEXT_MUTED))

    return entrada
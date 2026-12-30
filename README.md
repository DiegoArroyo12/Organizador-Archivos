# Organizador de Archivos

Aplicación de escritorio desarrollada en Python y Tkinter para visualizar, clasificar, editar y limpiar colecciones de imágenes y videos de forma ágil, integrando reconocimiento facial con IA y herramientas de mantenimiento de carpetas.

![Pantalla Principal](capturas/principal.png)

---

## Características Principales

* **Clasificación por Rostros (IA):** Detecta y reconoce rostros en imágenes y videos mediante DeepFace (`ArcFace` y detector `retinaface`), sugiriendo la carpeta destino con porcentaje de confianza.
* **Caché y Reentrenamiento:** Guarda los embeddings en caché local para arranques rápidos y permite reentrenar carpetas específicas seleccionando manualmente imágenes de referencia desde la vista previa.
* **Clasificación por Fechas:** Modo alternativo para organizar archivos cronológicamente, intercambiable con un atajo de teclado.
* **Visor Multimedia Integrado:** Reproducción directa de imágenes (incluyendo `.heic` de iPhone), animaciones (`.gif`, `.webp`), videos con audio sincronizado y vista identificadora para documentos (`.pdf`, `.xlsx`, `.csv`, etc.).
* **Editor de Imágenes y Videos:** Permite recortar y aplicar cambios directamente sobre el archivo actual sin salir de la aplicación.
* **Herramientas Avanzadas (Limpieza y Renombrado):** Elimina archivos 100% duplicados mediante comparación por hash y renombra secuencialmente los archivos con el nombre de su carpeta (en la carpeta origen, en una o varias subcarpetas seleccionadas, o de forma masiva).
* **Historial de Movimientos:** Permite deshacer movimientos recientes de forma segura.
* **Interfaz Oscura Multiplataforma:** Compatible con Windows y macOS, con barra de menú, diálogos personalizados, barra de búsqueda rápida y manejo automático de archivos sincronizados en la nube (iCloud Drive).

---

## Requisitos e Instalación

Requiere **Python 3.10** o superior.

1. Clona el repositorio:
```bash
git clone [https://github.com/DiegoArroyo12/Organizador-Archivos](https://github.com/DiegoArroyo12/Organizador-Archivos)
cd Organizador-Archivos
```

2. Crea y activa un entorno virtual (recomendado):
```bash
python -m venv venv

# Windows:
venv\Scripts\activate

# macOS / Linux:
source venv/bin/activate
```

3. Instala las dependencias:
```bash
pip install deepface tf-keras opencv-python pillow pillow-heif pygame moviepy numpy
```

4. Ejecuta la aplicación:
```bash
python OrganizadorArchivos.py
```

> **Nota de primer inicio:** La primera vez que se active el reconocimiento facial, DeepFace descargará automáticamente los pesos de los modelos (`ArcFace` y `retinaface`). Este paso requiere conexión a internet y solo ocurre una vez.

---

## Uso Básico

1. Desde el menú **Archivo** (o con `Ctrl/Cmd + O` y `Ctrl/Cmd + D`), selecciona la **Carpeta Origen** (archivos por ordenar) y la **Carpeta Destino** (donde residen tus subcarpetas clasificadas).
2. Al activar el modo **Rostros**, el motor de IA escaneará hasta 5 referencias por subcarpeta y generará un archivo de caché para evitar recalcular en futuras sesiones.
3. Navega entre tus archivos, acepta la sugerencia de la IA o elige manualmente la carpeta destino.
4. Haz clic derecho sobre una carpeta destino (o sobre la tarjeta de IA) para abrir su **Vista Previa** y actualizar sus referencias faciales si es necesario.
5. Abre **Herramientas Avanzadas** (`Ctrl/Cmd + H`) cuando necesites eliminar duplicados exactos y renombrar secuencialmente una, varias o todas las carpetas.

---

## Atajos de Teclado

*(En macOS, sustituye `Ctrl` por `Cmd`)*

| Atajo | Acción |
|:----:| :--- |
| `Escape` | Cancelar edición o cerrar ventana |
| `Enter` | Aplicar cambios o confirmar diálogo |
| `Espacio` | Reproducir o pausar video |
| `Suprimir` | Eliminar archivo actual |
| `Izq` / `Der` | Cambiar entre archivos |
| `I` | Aceptar sugerencia de IA |
| `R` | Abrir editor de imagen o video |
| `M` | Activar o desactivar audio |
| `Ctrl + O` | Seleccionar carpeta de origen |
| `Ctrl + D` | Seleccionar carpeta de destino |
| `Ctrl + M` | Alternar modo de clasificación (Rostros / Fechas) |
| `Ctrl + N` | Crear nueva carpeta |
| `Ctrl + H` | Abrir menú de herramientas avanzadas |
| `Ctrl + Z` | Deshacer último movimiento |
| `Ctrl + B` | Enfocar barra de búsqueda |
| `Clic derecho` en IA o carpeta | Abrir vista previa de la carpeta |

![Menú de Atajos](capturas/atajos.png)

---

## Ajustes de Reconocimiento Facial

Los parámetros del motor de IA se encuentran en `LogicaFacial.py` dentro de la clase `Rostros`:

* `self.nombreModelo = "ArcFace"`: Modelo de embeddings faciales (puede cambiarse por otras opciones de DeepFace como `VGG-Face` o `Facenet`).
* `self.detector = "retinaface"`: Backend encargado de detectar los rostros.
* `self.umbral = 0.65`: Distancia coseno máxima para aceptar una coincidencia. Baja este valor (ej. `0.50`) para hacerlo más estricto o súbelo (ej. `0.75`) para hacerlo más permisivo.
* `self.umbralConfianza = 0.85`: Confianza mínima requerida al aprender nuevas imágenes de referencia.
* `self.limiteReferencias = 5`: Cantidad máxima de embeddings almacenados por carpeta.

---

## Consideraciones sobre Limpieza y Duplicados

* **Eliminación permanente:** La herramienta de limpieza por hash elimina los archivos duplicados de forma definitiva del disco.
* **Definición de duplicado:** El cálculo por hash solo detecta copias 100% idénticas a nivel de bytes. No detectará como duplicados:
  * El mismo video en formatos distintos (ej. `.mov` vs. `.mp4`).
  * El mismo archivo con distinta resolución o compresión (ej. 1080p vs. 4K).
  * Videos recortados o con diferencias mínimas de duración.
* **Rendimiento:** Calcular hashes en carpetas con varios gigabytes de video puede tomar algunos minutos; el avance se muestra en tiempo real en la barra inferior de Herramientas Avanzadas.

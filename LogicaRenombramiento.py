import os
import hashlib
import stat
from Helpers import log, limpiarBasuraSistema

archivoFuente = "LogicaRenombramiento"

def hashArchivo(rutaArchivo):
    hashMd5 = hashlib.md5()
    try:
        with open(rutaArchivo, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""): hashMd5.update(chunk)
        return hashMd5.hexdigest()
    except Exception as e:
        log(archivoFuente, f"Error en hashArchivo: {e}")
        return None

def esOculto(rutaArchivo: str) -> bool:
    try:
        if os.path.basename(rutaArchivo).startswith('.'): return True
        atributos = os.stat(rutaArchivo).st_file_attributes
        if atributos & stat.FILE_ATTRIBUTE_HIDDEN: return True
    except Exception as e:
        log(archivoFuente, f"Error en esOculto: {e}")
    return False

class Renombramiento:
    def __init__(self, progresoLlamada = None):
        self.progresoLlamada = progresoLlamada

    def procesarCarpeta(self, rutaCarpeta):
        if not os.path.exists(rutaCarpeta):
            log(archivoFuente, f"Error: Carpeta no existe {rutaCarpeta}")
            return

        # Limpiar carpeta de temporales y archivos basura
        eliminadosBasura = limpiarBasuraSistema(rutaCarpeta, recursivo = True)

        # Obtener lista total de archivos para la barra
        archivos = [
            os.path.join(rutaCarpeta, f) for f in os.listdir(rutaCarpeta)
            if os.path.isfile(os.path.join(rutaCarpeta, f)) and not esOculto(os.path.join(rutaCarpeta, f))
        ]

        filasTotales = len(archivos)
        
        if filasTotales == 0:
            if self.progresoLlamada: self.progresoLlamada(100, 100)
            return

        log(archivoFuente, f"Procesando: {os.path.basename(rutaCarpeta)}")
        
        # ELIMINAR DUPLICADOS (Hashing)
        archivosOrdenados = sorted(archivos)
        hashes = {}
        eliminados = 0
        
        for i, rutaArchivo in enumerate(archivosOrdenados):
            # Actualizar barra (Primera mitad del proceso: 0-50%)
            if self.progresoLlamada: self.progresoLlamada(i, filasTotales * 2, f"Analizando: {os.path.basename(rutaArchivo)}")

            filaHash = hashArchivo(rutaArchivo)
            if not filaHash: continue
            
            if filaHash in hashes:
                try:
                    os.remove(rutaArchivo)
                    eliminados += 1
                    log(archivoFuente, f"Eliminado duplicado: {os.path.basename(rutaArchivo)}")
                except Exception as e:
                    log(archivoFuente, f"Error borrando: {e}")
            else:
                hashes[filaHash] = rutaArchivo

        # RENOMBRAR (Secuencial)
        restantes: list[str] = sorted([f for f in os.listdir(rutaCarpeta) if os.path.isfile(os.path.join(rutaCarpeta, f)) and not esOculto(os.path.join(rutaCarpeta, f))])
        
        nombreBase = os.path.basename(rutaCarpeta)
        listaTemporal = []
        
        # Renombrado temporal
        for i, filename in enumerate(restantes):
            # Barra (50-75%)
            if self.progresoLlamada:
                pasoActual = filasTotales + (i / 2) # Cálculo aproximado
                self.progresoLlamada(pasoActual, filasTotales * 2, "Renombrando (Temp)...")

            _, ext = os.path.splitext(filename)
            rutaAnterior = os.path.join(rutaCarpeta, filename)
            rutaTemporal = os.path.join(rutaCarpeta, f"__temp_{i}{ext}")
            try:
                os.rename(rutaAnterior, rutaTemporal)
                listaTemporal.append(rutaTemporal)
            except Exception as error:
                log(archivoFuente, f"Error renombrando: {error}")
                pass

        # Renombrado final
        renombrados = 0
        for i, rutaTemporal in enumerate(listaTemporal):
            # Barra (75-100%)
            if self.progresoLlamada:
                pasoActual = filasTotales + (len(restantes)/2) + (i / 2)
                self.progresoLlamada(pasoActual, filasTotales * 2, f"Finalizando: {i+1}/{len(listaTemporal)}")

            _, ext = os.path.splitext(rutaTemporal)
            contador = "" if i == 0 else str(i)
            nuevoNombre = f"{nombreBase}{contador}{ext}"
            nuevaRuta = os.path.join(rutaCarpeta, nuevoNombre)
            try:
                os.rename(rutaTemporal, nuevaRuta)
                renombrados += 1
            except Exception as error:
                log(archivoFuente, f"Error renombrando: {error}")
                pass

        mensajeFinal = f"Proceso Completado. Duplicados: {eliminados}, Renombrados: {renombrados}, Archivos Basura: {eliminadosBasura}"
            
        log(archivoFuente, mensajeFinal)
        
        # Forzar 100%
        if self.progresoLlamada: self.progresoLlamada(100, 100, mensajeFinal)
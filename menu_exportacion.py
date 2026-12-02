"""Menú de consola para descargar el horario generado en PDF o PNG.

Solo interactúa con la persona usuaria: los formatos disponibles y la
validación de que exista un horario los entrega el servicio, de modo que un
formato nuevo aparece aquí sin modificar este archivo.
"""
from pathlib import Path

from menu_aulas import leer_booleano
from servicios.datos_horario import HorarioNoGenerado
from servicios.exportacion_horarios import ServicioExportacion, nombre_archivo_por_defecto, resolver_destino


def _exportar(servicio: ServicioExportacion, exportador, leer_texto):
    try:
        horario = servicio.verificar_horario()
    except HorarioNoGenerado as error:
        print(f"No se puede exportar: {error}")
        return

    sugerido = nombre_archivo_por_defecto(horario, exportador.extension)
    print(f"\nExportar horario a {exportador.nombre} ({horario.total_bloques} bloques, "
          f"{len(horario.paralelos)} paralelo(s)).")
    print("Indica la carpeta o el archivo de destino.")
    texto = leer_texto(f"Destino (Enter = {Path.cwd() / sugerido}): ")
    destino = resolver_destino(texto, sugerido, exportador.extension)

    if destino.exists() and not leer_booleano(f"{destino} ya existe. ¿Reemplazarlo?"):
        print("Exportación cancelada: no se modificó ningún archivo.")
        return

    ruta = servicio.exportar(exportador.nombre, destino)
    print(f"Horario exportado correctamente: {ruta}")


def menu_exportacion(servicio: ServicioExportacion, leer_entero, leer_texto=None):
    leer_texto = leer_texto or input
    while True:
        formatos = servicio.formatos()
        print("\n--- Exportar horarios ---")
        for numero, exportador in enumerate(formatos, start=1):
            print(f"{numero}. Descargar horario en {exportador.nombre}")
        print("0. Volver")

        opcion = leer_entero("Selecciona una opción: ", minimo=0)

        try:
            if opcion == 0:
                return
            if opcion > len(formatos):
                print("Opción no válida.")
                continue
            _exportar(servicio, formatos[opcion - 1], leer_texto)
        except (ValueError, OSError, ImportError) as error:
            print(f"No se pudo exportar el horario: {error}")

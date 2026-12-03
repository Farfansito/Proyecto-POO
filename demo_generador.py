"""Demostración reproducible del generador automático de horarios.

Uso (desde la raíz del repositorio):

    py demo_generador.py            # escenario base: paralelos A y B matutinos
    py demo_generador.py --conflicto  # caso sin solución: muestra el diagnóstico

Pasos que ejecuta: genera una propuesta, la muestra, la acepta, la guarda en
JSON, la vuelve a cargar y exporta el horario a PDF y PNG en una carpeta
temporal. No toca datos/schos.json.
"""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from datos.escenario_generador_demo import crear_escenario_generador
from persistencia import AlmacenJSON
from servicios.datos_horario import ConstructorHorarioExportable
from servicios.exportacion_horarios import ServicioExportacion
from servicios.exportadores import exportadores_por_defecto
from servicios.gestor_horarios import GestorHorarios
from servicios.servicio_generacion import ServicioGeneracion


class _Proveedor:
    def __init__(self, periodo):
        self._periodo = periodo

    def obtener(self):
        return ConstructorHorarioExportable(self._periodo).construir()


def _mostrar(propuesta) -> None:
    for bloque in propuesta.bloques:
        print(f"  Paralelo {bloque.codigo_paralelo} | {bloque.dia:<9} "
              f"{bloque.hora_inicio:%H:%M}-{bloque.hora_fin:%H:%M} | "
              f"{bloque.codigo_asignatura} ({bloque.tipo_sesion}) | "
              f"docente {bloque.id_docente} | aula {bloque.codigo_aula}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Demostración del generador de horarios de SCHOS.")
    parser.add_argument("--conflicto", action="store_true",
                        help="quita la disponibilidad de la Dra. Mora para mostrar un fallo seguro")
    argumentos = parser.parse_args()

    escenario = crear_escenario_generador()
    if argumentos.conflicto:
        escenario.docentes[1]._disponibilidades.clear()
    sistema = escenario.sistema
    servicio = ServicioGeneracion(sistema, escenario.candidatos_docente)

    print("1) Generando propuesta...")
    resultado = servicio.generar()
    print(f"   {resultado.motivo}")
    if not resultado.exito:
        paralelos = sum(len(p.asignaciones) for p in escenario.periodo.paralelos)
        print(f"   Asignaciones en el sistema: {paralelos} (la planificación no cambió).")
        return
    _mostrar(resultado.propuesta)
    print(f"   Asignaciones antes de aceptar: {sum(len(p.asignaciones) for p in escenario.periodo.paralelos)}")

    print("\n2) Aceptando la propuesta...")
    servicio.aceptar()
    gestor = GestorHorarios(escenario.periodo, sistema.aulas)
    problemas = gestor.validar_planificacion()
    print(f"   Validación de la planificación: {'sin problemas' if not problemas else problemas}")

    with tempfile.TemporaryDirectory() as carpeta:
        carpeta = Path(carpeta)
        print("\n3) Guardando y recuperando el JSON...")
        almacen = AlmacenJSON(carpeta / "schos.json")
        almacen.guardar(sistema)
        recuperado = almacen.cargar()
        bloques = ConstructorHorarioExportable(recuperado.periodo).construir().total_bloques
        print(f"   Bloques recuperados: {bloques}")

        print("\n4) Exportando...")
        exportacion = ServicioExportacion(_Proveedor(recuperado.periodo), exportadores_por_defecto())
        for formato in ("pdf", "png"):
            archivo = exportacion.exportar(formato, carpeta / "horario")
            print(f"   {formato.upper()}: {archivo.name} ({archivo.stat().st_size} bytes)")
        print("\nListo. Los archivos temporales se eliminan al terminar.")


if __name__ == "__main__":
    main()
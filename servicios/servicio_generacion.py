"""Punto de entrada único para generar, revisar y aceptar un horario.

La interfaz (consola o Tkinter) solo necesita hablar con esta clase:

    servicio.generar()   -> ResultadoGeneracion  (guarda la propuesta pendiente)
    servicio.pendiente   -> PropuestaHorario | None
    servicio.aceptar()   -> aplica la propuesta pendiente, todo o nada
    servicio.descartar() -> olvida la propuesta pendiente

Mientras la propuesta está pendiente, la planificación vigente no cambia.
"""
from __future__ import annotations

from servicios.aplicador_propuesta import AplicadorPropuesta, PropuestaNoAplicable
from servicios.gestor_horarios import GestorHorarios
from servicios.generador_horarios import ConfiguracionGenerador, GeneradorHorarios
from servicios.propuesta_horario import PropuestaHorario, ResultadoGeneracion


class ServicioGeneracion:
    def __init__(self, sistema, candidatos_docente, configuracion: ConfiguracionGenerador | None = None):
        if sistema.periodo is None:
            raise ValueError("Primero se debe establecer el periodo académico.")
        self._sistema = sistema
        self._candidatos = candidatos_docente
        self._configuracion = configuracion
        self._pendiente: PropuestaHorario | None = None

    @property
    def pendiente(self) -> PropuestaHorario | None:
        return self._pendiente

    def generar(self) -> ResultadoGeneracion:
        """Genera una propuesta nueva; si no hay solución, no queda ninguna pendiente."""
        sistema = self._sistema
        generador = GeneradorHorarios(
            sistema.periodo, sistema.aulas, self._candidatos, configuracion=self._configuracion
        )
        resultado = generador.generar()
        self._pendiente = resultado.propuesta
        return resultado

    def aceptar(self) -> list:
        """Aplica la propuesta pendiente. Devuelve las asignaciones creadas."""
        if self._pendiente is None:
            raise PropuestaNoAplicable("No hay una propuesta pendiente: primero genera el horario.")
        sistema = self._sistema
        docentes = [u for u in sistema.usuarios.values() if hasattr(u, "max_horas_semanales")]
        gestor = GestorHorarios(sistema.periodo, sistema.aulas)
        creadas = AplicadorPropuesta(gestor, docentes, sistema.nuevo_id).aplicar(self._pendiente)
        self._pendiente = None
        return creadas

    def descartar(self) -> None:
        self._pendiente = None
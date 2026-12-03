"""Aplica una propuesta de horario al sistema, todo o nada.

Hasta que se llama a `aplicar`, la propuesta es solo una sugerencia: el
generador no toca docentes, aulas ni paralelos. Al aplicarla se crean las
asignaciones y los bloques mediante el GestorHorarios (que vuelve a validar
cada regla). Si algo falla, se revierte todo lo creado y la planificación
vigente queda exactamente como estaba.
"""
from __future__ import annotations

from typing import Callable

from servicios.gestor_horarios import GestorHorarios
from servicios.propuesta_horario import PropuestaHorario


class PropuestaNoAplicable(ValueError):
    """La propuesta no se pudo aplicar; el sistema no sufrió cambios."""


class AplicadorPropuesta:
    def __init__(self, gestor: GestorHorarios, docentes, nuevo_id: Callable[[str], int]):
        """`docentes`: iterable de Docente o dict {id: Docente}; `nuevo_id`: SistemaSCHOS.nuevo_id."""
        if isinstance(docentes, dict):
            docentes = docentes.values()
        self._gestor = gestor
        self._docentes = {d.id: d for d in docentes}
        self._nuevo_id = nuevo_id
        self._aulas = {a.codigo_aula.strip().upper(): a for a in gestor.aulas}

    def _resolver(self, propuesta: PropuestaHorario):
        """Convierte los códigos de la propuesta en objetos; falla antes de cambiar nada."""
        periodo = self._gestor.periodo
        if periodo.estado != "ABIERTO":
            raise PropuestaNoAplicable("El periodo no está ABIERTO: no se puede aplicar la propuesta.")
        paralelos, asignaturas = {}, {}
        for codigo_paralelo, codigo_asignatura in propuesta.docentes_por_asignacion():
            paralelo = periodo.buscar_paralelo(codigo_paralelo)
            if paralelo is None:
                raise PropuestaNoAplicable(f"El paralelo {codigo_paralelo} no existe en el periodo.")
            asignatura = paralelo.nivel.buscar_asignatura(codigo_asignatura)
            if asignatura is None:
                raise PropuestaNoAplicable(
                    f"La asignatura {codigo_asignatura} no pertenece al nivel del paralelo {codigo_paralelo}.")
            paralelos[codigo_paralelo] = paralelo
            asignaturas[(codigo_paralelo, codigo_asignatura)] = asignatura
        for bloque in propuesta.bloques:
            if bloque.id_docente not in self._docentes:
                raise PropuestaNoAplicable(f"El docente {bloque.id_docente} no está disponible para aplicar.")
            if bloque.codigo_aula.strip().upper() not in self._aulas:
                raise PropuestaNoAplicable(f"El aula {bloque.codigo_aula} no está registrada.")
        return paralelos, asignaturas

    def _revertir(self, horarios_creados, asignaciones_creadas) -> None:
        for asignacion, horario in reversed(horarios_creados):
            self._gestor.eliminar_horario(asignacion, horario)
        for asignacion in reversed(asignaciones_creadas):
            self._gestor.eliminar_asignacion(asignacion)

    def aplicar(self, propuesta: PropuestaHorario) -> list:
        """Crea asignaciones y bloques. Devuelve las asignaciones creadas.

        Lanza PropuestaNoAplicable si algo falla; en ese caso no queda ninguna
        asignación, reserva ni carga docente de esta propuesta. (Los números de
        ID consumidos del sistema no se reutilizan.)
        """
        if not isinstance(propuesta, PropuestaHorario) or len(propuesta) == 0:
            raise PropuestaNoAplicable("No hay una propuesta con bloques que aplicar.")
        paralelos, asignaturas = self._resolver(propuesta)

        asignaciones: dict[tuple[str, str], object] = {}
        asignaciones_creadas: list = []
        horarios_creados: list = []
        try:
            for clave, id_docente in sorted(propuesta.docentes_por_asignacion().items()):
                asignacion = self._gestor.crear_asignacion(
                    self._nuevo_id("asignacion"), self._docentes[id_docente],
                    asignaturas[clave], paralelos[clave[0]])
                asignaciones[clave] = asignacion
                asignaciones_creadas.append(asignacion)
            for bloque in propuesta.bloques:
                asignacion = asignaciones[(bloque.codigo_paralelo, bloque.codigo_asignatura)]
                horario = self._gestor.crear_horario(
                    self._nuevo_id("horario"), asignacion, bloque.dia, bloque.hora_inicio,
                    bloque.hora_fin, self._aulas[bloque.codigo_aula.strip().upper()],
                    bloque.tipo_sesion)
                horarios_creados.append((asignacion, horario))
            problemas = [
                texto for texto in self._gestor.validar_planificacion()
                if any(f"aralelo {codigo}" in texto for codigo in paralelos)
            ]
            if problemas:
                raise ValueError("la planificación resultante está incompleta: " + " ".join(problemas))
        except Exception as error:
            self._revertir(horarios_creados, asignaciones_creadas)
            raise PropuestaNoAplicable(
                f"No se aplicó la propuesta: {str(error).rstrip('.')}. "
                "La planificación vigente quedó intacta."
            ) from error
        return asignaciones_creadas
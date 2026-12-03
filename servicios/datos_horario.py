"""Datos del horario generado, listos para exportar.

Lee los objetos reales del sistema (periodo -> paralelos -> asignaciones ->
bloques) y los convierte en estructuras inmutables y sin dependencias de
formato. Solo lee: nunca modifica el periodo ni las aulas.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Protocol

from configuracion import DIAS


class HorarioNoGenerado(ValueError):
    """No hay ningún bloque de horario que exportar."""


@dataclass(frozen=True)
class BloqueExportable:
    dia: str
    hora_inicio: time
    hora_fin: time
    codigo_asignatura: str
    asignatura: str
    docente: str
    aula: str
    tipo_aula: str
    tipo_sesion: str
    jornada: str


@dataclass(frozen=True)
class HorarioParalelo:
    codigo: str
    jornada: str
    nivel: str
    bloques: tuple[BloqueExportable, ...]


@dataclass(frozen=True)
class HorarioExportable:
    codigo_periodo: str
    nombre_periodo: str
    paralelos: tuple[HorarioParalelo, ...]
    generado: datetime

    @property
    def total_bloques(self) -> int:
        return sum(len(p.bloques) for p in self.paralelos)


class ProveedorHorario(Protocol):
    """Lo único que el servicio de exportación necesita saber de dónde vienen los datos."""

    def obtener(self) -> HorarioExportable: ...


def _orden_dia(dia: str) -> int:
    return DIAS.index(dia) if dia in DIAS else len(DIAS)


class ConstructorHorarioExportable:
    """Construye el HorarioExportable de un periodo académico."""

    def __init__(self, periodo):
        self._periodo = periodo

    def construir(self) -> HorarioExportable:
        periodo = self._periodo
        if periodo is None:
            raise HorarioNoGenerado("No hay un periodo académico: todavía no existe un horario generado.")
        paralelos = periodo.paralelos
        paralelos = paralelos() if callable(paralelos) else paralelos

        resultado = []
        for paralelo in sorted(paralelos, key=lambda p: p.codigo):
            bloques = []
            for asignacion in paralelo.asignaciones:
                for h in asignacion.horarios:
                    bloques.append(BloqueExportable(
                        dia=h.dia,
                        hora_inicio=h.hora_inicio,
                        hora_fin=h.hora_fin,
                        codigo_asignatura=asignacion.asignatura.codigo,
                        asignatura=asignacion.asignatura.nombre,
                        docente=asignacion.docente.nombre,
                        aula=h.aula.codigo_aula,
                        tipo_aula=h.aula.tipo(),
                        tipo_sesion=h.tipo_sesion,
                        jornada=paralelo.jornada,
                    ))
            if bloques:
                bloques.sort(key=lambda b: (_orden_dia(b.dia), b.hora_inicio, b.hora_fin))
                nivel = f"{paralelo.nivel.numero}: {paralelo.nivel.nombre}"
                resultado.append(HorarioParalelo(paralelo.codigo, paralelo.jornada, nivel, tuple(bloques)))

        if not resultado:
            raise HorarioNoGenerado(
                "No hay un horario generado: el periodo no tiene bloques programados."
            )
        return HorarioExportable(periodo.codigo, periodo.nombre, tuple(resultado), datetime.now())


class HorarioDelSistema:
    """Proveedor que consulta el periodo vigente del sistema en el momento de exportar."""

    def __init__(self, sistema):
        self._sistema = sistema

    def obtener(self) -> HorarioExportable:
        return ConstructorHorarioExportable(self._sistema.periodo).construir()

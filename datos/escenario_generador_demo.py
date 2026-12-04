"""Escenario de demostración para el generador automático de horarios.

Construye un sistema SCHOS con un periodo abierto, el catálogo de Primer
nivel (datos.catalogo_generador_demo), tres docentes, aulas de varios tipos y
paralelos SIN planificar. Lo usan las pruebas y demo_generador.py, de modo que
la ejecución es reproducible.

Docentes (IDs acordados con Kevin en la matriz de candidatos):
  1 Dra. Mora  - POO, lunes a viernes 07:00-18:00
  2 Ing. Ruiz  - BD,  lunes a viernes 07:00-18:00
  3 Ing. Vera  - POO, lunes 18:00-22:00 (solo jornada nocturna)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time as T

from aplicacion import SistemaSCHOS
from datos.catalogo_generador_demo import crear_catalogo_generador_demo
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.aulas.auditorio import Auditorio
from modelos.aulas.aula_teorica import AulaTeorica
from modelos.aulas.laboratorio import Laboratorio
from modelos.aulas.sala_sustentacion import SalaSustentacion
from configuracion import DIAS
from modelos.usuarios.docente import Docente


@dataclass
class EscenarioGenerador:
    sistema: SistemaSCHOS
    periodo: PeriodoAcademico
    docentes: dict
    candidatos_docente: dict
    paralelos: dict

    @property
    def aulas(self) -> list:
        return list(self.sistema.aulas.values())


def crear_escenario_generador(paralelos=(("A", "MATUTINA"), ("B", "MATUTINA"))) -> EscenarioGenerador:
    """Crea el escenario. `paralelos` es una secuencia de (código, jornada)."""
    sistema = SistemaSCHOS()
    periodo = PeriodoAcademico("2026-2", "Periodo 2026-2", date(2026, 11, 1), date(2027, 3, 31))
    periodo.abrir_periodo()
    sistema.establecer_periodo(periodo)

    docentes = {
        1: Docente(1, "Dra. Mora", "mora@uleam.edu.ec", "POO", 20),
        2: Docente(2, "Ing. Ruiz", "ruiz@uleam.edu.ec", "BD", 20),
        3: Docente(3, "Ing. Vera", "vera@uleam.edu.ec", "POO", 20),
    }
    for dia in DIAS:
        docentes[1].agregar_disponibilidad(dia, T(7), T(18))
        docentes[2].agregar_disponibilidad(dia, T(7), T(18))
    docentes[3].agregar_disponibilidad("LUNES", T(18), T(22))
    for docente in docentes.values():
        sistema.registrar_usuario(docente)
    sistema.siguientes_ids["usuario"] = max(docentes) + 1

    catalogo = crear_catalogo_generador_demo(docentes)
    for asignatura in catalogo["asignaturas"].values():
        sistema.registrar_asignatura(asignatura)
    nivel = catalogo["niveles"][1]
    sistema.registrar_nivel(nivel)

    aulas = (
        AulaTeorica("T-101", 40, 1, True),
        AulaTeorica("T-102", 20, 1, True),            # aforo insuficiente (30 > 20)
        AulaTeorica("T-103", 40, 1, False),           # sin proyector
        Laboratorio("LAB-1", 30, 0, True, "30 PCs, Osciloscopios"),
        Laboratorio("LAB-2", 30, 0, True, "Impresoras 3D"),   # sin PC
        Auditorio("AUD-1", 200, 0, True, True),
        SalaSustentacion("SUS-1", 40, 2, True, False),
    )
    for aula in aulas:
        sistema.registrar_aula(aula)

    paralelos_creados = {}
    for codigo, jornada in paralelos:
        paralelo = Paralelo(codigo, jornada, 30, nivel, periodo)
        periodo.agregar_paralelo(paralelo)
        paralelos_creados[paralelo.codigo] = paralelo

    return EscenarioGenerador(sistema, periodo, docentes, catalogo["candidatos_docente"], paralelos_creados)
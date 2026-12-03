"""Escenario compartido por las pruebas de restricciones físicas y de exportación."""
from datetime import date, time as T

from aplicacion import SistemaSCHOS
from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.aulas.auditorio import Auditorio
from modelos.aulas.aula_teorica import AulaTeorica
from modelos.aulas.laboratorio import Laboratorio
from modelos.aulas.sala_sustentacion import SalaSustentacion
from modelos.usuarios.docente import Docente
from servicios.gestor_horarios import GestorHorarios


class Escenario:
    """Periodo abierto con tres paralelos (A y B matutinos, N nocturno) y aulas de cada tipo.

    cupo de los paralelos: 30 estudiantes.
    """

    def __init__(self):
        self.sistema = SistemaSCHOS()
        self.periodo = PeriodoAcademico("2026-2", "Periodo 2026-2", date(2026, 11, 1), date(2027, 3, 31))
        self.periodo.abrir_periodo()
        self.sistema.establecer_periodo(self.periodo)

        self.nivel = Nivel(1, "Primer nivel")
        self.poo = Asignatura("POO-101", "Programación Orientada a Objetos", 4, 2, 2,
                              equipos_requeridos={"TEORIA": ["Proyector"], "PRACTICA": ["PC"]})
        self.bd = Asignatura("BD-101", "Bases de Datos", 3, 2, 0)
        self.nivel.agregar_asignatura(self.poo)
        self.nivel.agregar_asignatura(self.bd)

        self.par_a = Paralelo("A", "MATUTINA", 30, self.nivel, self.periodo)
        self.par_b = Paralelo("B", "MATUTINA", 30, self.nivel, self.periodo)
        self.par_n = Paralelo("N", "NOCTURNA", 30, self.nivel, self.periodo)
        for paralelo in (self.par_a, self.par_b, self.par_n):
            self.periodo.agregar_paralelo(paralelo)

        self.teorica = AulaTeorica("T-101", 40, 1, True)
        self.pequena = AulaTeorica("T-102", 20, 1, True)          # aforo insuficiente (30 > 20)
        self.sin_proyector = AulaTeorica("T-103", 40, 1, False)   # sin proyector
        self.lab = Laboratorio("LAB-1", 30, 0, True, "30 PCs, Osciloscopios")
        self.lab_sin_pc = Laboratorio("LAB-2", 30, 0, True, "Impresoras 3D")
        self.auditorio = Auditorio("AUD-1", 200, 0, True, True)
        self.sala = SalaSustentacion("SUS-1", 40, 2, True, False)
        self.aulas = [self.teorica, self.pequena, self.sin_proyector, self.lab,
                      self.lab_sin_pc, self.auditorio, self.sala]
        for aula in self.aulas:
            self.sistema.registrar_aula(aula)

        self.docente = Docente(1, "Dra. Mora", "mora@uleam.edu.ec", "POO", 20)
        self.otro_docente = Docente(2, "Ing. Ruiz", "ruiz@uleam.edu.ec", "BD", 20)
        for d in (self.docente, self.otro_docente):
            self.sistema.registrar_usuario(d)
            d.agregar_disponibilidad("LUNES", T(7), T(18))
            d.agregar_disponibilidad("MARTES", T(7), T(18))
        self.docente_noche = Docente(3, "Ing. Vera", "vera@uleam.edu.ec", "POO", 20)
        self.sistema.registrar_usuario(self.docente_noche)
        self.docente_noche.agregar_disponibilidad("LUNES", T(18), T(22))

        self.gestor = GestorHorarios(self.periodo, self.sistema.aulas)
        self.asig_poo_a = self.gestor.crear_asignacion(1, self.docente, self.poo, self.par_a)
        self.asig_bd_a = self.gestor.crear_asignacion(2, self.otro_docente, self.bd, self.par_a)
        self.asig_poo_n = self.gestor.crear_asignacion(3, self.docente_noche, self.poo, self.par_n)
        self.asig_bd_b = self.gestor.crear_asignacion(4, self.otro_docente, self.bd, self.par_b)

    def poblar_horario_valido(self):
        """Programa bloques válidos y devuelve la lista de Horario creados."""
        g = self.gestor
        return [
            g.crear_horario(1, self.asig_poo_a, "LUNES", T(8), T(10), self.teorica, "TEORIA"),
            g.crear_horario(2, self.asig_poo_a, "MARTES", T(8), T(10), self.lab, "PRACTICA"),
            g.crear_horario(3, self.asig_bd_a, "LUNES", T(10), T(12), self.teorica, "TEORIA"),
            g.crear_horario(4, self.asig_poo_n, "LUNES", T(18), T(20), self.teorica, "TEORIA"),
        ]

    # ---- instantánea del estado, para comprobar que un rechazo no cambia nada
    def instantanea(self):
        return {
            "reservas": {a.codigo_aula: [h.id_horario for h in a.reservas] for a in self.aulas},
            "plan": {a.id_asignacion: [(h.id_horario, h.datos()) for h in a.horarios]
                     for p in self.periodo.paralelos for a in p.asignaciones},
            "disponibilidad": {d.id: [(x.dia, x.hora_inicio, x.hora_fin) for x in d.disponibilidades]
                               for d in (self.docente, self.otro_docente, self.docente_noche)},
            "asignaciones_docente": {d.id: len(d.asignaciones)
                                     for d in (self.docente, self.otro_docente, self.docente_noche)},
        }

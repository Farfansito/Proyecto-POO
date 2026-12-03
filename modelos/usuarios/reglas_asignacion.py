"""
Reglas para asignar una asignatura a un docente.

- Strategy + Chain of Responsibility: cada regla es un objeto; el docente las aplica en orden.
- OCP: una regla nueva (p. ej. "no más de 3 asignaturas distintas") se agrega sin tocar a `Docente`.
- SRP: antes `asignar_asignatura` mezclaba las tres validaciones; ahora cada una está aislada.
Los mensajes y el orden son los del código original.
"""
from abc import ABC, abstractmethod


class ReglaAsignacion(ABC):
    @abstractmethod
    def validar(self, docente, asignacion) -> None:
        """Lanza ValueError si la asignación no es válida para el docente."""


class AsignacionPropia(ReglaAsignacion):
    def validar(self, docente, asignacion):
        if asignacion.docente is not docente:
            raise ValueError("La asignación es de otro docente.")


class SinDuplicados(ReglaAsignacion):
    def validar(self, docente, asignacion):
        if any(existente is asignacion for existente in docente.asignaciones):
            raise ValueError("El docente ya tiene esa asignación.")


class CargaSemanalMaxima(ReglaAsignacion):
    def validar(self, docente, asignacion):
        periodo = asignacion.paralelo.periodo
        total = docente.horas_asignadas(periodo) + asignacion.horas_semanales
        if total > docente.max_horas_semanales:
            raise ValueError("Se supera el máximo de horas semanales del docente.")


REGLAS_POR_DEFECTO = (AsignacionPropia(), SinDuplicados(), CargaSemanalMaxima())
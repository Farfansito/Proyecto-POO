"""
Patrón de COMPORTAMIENTO State para Matricula.

Antes: cada método de Matricula tenía una cadena de `if self.estado == ...`.
Ahora: cada estado es una clase que sabe qué puede hacer la matrícula en ese estado.
OCP: un estado nuevo (p. ej. "ANULADA") se agrega sin modificar los existentes.
Los mensajes de error son los mismos del código original.
"""
from abc import ABC, abstractmethod


class EstadoMatricula(ABC):
    nombre: str
    esta_activa: bool = False

    def agregar_paralelo(self, matricula, paralelo):
        raise ValueError("Solo se puede elegir paralelo en una matrícula pendiente.")

    def confirmar(self, matricula):
        raise ValueError("Solo se puede confirmar una matrícula pendiente.")

    @abstractmethod
    def cancelar(self, matricula): ...


class Pendiente(EstadoMatricula):
    nombre = "PENDIENTE"
    esta_activa = True

    def agregar_paralelo(self, matricula, paralelo):
        if matricula.periodo.estado != "ABIERTO":
            raise ValueError("El periodo no está abierto.")
        if paralelo.periodo is not matricula.periodo:
            raise ValueError("El paralelo es de otro periodo.")
        if paralelo not in matricula.periodo.paralelos:
            raise ValueError("El paralelo no está registrado en el periodo.")
        matricula.paralelo = paralelo  # todavía no ocupa cupo

    def confirmar(self, matricula):
        paralelo = matricula.paralelo
        if paralelo is None:
            raise ValueError("Primero hay que elegir un paralelo.")
        if not paralelo.verificar_cupo():
            raise ValueError("El paralelo no tiene cupos disponibles.")
        if matricula.estudiante in paralelo.estudiantes:
            raise ValueError("El estudiante ya está inscrito en ese paralelo.")
        paralelo.agregar_estudiante(matricula.estudiante)
        matricula._transicionar(Confirmada())

    def cancelar(self, matricula):
        matricula._transicionar(Cancelada())


class Confirmada(EstadoMatricula):
    nombre = "CONFIRMADA"
    esta_activa = True

    def cancelar(self, matricula):
        matricula.paralelo.quitar_estudiante(matricula.estudiante)  # libera el cupo
        matricula._transicionar(Cancelada())


class Cancelada(EstadoMatricula):
    nombre = "CANCELADA"

    def cancelar(self, matricula):
        raise ValueError("La matrícula ya está cancelada.")


_ESTADOS = {e.nombre: e for e in (Pendiente, Confirmada, Cancelada)}


def estado_desde_nombre(nombre: str) -> EstadoMatricula:
    """Factory: convierte el texto guardado ("PENDIENTE"...) en su objeto de estado."""
    try:
        return _ESTADOS[nombre]()
    except KeyError:
        raise ValueError(f"Estado de matrícula desconocido: {nombre!r}") from None
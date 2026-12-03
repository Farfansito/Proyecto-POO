from datetime import date

from modelos.academico.estados_matricula import Pendiente, estado_desde_nombre
from modelos.comun.validadores import EnteroPositivo

_ID_MATRICULA = EnteroPositivo("El id de la matrícula debe ser un entero positivo.")


class Matricula:
    """
    Contexto del patrón State: delega en su estado actual lo que se puede hacer.
    Observer: quien quiera enterarse de los cambios llama a `suscribir(callback)`.
    DI: el reloj se inyecta (por defecto `date.today`), lo que permite probar con fechas fijas.
    """

    def __init__(self, id_matricula, estudiante, periodo, reloj=date.today):
        self.id_matricula = _ID_MATRICULA.validar(id_matricula)
        self.estudiante = estudiante
        self.periodo = periodo
        self.fecha = reloj()
        self.paralelo = None
        self._estado = Pendiente()
        self._observadores = []

    # ---- compatibilidad: `matricula.estado` sigue siendo un texto ("PENDIENTE", ...) ----
    @property
    def estado(self) -> str:
        return self._estado.nombre

    @estado.setter
    def estado(self, nombre: str) -> None:
        self._estado = estado_desde_nombre(nombre)  # p. ej. al cargar desde un archivo

    @property
    def esta_activa(self) -> bool:
        return self._estado.esta_activa

    # ---- Observer ----
    def suscribir(self, observador) -> None:
        """`observador(matricula, nuevo_estado)` se llama en cada cambio de estado."""
        self._observadores.append(observador)

    def _transicionar(self, nuevo_estado) -> None:
        self._estado = nuevo_estado
        for observador in self._observadores:
            observador(self, nuevo_estado.nombre)

    # ---- operaciones (el orden de las validaciones es el del código original) ----
    def _exigir_periodo_abierto(self) -> None:
        if self.periodo.estado != "ABIERTO":
            raise ValueError("El periodo no está abierto.")

    def agregar_paralelo(self, paralelo):
        self._estado.agregar_paralelo(self, paralelo)

    def confirmar(self):
        self._exigir_periodo_abierto()
        self._estado.confirmar(self)

    def cancelar(self):
        self._exigir_periodo_abierto()
        self._estado.cancelar(self)
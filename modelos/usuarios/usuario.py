from abc import ABC, abstractmethod

from modelos.comun.validadores import CorreoBasico, EnteroPositivo, TextoNoVacio


class Usuario(ABC):
    """
    Clase abstracta base.

    - Polimorfismo con clase abstracta: cada rol decide qué horarios ve.
    - Template Method: "ver_horario" es común (junta los horarios de las asignaciones visibles);
      lo único que cambia entre roles es "_asignaciones_visibles", el "hueco" que cada subclase rellena.
      Antes las tres subclases repetían el mismo doble `for`.
    - SRP/DRY: la validación vive en "modelos/comun/validadores.py".
    """

    _validar_id = EnteroPositivo("El ID debe ser un entero positivo.")
    _validar_nombre = TextoNoVacio("El nombre no puede estar vacío.")
    _validar_correo = CorreoBasico("El correo no tiene un formato básico válido.")

    def __init__(self, id, nombre, correo):
        self.id = self._validar_id.validar(id)
        self.nombre = self._validar_nombre.validar(nombre)
        self.correo = self._validar_correo.validar(correo)

    def ver_horario(self, periodo):  # método plantilla
        return [horario
                for asignacion in self._asignaciones_visibles(periodo)
                for horario in asignacion.horarios]

    @abstractmethod
    def _asignaciones_visibles(self, periodo):
        """Asignaciones académicas cuyos horarios puede ver este usuario en el periodo."""
        raise NotImplementedError
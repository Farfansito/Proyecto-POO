from modelos.comun.validadores import EnteroPositivo, TextoNoVacio
from modelos.horarios.disponibilidad_docente import DisponibilidadDocente
from modelos.usuarios.reglas_asignacion import REGLAS_POR_DEFECTO
from modelos.usuarios.usuario import Usuario


class Docente(Usuario):
    _validar_especialidad = TextoNoVacio("La especialidad no puede estar vacía.")
    _validar_max_horas = EnteroPositivo("El máximo de horas semanales debe ser un entero positivo")

    def __init__(self, id, nombre, correo, especialidad, max_horas_semanales, reglas=REGLAS_POR_DEFECTO):
        super().__init__(id, nombre, correo)
        self.especialidad = self._validar_especialidad.validar(especialidad)
        self.max_horas_semanales = self._validar_max_horas.validar(max_horas_semanales)
        self._disponibilidades = []
        self._asignaciones = []
        self._reglas = tuple(reglas)  # DI: las reglas de asignación se inyectan

    @property
    def disponibilidades(self):
        return list(self._disponibilidades)  # copia de la lista

    @property
    def asignaciones(self):
        return list(self._asignaciones)  # copia de la lista

    def agregar_disponibilidad(self, dia, inicio, fin):
        # DisponibilidadDocente valida el día y las horas
        disponibilidad = DisponibilidadDocente(dia, inicio, fin)
        self._disponibilidades.append(disponibilidad)

    def esta_disponible(self, dia, inicio, fin):
        # El bloque debe caber completo en alguna disponibilidad
        return any(d.cubre(dia, inicio, fin) for d in self._disponibilidades)

    def horas_asignadas(self, periodo):
        return sum(a.horas_semanales for a in self._asignaciones if a.paralelo.periodo is periodo)

    def asignar_asignatura(self, asignacion):
        for regla in self._reglas:  # Chain of Responsibility: la primera que falle detiene todo
            regla.validar(self, asignacion)
        self._asignaciones.append(asignacion)

    def quitar_asignacion(self, asignacion):
        if asignacion not in self._asignaciones:
            raise ValueError("El docente no tiene esa asignación.")
        self._asignaciones.remove(asignacion)

    def _asignaciones_visibles(self, periodo):
        return [a for a in self._asignaciones if a.paralelo.periodo is periodo]

    def consultar_horario(self, periodo):
        return self.ver_horario(periodo)
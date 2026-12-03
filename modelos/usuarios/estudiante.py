from modelos.academico.matricula import Matricula
from modelos.comun.validadores import CedulaDiezDigitos, TextoNoVacio
from modelos.usuarios.usuario import Usuario


class Estudiante(Usuario):
    _validar_cedula = CedulaDiezDigitos("La cédula debe tener 10 dígitos.")
    _validar_carrera = TextoNoVacio("La carrera no puede estar vacía.")

    def __init__(self, id, nombre, correo, cedula, carrera, fabrica_matricula=Matricula):
        super().__init__(id, nombre, correo)
        # Solo se revisa el formato: 10 dígitos
        self.cedula = self._validar_cedula.validar(cedula)
        self.carrera = self._validar_carrera.validar(carrera)
        self._matriculas = []
        self._fabrica_matricula = fabrica_matricula  # DI: se puede inyectar otra fábrica (p. ej. en pruebas)

    @property
    def matriculas(self):
        return list(self._matriculas)  # copia de la lista

    def solicitar_matricula(self, periodo, id_matricula):
        if periodo.estado != "ABIERTO":
            raise ValueError("El periodo no está abierto.")
        # No puede tener otra matrícula pendiente o confirmada en el mismo periodo
        for m in self._matriculas:
            if m.periodo is periodo and m.esta_activa:
                raise ValueError("El estudiante ya tiene una matrícula activa en este periodo.")
        matricula = self._fabrica_matricula(id_matricula, self, periodo)
        self._matriculas.append(matricula)
        return matricula

    def matricular(self, paralelo):
        # Busca la matrícula pendiente del periodo del paralelo y elige el paralelo
        for m in self._matriculas:
            if m.periodo is paralelo.periodo and m.estado == "PENDIENTE":
                m.agregar_paralelo(paralelo)
                return m
        raise ValueError("No hay una matrícula pendiente en ese periodo.")

    def _asignaciones_visibles(self, periodo):
        # Solo cuenta la matrícula CONFIRMADA
        return [asignacion
                for m in self._matriculas
                if m.periodo is periodo and m.estado == "CONFIRMADA"
                for asignacion in m.paralelo.asignaciones]
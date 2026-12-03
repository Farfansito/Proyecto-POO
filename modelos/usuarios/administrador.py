from modelos.academico.paralelo import Paralelo
from modelos.comun.contratos import Generador
from modelos.comun.validadores import TextoNoVacio
from modelos.usuarios.usuario import Usuario


class Administrador(Usuario):
    _validar_rol = TextoNoVacio("El rol no puede estar vacío.")

    def __init__(self, id, nombre, correo, rol="COORDINADOR", fabrica_paralelo=Paralelo):
        super().__init__(id, nombre, correo)
        self.rol = self._validar_rol.validar(rol).upper()
        self._fabrica_paralelo = fabrica_paralelo  # DI + Factory Method: quién crea los paralelos

    def abrir_paralelo(self, periodo, nivel, codigo, jornada, cupo_maximo):
        # Paralelo y PeriodoAcademico validan los datos y el estado del periodo
        paralelo = self._fabrica_paralelo(codigo, jornada, cupo_maximo, nivel, periodo)
        periodo.agregar_paralelo(paralelo)
        return paralelo

    def ejecutar_generador(self, generador: Generador, periodo):
        """Dependencia del diagrama: el Administrador ejecuta el GeneradorHorarios (que se inyecta)."""
        return generador.generar(periodo)

    def _asignaciones_visibles(self, periodo):
        # Todas las asignaciones de todos los paralelos del periodo
        return [asignacion for paralelo in periodo.paralelos for asignacion in paralelo.asignaciones]
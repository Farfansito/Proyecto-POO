# Código original de usuario.py
class Usuario(ABC):
    def __init__(self, id, nombre, correo): ...   # validaciones

    @abstractmethod
    def ver_horario(self, periodo):
        raise NotImplementedError


# Si mañana se agrega el rol TecnicoLaboratorio, se ve forzado a:
class TecnicoLaboratorio(Usuario):
    def revisar_equipamiento(self, laboratorio):
        return laboratorio.verificar_equipamiento()   # lo que realmente hace

    def ver_horario(self, periodo):
        pass                                          # método vacío forzado
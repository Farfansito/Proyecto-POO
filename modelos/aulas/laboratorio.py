from modelos.aulas.aula import Aula
from modelos.aulas.equipos import separar_descripcion


class Laboratorio(Aula):
    def __init__(self, codigo_aula, capacidad, piso, tiene_proyector, equipamiento: str):
        super().__init__(codigo_aula, capacidad, piso, tiene_proyector)
        if not isinstance(equipamiento, str):
            raise TypeError("equipamiento debe ser una cadena")
        if not equipamiento.strip():
            raise ValueError("equipamiento no puede estar vacío")
        self.equipamiento = equipamiento

    def tipo(self) -> str:
        return "LABORATORIO"

    def admite(self, tipo_sesion: str) -> bool:
        return tipo_sesion == "PRACTICA"

    def equipos_disponibles(self) -> frozenset[str]:
        """Equipos del texto de equipamiento ('20 PCs, Osciloscopios') más los comunes."""
        return super().equipos_disponibles() | separar_descripcion(self.equipamiento)

    def verificar_equipamiento(self) -> bool:
        """True si el texto de equipamiento contiene información."""
        return bool(self.equipamiento.strip())

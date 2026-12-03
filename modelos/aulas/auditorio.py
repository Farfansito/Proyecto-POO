from modelos.aulas.aula import Aula
from modelos.aulas.equipos import SONIDO


class Auditorio(Aula):
    def __init__(self, codigo_aula, capacidad, piso, tiene_proyector, tiene_sonido: bool):
        super().__init__(codigo_aula, capacidad, piso, tiene_proyector)
        self.tiene_sonido = self._validar_bool(tiene_sonido, "tiene_sonido")

    def tipo(self) -> str:
        return "AUDITORIO"

    def equipos_disponibles(self) -> frozenset[str]:
        base = super().equipos_disponibles()
        return base | {SONIDO} if self.tiene_sonido else base
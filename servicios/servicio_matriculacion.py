"""
Patrón ESTRUCTURAL Facade + Strategy de identificadores.

`ServicioMatriculacion.matricular(estudiante, paralelo)` hace los tres pasos del proceso
(solicitar -> elegir paralelo -> confirmar) y corrige dos problemas detectados en la revisión:
  * los `id_matricula` ya no los inventa quien llama: los entrega un generador inyectado, sin repetirse;
  * si la confirmación falla (p. ej. cupo lleno) no queda una matrícula PENDIENTE colgada.
"""


class GeneradorIdSecuencial:
    """Estrategia de ids (se puede reemplazar por otra, p. ej. una basada en la base de datos)."""

    def __init__(self, inicio: int = 1):
        self._siguiente = inicio

    def siguiente(self) -> int:
        n, self._siguiente = self._siguiente, self._siguiente + 1
        return n

    def sincronizar(self, ids_existentes) -> None:
        """Al cargar datos guardados: garantiza que el próximo id no choque con uno existente."""
        self._siguiente = max([self._siguiente, *(i + 1 for i in ids_existentes)])


class ServicioMatriculacion:
    def __init__(self, generador_ids=None):
        self._ids = generador_ids or GeneradorIdSecuencial()

    def matricular(self, estudiante, paralelo):
        pendiente = next((m for m in estudiante.matriculas
                          if m.periodo is paralelo.periodo and m.estado == "PENDIENTE"), None)
        creada_aqui = pendiente is None
        if creada_aqui:
            pendiente = estudiante.solicitar_matricula(paralelo.periodo, self._ids.siguiente())
        try:
            estudiante.matricular(paralelo)
            pendiente.confirmar()
        except ValueError:
            if creada_aqui:
                pendiente.cancelar()  # no dejar la matrícula colgada
            raise
        return pendiente

    def retirar(self, estudiante, paralelo):
        for m in estudiante.matriculas:
            if m.estado == "CONFIRMADA" and m.paralelo is paralelo:
                m.cancelar()
                return m
        raise ValueError("El estudiante no tiene una matrícula confirmada en ese paralelo.")
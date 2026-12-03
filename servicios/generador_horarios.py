"""Generador automático de horarios.

Convierte la demanda semanal de cada paralelo (horas de teoría y práctica por
asignatura) en bloques concretos: día, hora, docente y aula. Cada bloque se
comprueba con las mismas reglas de planificación que usa el gestor, así que
una propuesta completa nunca contiene cruces ni incumple aforo, jornada,
disponibilidad, equipos ni carga máxima de los docentes.
"""
from __future__ import annotations

from dataclasses import dataclass

from configuracion import TIPOS_SESION


@dataclass(frozen=True)
class ConfiguracionGenerador:
    """Parámetros de la búsqueda.

    duracion_bloque_min: duración máxima de un bloque; las horas semanales se
        reparten en bloques de este tamaño (el último puede ser más corto).
    paso_min: separación entre horas de inicio candidatas (60 = en punto).
    limite_nodos / limite_segundos: tope de la búsqueda. Si se alcanza sin una
        propuesta completa, el generador informa y no cambia nada.
    """

    duracion_bloque_min: int = 120
    paso_min: int = 60
    limite_nodos: int = 20_000
    limite_segundos: float = 15.0

    def __post_init__(self):
        for nombre in ("duracion_bloque_min", "paso_min", "limite_nodos"):
            valor = getattr(self, nombre)
            if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
                raise ValueError(f"{nombre} debe ser un entero positivo.")
        if 60 % self.paso_min != 0:
            raise ValueError("paso_min debe dividir exactamente una hora (15, 30 o 60).")
        if self.duracion_bloque_min % self.paso_min != 0:
            raise ValueError("duracion_bloque_min debe ser múltiplo de paso_min.")
        if not isinstance(self.limite_segundos, (int, float)) or self.limite_segundos <= 0:
            raise ValueError("limite_segundos debe ser un número positivo.")


@dataclass(frozen=True)
class TareaBloque:
    """Un bloque que hay que ubicar: de qué paralelo, asignatura y tipo, y cuánto dura."""

    paralelo: object
    asignatura: object
    tipo_sesion: str
    minutos: int


def dividir_en_bloques(horas: int, duracion_bloque_min: int) -> list[int]:
    """Reparte horas semanales en duraciones de bloque, en minutos.

    3 horas con bloques de 120 min -> [120, 60].
    """
    pendiente = horas * 60
    bloques = []
    while pendiente > 0:
        duracion = min(pendiente, duracion_bloque_min)
        bloques.append(duracion)
        pendiente -= duracion
    return bloques


def tareas_de_paralelo(paralelo, duracion_bloque_min: int) -> list[TareaBloque]:
    """Bloques que necesita un paralelo para cubrir todas las asignaturas de su nivel."""
    tareas = []
    for asignatura in paralelo.nivel.obtener_asignaturas():
        for tipo in TIPOS_SESION:
            for minutos in dividir_en_bloques(asignatura.horas_requeridas(tipo), duracion_bloque_min):
                tareas.append(TareaBloque(paralelo, asignatura, tipo, minutos))
    return tareas
"""Resultado del generador automático de horarios.

Son datos inertes: solo contienen códigos, números y horas, nunca referencias
a objetos vivos del sistema (docentes, aulas, paralelos). Por eso construir o
descartar una propuesta no modifica la planificación vigente; solo aplicarla
(ver AplicadorPropuesta) lo hace.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time


def _minutos(hora: time) -> int:
    return hora.hour * 60 + hora.minute


@dataclass(frozen=True)
class BloquePropuesto:
    """Un bloque de clase que el generador propone para un paralelo."""

    codigo_paralelo: str
    codigo_asignatura: str
    id_docente: int
    dia: str
    hora_inicio: time
    hora_fin: time
    codigo_aula: str
    tipo_sesion: str

    @property
    def duracion(self) -> int:
        """Duración del bloque en minutos."""
        return _minutos(self.hora_fin) - _minutos(self.hora_inicio)


def minutos_de_huecos(bloques) -> int:
    """Suma los minutos libres entre clases consecutivas de cada paralelo y día.

    Es la puntuación sencilla que usa el generador: menos minutos de hueco
    significa un horario más compacto para los estudiantes. No mide la
    calidad global del horario ni prueba que exista uno mejor o peor.
    """
    por_paralelo_dia: dict[tuple[str, str], list[BloquePropuesto]] = {}
    for bloque in bloques:
        por_paralelo_dia.setdefault((bloque.codigo_paralelo, bloque.dia), []).append(bloque)

    total = 0
    for del_dia in por_paralelo_dia.values():
        del_dia.sort(key=lambda b: (b.hora_inicio, b.hora_fin))
        for anterior, siguiente in zip(del_dia, del_dia[1:]):
            total += max(0, _minutos(siguiente.hora_inicio) - _minutos(anterior.hora_fin))
    return total


def problemas_de_reglas_diarias(bloques, codigos_paralelo, dias) -> list[str]:
    """Comprueba las reglas diarias de una propuesta; devuelve los problemas.

    1. Cada paralelo debe tener al menos una clase en cada día de `dias`
       (solo si tiene tantos bloques como días; con menos no es posible).
    2. Una misma asignatura no puede aparecer dos veces el mismo día en un
       paralelo, sea teoría o práctica.
    La lista vacía significa que la propuesta cumple ambas reglas.
    """
    por_paralelo: dict[str, list[BloquePropuesto]] = {c: [] for c in codigos_paralelo}
    for bloque in bloques:
        if bloque.codigo_paralelo in por_paralelo:
            por_paralelo[bloque.codigo_paralelo].append(bloque)

    problemas = []
    for codigo, del_paralelo in por_paralelo.items():
        usados = {b.dia for b in del_paralelo}
        vacios = [d for d in dias if d not in usados]
        # Con menos bloques que días es imposible cubrirlos todos: no se exige.
        if vacios and len(del_paralelo) >= len(dias):
            problemas.append(f"El paralelo {codigo} no tiene clases el/los día(s): {', '.join(vacios)}.")
        vistos: set[tuple[str, str]] = set()
        for b in del_paralelo:
            clave = (b.codigo_asignatura, b.dia)
            if clave in vistos:
                problemas.append(
                    f"El paralelo {codigo} repite {b.codigo_asignatura} el día {b.dia}.")
            vistos.add(clave)
    return problemas


@dataclass(frozen=True)
class PropuestaHorario:
    """Conjunto completo de bloques propuestos, listo para aplicarse."""

    bloques: tuple[BloquePropuesto, ...]

    @property
    def huecos_minutos(self) -> int:
        return minutos_de_huecos(self.bloques)

    def bloques_de(self, codigo_paralelo: str) -> tuple[BloquePropuesto, ...]:
        return tuple(b for b in self.bloques if b.codigo_paralelo == codigo_paralelo)

    def docentes_por_asignacion(self) -> dict[tuple[str, str], int]:
        """{(paralelo, asignatura): id del docente} de las asignaciones a crear."""
        return {(b.codigo_paralelo, b.codigo_asignatura): b.id_docente for b in self.bloques}

    def __len__(self) -> int:
        return len(self.bloques)


@dataclass(frozen=True)
class ResultadoGeneracion:
    """Lo que devuelve el generador: una propuesta completa o un diagnóstico."""

    propuesta: PropuestaHorario | None
    motivo: str
    nodos_explorados: int = 0
    limite_alcanzado: bool = False
    paralelos_omitidos: tuple[str, ...] = ()

    @property
    def exito(self) -> bool:
        return self.propuesta is not None
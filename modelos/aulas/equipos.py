"""Equipos de un aula y requisitos de equipos de una actividad.

Los nombres se comparan sin tildes ni mayúsculas ('Proyector' == 'PROYECTOR').
Un requisito se cumple si coincide con un equipo disponible o está contenido
en su descripción (el requisito 'PC' se cubre con el equipo '20 PCs').
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable

PROYECTOR = "PROYECTOR"
SONIDO = "SONIDO"
GRABACION = "GRABACION"


def normalizar_equipo(nombre) -> str:
    if not isinstance(nombre, str):
        raise TypeError("el nombre de un equipo debe ser una cadena")
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", nombre.strip())
                         if unicodedata.category(c) != "Mn")
    normal = " ".join(sin_tildes.upper().split())
    if not normal:
        raise ValueError("el nombre de un equipo no puede estar vacío")
    return normal


def normalizar_equipos(nombres: Iterable[str]) -> tuple[str, ...]:
    """Normaliza y elimina repetidos conservando el orden."""
    if isinstance(nombres, str):
        raise TypeError("los equipos deben ser una colección de cadenas, no una cadena")
    vistos: dict[str, None] = {}
    for nombre in nombres:
        vistos.setdefault(normalizar_equipo(nombre), None)
    return tuple(vistos)


def separar_descripcion(texto: str) -> frozenset[str]:
    """Convierte 'PCs, Osciloscopios; Proyector' en un conjunto de equipos."""
    partes = [p for p in re.split(r"[,;\n]", texto) if p.strip()]
    return frozenset(normalizar_equipos(partes))


def equipos_faltantes(requeridos: Iterable[str], disponibles: Iterable[str]) -> list[str]:
    """Requisitos que ningún equipo disponible cubre (vacía si todo está cubierto)."""
    disponibles = tuple(disponibles)
    return [r for r in requeridos if not any(r in d for d in disponibles)]

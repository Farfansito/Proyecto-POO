"""Servicio de exportación de horarios.

Coordina: obtiene el horario real del proveedor, elige el exportador por
formato y escribe el archivo de forma atómica (primero a un temporal y luego
se renombra), de modo que nunca queda un archivo vacío o a medias. Si no hay
horario generado se rechaza antes de crear ningún archivo.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Iterable

from servicios.datos_horario import HorarioExportable, ProveedorHorario
from servicios.exportadores import ExportadorHorario


def nombre_archivo_por_defecto(horario: HorarioExportable, extension: str) -> str:
    base = re.sub(r"[^\w.-]+", "_", f"horario_{horario.codigo_periodo}").strip("_")
    return f"{base}{extension}"


def resolver_destino(texto: str, nombre_por_defecto: str, extension: str,
                     carpeta_base: Path | None = None) -> Path:
    """Convierte lo que escribe la persona en una ruta de archivo válida.

    - vacío: carpeta_base / nombre_por_defecto
    - carpeta existente (o texto terminado en separador): ahí, con el nombre por defecto
    - archivo: se añade la extensión si falta
    La carpeta de destino debe existir.
    """
    carpeta_base = carpeta_base or Path.cwd()
    texto = (texto or "").strip().strip('"')
    if not texto:
        ruta = carpeta_base / nombre_por_defecto
    else:
        ruta = Path(os.path.expanduser(texto))
        if not ruta.is_absolute():
            ruta = carpeta_base / ruta
        if ruta.is_dir() or texto.endswith(("/", "\\")):
            ruta = ruta / nombre_por_defecto
    if ruta.suffix.lower() != extension.lower():
        ruta = ruta.with_name(ruta.name + extension)
    if not ruta.parent.is_dir():
        raise ValueError(f"La carpeta de destino no existe: {ruta.parent}")
    return ruta


class ServicioExportacion:
    def __init__(self, proveedor: ProveedorHorario, exportadores: Iterable[ExportadorHorario]):
        self._proveedor = proveedor
        self._exportadores = list(exportadores)
        if not self._exportadores:
            raise ValueError("Se necesita al menos un exportador.")

    def formatos(self) -> list[ExportadorHorario]:
        return list(self._exportadores)

    def _exportador(self, formato: str) -> ExportadorHorario:
        clave = str(formato).strip().lower().lstrip(".")
        for e in self._exportadores:
            if clave in (e.nombre.lower(), e.extension.lower().lstrip(".")):
                return e
        raise ValueError(f"Formato de exportación no válido: {formato}")

    def verificar_horario(self) -> HorarioExportable:
        """Devuelve el horario real o lanza HorarioNoGenerado."""
        return self._proveedor.obtener()

    def destino_sugerido(self, formato: str, carpeta: Path | None = None) -> Path:
        exportador = self._exportador(formato)
        horario = self.verificar_horario()
        return (carpeta or Path.cwd()) / nombre_archivo_por_defecto(horario, exportador.extension)

    def exportar(self, formato: str, destino) -> Path:
        exportador = self._exportador(formato)
        horario = self.verificar_horario()  # sin horario no se crea ningún archivo
        destino = Path(destino)
        if destino.suffix.lower() != exportador.extension.lower():
            destino = destino.with_name(destino.name + exportador.extension)
        if not destino.parent.is_dir():
            raise ValueError(f"La carpeta de destino no existe: {destino.parent}")

        temporal = destino.with_name(f"{destino.name}.tmp")
        try:
            exportador.exportar(horario, temporal)
            if not temporal.exists() or temporal.stat().st_size == 0:
                raise OSError("No se pudo generar el archivo (resultado vacío).")
            os.replace(temporal, destino)
        except BaseException:
            temporal.unlink(missing_ok=True)
            raise
        return destino

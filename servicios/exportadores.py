"""Exportadores del horario: cada formato es una subclase de ExportadorHorario.

Añadir un formato nuevo (p. ej. HTML) es crear otra subclase y entregársela
al servicio de exportación; nada de lo existente cambia.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from pathlib import Path

from servicios.datos_horario import HorarioExportable
from servicios.lienzos import LienzoPDF, LienzoPNG, MedidorPNG
from servicios.renderizador_horario import ANCHO_PAGINA, RenderizadorCuadricula


class ExportadorHorario(ABC):
    @property
    @abstractmethod
    def nombre(self) -> str:
        """Nombre legible del formato ('PDF')."""

    @property
    @abstractmethod
    def extension(self) -> str:
        """Extensión con punto ('.pdf')."""

    @abstractmethod
    def exportar(self, horario: HorarioExportable, destino: Path) -> None:
        """Escribe el archivo en `destino`."""


class ExportadorPDF(ExportadorHorario):
    """PDF apaisado A4: una página por paralelo, con su cuadrícula semanal."""

    nombre = "PDF"
    extension = ".pdf"
    MARGEN_PAGINA = 20.0

    def exportar(self, horario, destino):
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.pdfgen import canvas

        ancho_p, alto_p = landscape(A4)
        c = canvas.Canvas(str(destino), pagesize=(ancho_p, alto_p))
        c.setTitle(f"Horario {horario.nombre_periodo}")
        c.setAuthor("SCHOS")
        c.setSubject(f"Horario académico del periodo {horario.codigo_periodo}")
        lienzo = LienzoPDF(c, alto_p)
        renderizador = RenderizadorCuadricula(lienzo)
        for paralelo in horario.paralelos:
            pagina = renderizador.componer(horario, paralelo)
            m = self.MARGEN_PAGINA
            escala = min((ancho_p - 2 * m) / pagina.ancho, (alto_p - 2 * m) / pagina.alto)
            origen_x = (ancho_p - pagina.ancho * escala) / 2
            lienzo.configurar(escala, origen_x, m)
            pagina.pintar(lienzo)
            c.showPage()
        c.save()


class ExportadorPNG(ExportadorHorario):
    """Una sola imagen PNG con la cuadrícula de cada paralelo, una debajo de otra."""

    nombre = "PNG"
    extension = ".png"
    ESCALA = 2.0
    SEPARACION = 20.0
    MAX_PIXELES = 40_000_000

    def exportar(self, horario, destino):
        medidor = MedidorPNG(self.ESCALA)
        renderizador = RenderizadorCuadricula(medidor)
        paginas = [renderizador.componer(horario, p) for p in horario.paralelos]
        alto = sum(p.alto for p in paginas) + self.SEPARACION * (len(paginas) - 1)

        escala = self.ESCALA
        if ANCHO_PAGINA * alto * escala ** 2 > self.MAX_PIXELES:  # muchos paralelos: se reduce
            escala = math.sqrt(self.MAX_PIXELES / (ANCHO_PAGINA * alto))
            medidor = MedidorPNG(escala)
            renderizador = RenderizadorCuadricula(medidor)
            paginas = [renderizador.componer(horario, p) for p in horario.paralelos]
            alto = sum(p.alto for p in paginas) + self.SEPARACION * (len(paginas) - 1)

        lienzo = LienzoPNG(ANCHO_PAGINA, alto, medidor)
        y = 0.0
        for pagina in paginas:
            pagina.pintar(lienzo, 0.0, y)
            y += pagina.alto + self.SEPARACION
        lienzo.imagen.save(str(destino), format="PNG")


def exportadores_por_defecto() -> list[ExportadorHorario]:
    return [ExportadorPDF(), ExportadorPNG()]

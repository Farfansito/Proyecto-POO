"""Lienzos concretos: implementan `Lienzo` con ReportLab (PDF) y Pillow (PNG).

Las bibliotecas se importan al usarse, para que el resto del sistema siga
funcionando aunque no estén instaladas (ver requirements.txt).
"""
from __future__ import annotations

from servicios.renderizador_horario import Lienzo, Linea, Medidor, Rect, Texto


class LienzoPDF(Lienzo):
    """Dibuja sobre una página de un `reportlab.pdfgen.canvas.Canvas`.

    Las coordenadas lógicas (origen arriba-izquierda) se escalan con `escala`
    y se desplazan (`origen_x`, `origen_y`) dentro de la página.
    """

    FUENTE = "Helvetica"
    FUENTE_NEGRITA = "Helvetica-Bold"
    ASCENSO = 0.78  # fracción del tamaño entre el borde superior y la línea base

    def __init__(self, canvas, alto_pagina: float, escala: float = 1.0,
                 origen_x: float = 0.0, origen_y: float = 0.0):
        self._c = canvas
        self._alto_pagina = alto_pagina
        self._escala = escala
        self._ox = origen_x
        self._oy = origen_y

    @staticmethod
    def _seguro(texto: str) -> str:
        # Helvetica estándar usa cp1252 (incluye tildes y ñ); lo demás se sustituye
        return texto.encode("cp1252", "replace").decode("cp1252")

    def _fuente(self, negrita: bool) -> str:
        return self.FUENTE_NEGRITA if negrita else self.FUENTE

    def configurar(self, escala: float, origen_x: float, origen_y: float) -> None:
        self._escala, self._ox, self._oy = escala, origen_x, origen_y

    def _px(self, x, dx):
        return self._ox + (x + dx) * self._escala

    def _py(self, y, dy):
        return self._alto_pagina - (self._oy + (y + dy) * self._escala)

    @staticmethod
    def _color(hex_):
        from reportlab.lib.colors import HexColor
        return HexColor(hex_)

    def medir(self, texto, tamano, negrita=False):
        from reportlab.pdfbase.pdfmetrics import stringWidth
        return stringWidth(self._seguro(texto), self._fuente(negrita), tamano)

    def rectangulo(self, r: Rect, dx, dy):
        c = self._c
        c.setLineWidth(r.grosor * self._escala)
        if r.relleno:
            c.setFillColor(self._color(r.relleno))
        if r.borde:
            c.setStrokeColor(self._color(r.borde))
        c.rect(self._px(r.x, dx), self._py(r.y + r.alto, dy), r.ancho * self._escala,
               r.alto * self._escala, stroke=1 if r.borde else 0, fill=1 if r.relleno else 0)

    def linea(self, ln: Linea, dx, dy):
        c = self._c
        c.setStrokeColor(self._color(ln.color))
        c.setLineWidth(ln.grosor * self._escala)
        c.line(self._px(ln.x1, dx), self._py(ln.y1, dy), self._px(ln.x2, dx), self._py(ln.y2, dy))

    def texto(self, t: Texto, dx, dy):
        c = self._c
        c.setFillColor(self._color(t.color))
        c.setFont(self._fuente(t.negrita), t.tamano * self._escala)
        c.drawString(self._px(t.x, dx), self._py(t.y + t.tamano * self.ASCENSO, dy), self._seguro(t.texto))


_FUENTES_REGULAR = ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf", "LiberationSans-Regular.ttf",
                    "Helvetica.ttc", "FreeSans.ttf")
_FUENTES_NEGRITA = ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf",
                    "LiberationSans-Bold.ttf", "FreeSansBold.ttf")


class MedidorPNG(Medidor):
    """Mide texto con las mismas fuentes que usará el lienzo PNG."""

    def __init__(self, escala: float = 2.0):
        self._escala = escala
        self._cache: dict = {}

    def fuente(self, tamano: float, negrita: bool):
        from PIL import ImageFont
        px = max(1, round(tamano * self._escala))
        clave = (px, negrita)
        if clave not in self._cache:
            fuente = None
            for nombre in (_FUENTES_NEGRITA if negrita else _FUENTES_REGULAR):
                try:
                    fuente = ImageFont.truetype(nombre, px)
                    break
                except OSError:
                    continue
            if fuente is None:  # Pillow >= 10.1 trae una fuente vectorial propia
                fuente = ImageFont.load_default(size=px)
            self._cache[clave] = fuente
        return self._cache[clave]

    def medir(self, texto, tamano, negrita=False):
        return self.fuente(tamano, negrita).getlength(texto) / self._escala


class LienzoPNG(Lienzo):
    """Imagen RGB de `ancho` x `alto` unidades lógicas ampliada por `escala`."""

    def __init__(self, ancho: float, alto: float, medidor: MedidorPNG):
        from PIL import Image, ImageDraw
        self._m = medidor
        self._e = medidor._escala
        self.imagen = Image.new("RGB", (max(1, round(ancho * self._e)), max(1, round(alto * self._e))),
                                "#FFFFFF")
        self._d = ImageDraw.Draw(self.imagen)

    def medir(self, texto, tamano, negrita=False):
        return self._m.medir(texto, tamano, negrita)

    def rectangulo(self, r: Rect, dx, dy):
        e = self._e
        x0, y0 = (r.x + dx) * e, (r.y + dy) * e
        self._d.rectangle([x0, y0, x0 + r.ancho * e - 1, y0 + r.alto * e - 1],
                          fill=r.relleno, outline=r.borde,
                          width=max(1, round(r.grosor * e)) if r.borde else 0)

    def linea(self, ln: Linea, dx, dy):
        e = self._e
        self._d.line([(ln.x1 + dx) * e, (ln.y1 + dy) * e, (ln.x2 + dx) * e, (ln.y2 + dy) * e],
                     fill=ln.color, width=max(1, round(ln.grosor * e)))

    def texto(self, t: Texto, dx, dy):
        e = self._e
        self._d.text(((t.x + dx) * e, (t.y + dy) * e), t.texto,
                     font=self._m.fuente(t.tamano, t.negrita), fill=t.color, anchor="la")

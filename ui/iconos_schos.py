"""Iconos vectoriales de SCHOS dibujados con Pillow.

Cada icono se dibuja sobre una cuadrícula lógica de 24x24 con suavizado
(supermuestreo) y se entrega como ``CTkImage`` o como imagen PIL. Así la
interfaz no depende de archivos de iconos externos y todos mantienen el mismo
trazo y proporciones.
"""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

import customtkinter as ctk

_REJILLA = 24
_ESCALA = 12  # supermuestreo por unidad lógica
_CLEAR = (0, 0, 0, 0)


def _rgba(color: str, alfa: int = 255) -> tuple[int, int, int, int]:
    color = color.lstrip("#")
    return (int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16), alfa)


class _Pincel:
    """Dibuja en coordenadas lógicas (0-24) sobre un lienzo supermuestreado."""

    def __init__(self, color: str):
        lado = _REJILLA * _ESCALA
        self.imagen = Image.new("RGBA", (lado, lado), _CLEAR)
        self.d = ImageDraw.Draw(self.imagen)
        self.c = _rgba(color)

    def _p(self, *valores):
        return [v * _ESCALA for v in valores]

    def rect(self, x0, y0, x1, y1, radio=0, relleno=True, grosor=2, borrar=False):
        color = _CLEAR if borrar else self.c
        caja = self._p(x0, y0, x1, y1)
        kwargs = {"fill": color} if relleno else {"outline": color, "width": int(grosor * _ESCALA)}
        if radio:
            self.d.rounded_rectangle(caja, radius=radio * _ESCALA, **kwargs)
        else:
            self.d.rectangle(caja, **kwargs)

    def circulo(self, cx, cy, r, relleno=True, grosor=2, borrar=False, color=None):
        tinta = _CLEAR if borrar else (_rgba(color) if color else self.c)
        caja = self._p(cx - r, cy - r, cx + r, cy + r)
        if relleno:
            self.d.ellipse(caja, fill=tinta)
        else:
            self.d.ellipse(caja, outline=tinta, width=int(grosor * _ESCALA))

    def linea(self, *puntos, grosor=2, borrar=False, color=None):
        tinta = _CLEAR if borrar else (_rgba(color) if color else self.c)
        pts = [(puntos[i] * _ESCALA, puntos[i + 1] * _ESCALA) for i in range(0, len(puntos), 2)]
        ancho = int(grosor * _ESCALA)
        self.d.line(pts, fill=tinta, width=ancho, joint="curve")
        radio = ancho / 2
        for x, y in (pts[0], pts[-1]):  # extremos redondeados
            self.d.ellipse((x - radio, y - radio, x + radio, y + radio), fill=tinta)

    def poligono(self, *puntos, borrar=False, color=None):
        tinta = _CLEAR if borrar else (_rgba(color) if color else self.c)
        pts = [(puntos[i] * _ESCALA, puntos[i + 1] * _ESCALA) for i in range(0, len(puntos), 2)]
        self.d.polygon(pts, fill=tinta)

    def resultado(self, tamano: int) -> Image.Image:
        return self.imagen.resize((tamano, tamano), Image.Resampling.LANCZOS)


# --- definiciones -----------------------------------------------------------

def _inicio(p: _Pincel):
    p.poligono(12, 2.6, 1.8, 11.6, 4.8, 11.6, 4.8, 20.6, 10, 20.6, 10, 14.4, 14, 14.4, 14, 20.6, 19.2, 20.6, 19.2, 11.6, 22.2, 11.6)


def _academico(p: _Pincel):
    p.rect(4.5, 2.5, 20, 21.5, radio=2.6)
    p.rect(2.5, 5, 6.5, 21.5, radio=1.6)
    p.linea(10, 8.2, 16, 8.2, grosor=1.8, borrar=True)
    p.linea(10, 12, 14.5, 12, grosor=1.8, borrar=True)


def _persona(p: _Pincel, cx=12, escala=1.0):
    p.circulo(cx, 7.6, 4 * escala)
    p.d.pieslice(
        p._p(cx - 8 * escala, 14.2, cx + 8 * escala, 30),
        180,
        360,
        fill=p.c,
    )


def _personas(p: _Pincel):
    p.circulo(9, 8, 3.7)
    p.d.pieslice(p._p(1.5, 14, 16.5, 29), 180, 360, fill=p.c)
    p.circulo(17.4, 9, 3, relleno=True, color=None)
    p.d.pieslice(p._p(12.5, 15, 23.5, 27), 180, 360, fill=p.c)
    p.circulo(9, 8, 4.7, relleno=False, grosor=1.0, borrar=True)


def _usuario(p: _Pincel):
    _persona(p)


def _planificacion(p: _Pincel):
    p.rect(2.8, 4.6, 21.2, 21.6, radio=3)
    p.rect(2.8, 4.6, 21.2, 9, radio=0)
    for fila, y in enumerate((11.4, 16.2)):
        for x in (5.7, 10.5, 15.3):
            p.rect(x, y, x + 3, y + 3, radio=0.8, borrar=True)
    p.linea(8, 2.2, 8, 6.6, grosor=2.2)
    p.linea(16, 2.2, 16, 6.6, grosor=2.2)


def _matricula(p: _Pincel):
    p.rect(4.2, 3.8, 19.8, 22, radio=2.6)
    p.rect(8.5, 1.6, 15.5, 6, radio=1.6)
    p.rect(9.8, 2.9, 14.2, 4.4, radio=0.7, borrar=True)
    p.linea(8.4, 13.4, 11, 16, 15.8, 10.6, grosor=2.2, borrar=True)


def _exportar(p: _Pincel):
    p.linea(12, 3.5, 12, 15.2, grosor=2.4)
    p.linea(7, 10.8, 12, 15.8, 17, 10.8, grosor=2.4)
    p.linea(4.6, 15.5, 4.6, 20.4, 19.4, 20.4, 19.4, 15.5, grosor=2.4)


def _salir(p: _Pincel):
    p.linea(10, 3.6, 4.6, 3.6, 4.6, 20.4, 10, 20.4, grosor=2.2)
    p.linea(9.5, 12, 20, 12, grosor=2.4)
    p.linea(15.6, 7.6, 20, 12, 15.6, 16.4, grosor=2.4)


def _codigo(p: _Pincel):
    p.linea(8, 6.6, 2.8, 12, 8, 17.4, grosor=2.4)
    p.linea(16, 6.6, 21.2, 12, 16, 17.4, grosor=2.4)
    p.linea(13.6, 4.6, 10.4, 19.4, grosor=2.2)


def _aulas(p: _Pincel):
    p.rect(3.6, 2.6, 20.4, 21.4, radio=2.4)
    for x in (7, 14):
        for y in (5.6, 10.2):
            p.rect(x, y, x + 3, y + 3, radio=0.7, borrar=True)
    p.rect(9.6, 15.6, 14.4, 21.4, radio=0.6, borrar=True)


def _asignaturas(p: _Pincel):
    p.circulo(12, 5.2, 3.2)
    p.circulo(4.8, 19, 3)
    p.circulo(12, 19, 3)
    p.circulo(19.2, 19, 3)
    p.linea(12, 8, 12, 16, grosor=2)
    p.linea(4.8, 16, 4.8, 12.2, 19.2, 12.2, 19.2, 16, grosor=2)


def _chevron(p: _Pincel):
    p.linea(9, 5, 16, 12, 9, 19, grosor=2.8)


def _flecha(p: _Pincel):
    p.linea(4.5, 12, 19.5, 12, grosor=2.6)
    p.linea(13.5, 6, 19.5, 12, 13.5, 18, grosor=2.6)


def _editar(p: _Pincel):
    p.poligono(3.4, 20.6, 4.4, 15.4, 15.6, 4.2, 19.8, 8.4, 8.6, 19.6)
    p.poligono(17, 2.8, 18.4, 1.6, 22.4, 5.6, 21.2, 7)
    p.linea(13.2, 6.6, 17.4, 10.8, grosor=1.4, borrar=True)


def _play(p: _Pincel):
    p.poligono(6.4, 3.6, 20.4, 12, 6.4, 20.4)


def _reloj(p: _Pincel):
    p.circulo(12, 12, 9.4, relleno=False, grosor=2.4)
    p.linea(12, 6.6, 12, 12.2, 16.2, 14.6, grosor=2.2)


def _grafica(p: _Pincel):
    p.rect(3.4, 12.4, 7.6, 21, radio=1.2)
    p.rect(9.9, 3.4, 14.1, 21, radio=1.2)
    p.rect(16.4, 8, 20.6, 21, radio=1.2)


def _documento(p: _Pincel):
    p.rect(4, 2.4, 17.6, 21.6, radio=2.4, relleno=False, grosor=1.7)
    p.linea(8, 8, 13.6, 8, grosor=1.6)
    p.linea(8, 12, 12, 12, grosor=1.6)
    p.circulo(15.8, 16.6, 4.3, relleno=False, grosor=1.9)
    p.linea(19, 19.8, 22, 22.6, grosor=2.2)


def _guardar(p: _Pincel):
    p.rect(3, 3, 21, 21, radio=2.8)
    p.rect(7.4, 3, 16.6, 8.4, radio=0, borrar=True)
    p.rect(7, 13, 17, 21, radio=0, borrar=True)
    p.rect(13, 4.4, 15.2, 7, radio=0.4)


def _mas(p: _Pincel):
    p.linea(12, 4.6, 12, 19.4, grosor=2.6)
    p.linea(4.6, 12, 19.4, 12, grosor=2.6)


def _check(p: _Pincel):
    p.linea(4.4, 12.6, 9.6, 17.6, 19.6, 6.8, grosor=2.8)


def _lista(p: _Pincel):
    for y in (6, 12, 18):
        p.circulo(4.8, y, 1.5)
        p.linea(9, y, 20.4, y, grosor=2)


def _filtro(p: _Pincel):
    p.poligono(3, 4.6, 21, 4.6, 14, 13.2, 14, 20.4, 10, 18.4, 10, 13.2)


_ICONOS = {
    "inicio": _inicio,
    "academico": _academico,
    "personas": _personas,
    "personas_aulas": _personas,
    "usuario": _usuario,
    "planificacion": _planificacion,
    "matricula": _matricula,
    "exportar": _exportar,
    "salir": _salir,
    "codigo": _codigo,
    "aulas": _aulas,
    "asignaturas": _asignaturas,
    "paralelos": _planificacion,
    "chevron": _chevron,
    "flecha": _flecha,
    "editar": _editar,
    "play": _play,
    "reloj": _reloj,
    "grafica": _grafica,
    "documento": _documento,
    "guardar": _guardar,
    "mas": _mas,
    "check": _check,
    "lista": _lista,
    "filtro": _filtro,
}


@lru_cache(maxsize=256)
def imagen_icono(nombre: str, tamano: int = 20, color: str = "#FFFFFF") -> Image.Image:
    """Devuelve el icono como imagen RGBA de ``tamano`` píxeles de lado."""
    if nombre not in _ICONOS:
        raise KeyError(f"Icono desconocido: {nombre}")
    pincel = _Pincel(color)
    _ICONOS[nombre](pincel)
    return pincel.resultado(tamano * 3)


@lru_cache(maxsize=256)
def icono(nombre: str, tamano: int = 20, color: str = "#FFFFFF") -> ctk.CTkImage:
    """Icono listo para usar en botones y etiquetas de CustomTkinter."""
    imagen = imagen_icono(nombre, tamano, color)
    return ctk.CTkImage(light_image=imagen, dark_image=imagen, size=(tamano, tamano))


@lru_cache(maxsize=32)
def icono_estado(tipo: str, tamano: int = 44) -> ctk.CTkImage:
    """Icono circular de color para los cuadros de diálogo (info/ok/aviso/error/pregunta)."""
    colores = {
        "info": "#2B6FDB",
        "ok": "#16A34A",
        "aviso": "#F59E0B",
        "error": "#DC2626",
        "pregunta": "#2B6FDB",
    }
    lado = tamano * 4
    imagen = Image.new("RGBA", (lado, lado), _CLEAR)
    d = ImageDraw.Draw(imagen)
    d.ellipse((0, 0, lado - 1, lado - 1), fill=_rgba(colores[tipo]))
    blanco = (255, 255, 255, 255)
    u = lado / 24
    ancho = int(2.6 * u)

    def linea(*pts):
        puntos = [(pts[i] * u, pts[i + 1] * u) for i in range(0, len(pts), 2)]
        d.line(puntos, fill=blanco, width=ancho, joint="curve")
        for x, y in (puntos[0], puntos[-1]):
            d.ellipse((x - ancho / 2, y - ancho / 2, x + ancho / 2, y + ancho / 2), fill=blanco)

    def punto(x, y, r=1.5):
        d.ellipse(((x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u), fill=blanco)

    if tipo == "ok":
        linea(7, 12.4, 10.6, 16, 17.4, 8.4)
    elif tipo == "error":
        linea(8, 8, 16, 16)
        linea(16, 8, 8, 16)
    elif tipo == "aviso":
        linea(12, 6.2, 12, 13.2)
        punto(12, 17.2)
    elif tipo == "pregunta":
        linea(9, 9.4, 9.6, 7.6, 12, 6.8, 14.4, 7.6, 15, 9.6, 12, 12.6, 12, 13.6)
        punto(12, 17.4)
    else:
        linea(12, 11, 12, 17.4)
        punto(12, 6.8)
    imagen = imagen.resize((tamano * 3, tamano * 3), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=imagen, dark_image=imagen, size=(tamano, tamano))


@lru_cache(maxsize=4)
def decoracion_campus(ancho: int = 220, alto: int = 110, color: str = "#2A5DA8") -> ctk.CTkImage:
    """Silueta de edificio institucional para la cabecera del panel."""
    k = 4
    imagen = Image.new("RGBA", (ancho * k, alto * k), _CLEAR)
    d = ImageDraw.Draw(imagen)
    tinta = _rgba(color)
    u = ancho * k / 220
    cx = ancho * k / 2
    ancho_linea = max(2, int(2.4 * u))
    # frontón
    d.polygon([(cx - 70 * u, 44 * u), (cx, 12 * u), (cx + 70 * u, 44 * u)], outline=tinta, width=ancho_linea)
    d.line([(cx, 12 * u), (cx, 4 * u)], fill=tinta, width=ancho_linea)
    d.rectangle((cx - 4 * u, 3 * u, cx + 10 * u, 9 * u), outline=tinta, width=ancho_linea)
    # cuerpo central
    d.rectangle((cx - 58 * u, 46 * u, cx + 58 * u, 98 * u), outline=tinta, width=ancho_linea)
    for fila in range(2):
        for col in range(4):
            x = cx - 46 * u + col * 26 * u
            y = 56 * u + fila * 20 * u
            d.rectangle((x, y, x + 14 * u, y + 11 * u), outline=tinta, width=max(2, int(1.8 * u)))
    # alas
    for lado in (-1, 1):
        x0 = cx + lado * 58 * u
        x1 = cx + lado * 98 * u
        d.rectangle((min(x0, x1), 66 * u, max(x0, x1), 98 * u), outline=tinta, width=ancho_linea)
        for col in range(2):
            x = cx + lado * (66 + col * 18) * u
            d.rectangle((x - 5 * u, 76 * u, x + 5 * u, 88 * u), outline=tinta, width=max(2, int(1.6 * u)))
    d.line([(cx - 104 * u, 98 * u), (cx + 104 * u, 98 * u)], fill=tinta, width=ancho_linea)
    imagen = imagen.resize((ancho * 3, alto * 3), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=imagen, dark_image=imagen, size=(ancho, alto))

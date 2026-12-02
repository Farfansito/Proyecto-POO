"""Diseño visual del horario: una cuadrícula semanal por paralelo.

El renderizador no dibuja: calcula una `Pagina` (lista de órdenes de
dibujo en unidades lógicas) usando solo un `Medidor` de texto. Cada formato
(PDF, PNG) pinta esa misma página con su propio lienzo, de modo que todos
se ven igual.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass

from configuracion import DIAS

ANCHO_PAGINA = 1200.0
MARGEN = 30.0

NEGRO = "#1B1B1B"
GRIS = "#5F6670"
LINEA = "#C8CCD2"
ENCABEZADO = "#2F4B7C"
BLANCO = "#FFFFFF"
COLORES_SESION = {  # tipo de sesión -> (relleno, borde)
    "TEORIA": ("#DCEBFA", "#4A86C5"),
    "PRACTICA": ("#DDF3DF", "#4C9A52"),
}
COLOR_SESION_OTRA = ("#F3E7D3", "#B58A3E")

NOMBRES_DIA = {"MIERCOLES": "Miércoles", "SABADO": "Sábado"}
NOMBRES_SESION = {"TEORIA": "Teoría", "PRACTICA": "Práctica"}


def nombre_dia(dia: str) -> str:
    return NOMBRES_DIA.get(dia, dia.capitalize())


def nombre_sesion(tipo: str) -> str:
    return NOMBRES_SESION.get(tipo, tipo.capitalize())


class Medidor(ABC):
    @abstractmethod
    def medir(self, texto: str, tamano: float, negrita: bool = False) -> float:
        """Ancho del texto, en unidades lógicas."""


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    ancho: float
    alto: float
    relleno: str | None = None
    borde: str | None = None
    grosor: float = 1.0


@dataclass(frozen=True)
class Linea:
    x1: float
    y1: float
    x2: float
    y2: float
    color: str = LINEA
    grosor: float = 1.0


@dataclass(frozen=True)
class Texto:
    x: float
    y: float  # borde superior de la línea de texto
    texto: str
    tamano: float
    negrita: bool = False
    color: str = NEGRO


class Lienzo(Medidor):
    """Superficie de dibujo; PDF y PNG la implementan."""

    @abstractmethod
    def rectangulo(self, r: Rect, dx: float, dy: float) -> None: ...

    @abstractmethod
    def linea(self, ln: Linea, dx: float, dy: float) -> None: ...

    @abstractmethod
    def texto(self, t: Texto, dx: float, dy: float) -> None: ...


@dataclass(frozen=True)
class Pagina:
    ancho: float
    alto: float
    comandos: tuple

    def pintar(self, lienzo: Lienzo, dx: float = 0.0, dy: float = 0.0) -> None:
        for c in self.comandos:
            if isinstance(c, Rect):
                lienzo.rectangulo(c, dx, dy)
            elif isinstance(c, Linea):
                lienzo.linea(c, dx, dy)
            else:
                lienzo.texto(c, dx, dy)


def _minutos(hora) -> int:
    return hora.hour * 60 + hora.minute


def _hhmm(hora) -> str:
    return f"{hora:%H:%M}"


def envolver(medidor: Medidor, texto: str, ancho: float, tamano: float, negrita: bool = False) -> list[str]:
    """Parte el texto en líneas que caben en `ancho`; nunca descarta caracteres."""
    lineas: list[str] = []
    actual = ""
    for palabra in texto.split():
        while medidor.medir(palabra, tamano, negrita) > ancho and len(palabra) > 1:
            # palabra más ancha que la celda: se parte por caracteres
            corte = len(palabra) - 1
            while corte > 1 and medidor.medir(palabra[:corte], tamano, negrita) > ancho:
                corte -= 1
            if actual:
                lineas.append(actual)
                actual = ""
            lineas.append(palabra[:corte])
            palabra = palabra[corte:]
        prueba = f"{actual} {palabra}".strip()
        if actual and medidor.medir(prueba, tamano, negrita) > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = prueba
    if actual:
        lineas.append(actual)
    return lineas or [""]


class RenderizadorCuadricula:
    TAM_TITULO = 24
    TAM_SUBTITULO = 16
    TAM_META = 11
    TAM_CABECERA = 14
    TAM_CELDA = 12
    INTERLINEA = 1.25
    RELLENO = 6.0
    ANCHO_HORAS = 70.0
    ALTO_CABECERA = 34.0
    MINUTO_BASE = 1.5  # unidades por minuto (90 por hora) si el contenido cabe

    def __init__(self, medidor: Medidor, dias=DIAS):
        self._m = medidor
        self._dias = tuple(dias)

    # ---- API
    def componer(self, horario, paralelo) -> Pagina:
        cmds: list = []
        ancho_util = ANCHO_PAGINA - 2 * MARGEN
        y = MARGEN

        y = self._encabezado(cmds, y, ancho_util, horario, paralelo)

        ancho_col = (ancho_util - self.ANCHO_HORAS) / len(self._dias)
        x_grid = MARGEN + self.ANCHO_HORAS
        por_dia = {d: [b for b in paralelo.bloques if b.dia == d] for d in self._dias}

        # carriles por día (solo hay más de uno si dos bloques se solapan)
        carriles = {d: self._asignar_carriles(bs) for d, bs in por_dia.items()}
        contenido = {}
        for d, bs in por_dia.items():
            n = max((c for c in carriles[d].values()), default=0) + 1
            ancho_bloque = ancho_col / n - 4
            for b in bs:
                contenido[id(b)] = self._lineas_bloque(b, ancho_bloque - 2 * self.RELLENO)

        minutos = [(_minutos(b.hora_inicio), _minutos(b.hora_fin)) for b in paralelo.bloques]
        t0 = (min(i for i, _ in minutos) // 60) * 60
        t1 = math.ceil(max(f for _, f in minutos) / 60) * 60

        # escala vertical: la mayor entre la base y la que necesita el bloque con más texto
        ppm = self.MINUTO_BASE
        for b in paralelo.bloques:
            dur = _minutos(b.hora_fin) - _minutos(b.hora_inicio)
            ppm = max(ppm, self._alto_necesario(contenido[id(b)]) / dur)

        y_cab = y
        cmds.append(Rect(x_grid, y_cab, ancho_col * len(self._dias), self.ALTO_CABECERA, ENCABEZADO))
        cmds.append(Rect(MARGEN, y_cab, self.ANCHO_HORAS, self.ALTO_CABECERA, ENCABEZADO))
        cmds.append(self._centrado("Hora", MARGEN, self.ANCHO_HORAS, y_cab, self.TAM_CABECERA, BLANCO))
        for i, d in enumerate(self._dias):
            cmds.append(self._centrado(nombre_dia(d), x_grid + i * ancho_col, ancho_col,
                                       y_cab, self.TAM_CABECERA, BLANCO))
        y_top = y_cab + self.ALTO_CABECERA
        alto_grid = (t1 - t0) * ppm

        # marco, líneas horarias y etiquetas
        cmds.append(Rect(x_grid, y_top, ancho_col * len(self._dias), alto_grid, BLANCO, LINEA))
        cmds.append(Rect(MARGEN, y_top, self.ANCHO_HORAS, alto_grid, "#F2F4F7", LINEA))
        for minuto in range(t0, t1 + 1, 60):
            yy = y_top + (minuto - t0) * ppm
            cmds.append(Linea(x_grid, yy, x_grid + ancho_col * len(self._dias), yy))
            if minuto < t1:
                cmds.append(Texto(MARGEN + 8, yy + 4, f"{minuto // 60:02d}:00", self.TAM_CELDA, True, GRIS))
        for i in range(1, len(self._dias)):
            xx = x_grid + i * ancho_col
            cmds.append(Linea(xx, y_top, xx, y_top + alto_grid))

        # bloques
        for i, d in enumerate(self._dias):
            n = max((c for c in carriles[d].values()), default=0) + 1
            ancho_bloque = ancho_col / n - 4
            for b in por_dia[d]:
                carril = carriles[d][id(b)]
                bx = x_grid + i * ancho_col + 2 + carril * (ancho_col / n)
                by = y_top + (_minutos(b.hora_inicio) - t0) * ppm + 1
                bh = (_minutos(b.hora_fin) - _minutos(b.hora_inicio)) * ppm - 2
                relleno, borde = COLORES_SESION.get(b.tipo_sesion, COLOR_SESION_OTRA)
                cmds.append(Rect(bx, by, ancho_bloque, bh, relleno, borde, 1.5))
                ty = by + self.RELLENO
                for texto, negrita in contenido[id(b)]:
                    cmds.append(Texto(bx + self.RELLENO, ty, texto, self.TAM_CELDA, negrita, NEGRO))
                    ty += self.TAM_CELDA * self.INTERLINEA

        y = y_top + alto_grid + 18
        y = self._leyenda(cmds, y, paralelo)
        return Pagina(ANCHO_PAGINA, y + MARGEN - 10, tuple(cmds))

    # ---- piezas
    def _encabezado(self, cmds, y, ancho_util, horario, paralelo) -> float:
        titulo = f"Horario académico · {horario.nombre_periodo}"
        for linea in envolver(self._m, titulo, ancho_util, self.TAM_TITULO, True):
            cmds.append(Texto(MARGEN, y, linea, self.TAM_TITULO, True, ENCABEZADO))
            y += self.TAM_TITULO * self.INTERLINEA
        sub = f"Paralelo {paralelo.codigo} · Jornada {paralelo.jornada} · Nivel {paralelo.nivel}"
        for linea in envolver(self._m, sub, ancho_util, self.TAM_SUBTITULO, True):
            cmds.append(Texto(MARGEN, y, linea, self.TAM_SUBTITULO, True, NEGRO))
            y += self.TAM_SUBTITULO * self.INTERLINEA
        n = len(paralelo.bloques)
        meta = (f"{n} bloque{'s' if n != 1 else ''} · "
                f"Generado el {horario.generado:%Y-%m-%d %H:%M}")
        cmds.append(Texto(MARGEN, y + 2, meta, self.TAM_META, False, GRIS))
        return y + self.TAM_META * self.INTERLINEA + 14

    def _centrado(self, texto, x, ancho, y, tamano, color) -> Texto:
        w = self._m.medir(texto, tamano, True)
        return Texto(x + (ancho - w) / 2, y + (self.ALTO_CABECERA - tamano * 1.1) / 2, texto, tamano, True, color)

    def _lineas_bloque(self, b, ancho) -> list[tuple[str, bool]]:
        t = self.TAM_CELDA
        out = [(l, True) for l in envolver(self._m, b.asignatura, ancho, t, True)]
        out += [(l, False) for l in envolver(self._m, f"Docente: {b.docente}", ancho, t)]
        out += [(l, False) for l in envolver(self._m, f"Aula: {b.aula} ({b.tipo_aula})", ancho, t)]
        out += [(l, False) for l in envolver(
            self._m, f"{nombre_sesion(b.tipo_sesion)} · {_hhmm(b.hora_inicio)}-{_hhmm(b.hora_fin)}", ancho, t)]
        return out

    def _alto_necesario(self, lineas) -> float:
        return 2 * self.RELLENO + len(lineas) * self.TAM_CELDA * self.INTERLINEA

    @staticmethod
    def _asignar_carriles(bloques) -> dict[int, int]:
        fin_por_carril: list[int] = []
        carriles: dict[int, int] = {}
        for b in sorted(bloques, key=lambda x: (x.hora_inicio, x.hora_fin)):
            ini, fin = _minutos(b.hora_inicio), _minutos(b.hora_fin)
            for i, f in enumerate(fin_por_carril):
                if f <= ini:
                    fin_por_carril[i] = fin
                    carriles[id(b)] = i
                    break
            else:
                fin_por_carril.append(fin)
                carriles[id(b)] = len(fin_por_carril) - 1
        return carriles

    def _leyenda(self, cmds, y, paralelo) -> float:
        x = MARGEN
        tipos = sorted({b.tipo_sesion for b in paralelo.bloques}, reverse=True)  # Teoría, Práctica
        for tipo in tipos:
            relleno, borde = COLORES_SESION.get(tipo, COLOR_SESION_OTRA)
            cmds.append(Rect(x, y, 16, 16, relleno, borde, 1.5))
            etiqueta = nombre_sesion(tipo)
            cmds.append(Texto(x + 24, y + 1, etiqueta, self.TAM_CELDA, False, NEGRO))
            x += 24 + self._m.medir(etiqueta, self.TAM_CELDA) + 30
        return y + 20

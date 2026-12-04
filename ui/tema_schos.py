"""Tema visual y componentes reutilizables de SCHOS (CustomTkinter).

Todos los colores, tipografías y componentes de la interfaz se centralizan
aquí para que cada pantalla comparta el mismo lenguaje visual.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk as tkinter_ttk

import customtkinter as ctk

from ui.iconos_schos import icono

# --- Paleta (derivada del logotipo: azul marino #082954 y azul #266EDD) -------
NAVY = "#0A2647"
NAVY_2 = "#12376A"
NAVY_HOVER = "#173F77"
BLUE = "#1F63D6"
BLUE_HOVER = "#184FB0"
BLUE_SOFT = "#E7F0FD"
BLUE_SOFT_HOVER = "#D5E5FB"
PALE_BLUE = BLUE_SOFT
INK = "#0F2142"
MUTED = "#5F6F89"
WHITE = "#FFFFFF"
BORDER = "#DDE6F2"
CANVAS = "#F1F5FB"
ROW_ALT = "#F6F9FE"
TABLE_HEAD = "#DCE8F8"
TABLE_HEAD_INK = "#1E3A66"
GREEN = "#14804F"
GREEN_SOFT = "#E4F6EC"
AMBER = "#B26A00"
AMBER_SOFT = "#FFF3DC"
RED = "#C0392B"
RED_SOFT = "#FDECEA"
SIDEBAR_TEXT = "#D3DFEF"
SIDEBAR_MUTED = "#8FA6C4"
SIDEBAR_LINE = "#264A7A"

# Colores diferenciados para tarjetas estadísticas: (fondo, fondo del icono, icono)
ACENTOS = {
    "azul": ("#F1F7FF", "#DCEAFF", "#2563EB"),
    "verde": ("#EEFAF4", "#D3F2E3", "#12946A"),
    "morado": ("#F6F2FF", "#E6DDFF", "#6D3FD8"),
    "naranja": ("#FFF7EC", "#FFE5C7", "#EE7A12"),
}

# --- Tipografía --------------------------------------------------------------
FUENTE = "Segoe UI"
F_TITULO = (FUENTE, 22, "bold")
F_SUBTITULO = (FUENTE, 12)
F_SECCION = (FUENTE, 15, "bold")
F_TEXTO = (FUENTE, 12)
F_PEQUENO = (FUENTE, 11)
F_ETIQUETA = (FUENTE, 11, "bold")
F_BOTON = (FUENTE, 12, "bold")
F_METRICA = (FUENTE, 30, "bold")

RADIO_TARJETA = 16
RADIO_CONTROL = 10


def iniciar_tema() -> None:
    """Fija el aspecto claro para todas las pantallas."""
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")


class RoundedFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        style = kwargs.pop("style", "")
        kwargs.pop("padding", None)
        background = kwargs.pop("background", kwargs.pop("bg", None))
        if background is not None:
            kwargs.setdefault("fg_color", background)
        if style == "Card.TFrame":
            kwargs.setdefault("fg_color", WHITE)
            kwargs.setdefault("corner_radius", 10)
        else:
            kwargs.setdefault("fg_color", "transparent")
            kwargs.setdefault("corner_radius", 0)
        super().__init__(master, **kwargs)


class RoundedLabel(ctk.CTkLabel):
    _STYLES = {
        "TLabel": (INK, F_TEXTO),
        "Card.TLabel": (INK, F_TEXTO),
        "Muted.TLabel": (MUTED, F_SUBTITULO),
        "CardMuted.TLabel": (MUTED, F_PEQUENO),
        "Field.TLabel": (INK, F_ETIQUETA),
        "Title.TLabel": (INK, F_TITULO),
        "CardTitle.TLabel": (INK, F_SECCION),
        "Metric.TLabel": (INK, F_METRICA),
    }

    def __init__(self, master, **kwargs):
        style = kwargs.pop("style", "TLabel")
        color, font = self._STYLES.get(style, self._STYLES["TLabel"])
        foreground = kwargs.pop("foreground", kwargs.pop("fg", None))
        background = kwargs.pop("background", kwargs.pop("bg", "transparent"))
        kwargs.setdefault("text_color", foreground or color)
        kwargs.setdefault("fg_color", background)
        kwargs.setdefault("font", font)
        kwargs.setdefault("anchor", "w")
        super().__init__(master, **kwargs)


class RoundedButton(ctk.CTkButton):
    """Botón con variantes: Primary, Secondary, Ghost y Danger."""

    _VARIANTES = {
        "Primary.TButton": (BLUE, BLUE_HOVER, WHITE),
        "Secondary.TButton": (BLUE_SOFT, BLUE_SOFT_HOVER, BLUE),
        "Ghost.TButton": ("transparent", BLUE_SOFT, BLUE),
        "Danger.TButton": (RED_SOFT, "#F9D5D1", RED),
    }

    def __init__(self, master, **kwargs):
        style = kwargs.pop("style", "Secondary.TButton")
        kwargs.pop("padding", None)
        fondo, hover, texto = self._VARIANTES.get(style, self._VARIANTES["Secondary.TButton"])
        kwargs.setdefault("fg_color", fondo)
        kwargs.setdefault("hover_color", hover)
        kwargs.setdefault("text_color", texto)
        kwargs.setdefault("text_color_disabled", "#9AA9C0")
        kwargs.setdefault("height", 40)
        kwargs.setdefault("corner_radius", RADIO_CONTROL)
        kwargs.setdefault("font", F_BOTON)
        kwargs.setdefault("cursor", "hand2")
        if kwargs.get("image") is not None:
            kwargs.setdefault("compound", "left")
        super().__init__(master, **kwargs)


class RoundedEntry(ctk.CTkEntry):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("height", 40)
        kwargs.setdefault("corner_radius", RADIO_CONTROL)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", BORDER)
        kwargs.setdefault("fg_color", "#FBFCFE")
        kwargs.setdefault("text_color", INK)
        kwargs.setdefault("font", F_TEXTO)
        super().__init__(master, **kwargs)


class RoundedComboBox(ctk.CTkComboBox):
    """Combo con tema SCHOS y soporte explícito de ``<<ComboboxSelected>>``."""

    def __init__(self, master, **kwargs):
        self._selected_handlers = []
        self._selection_callback = kwargs.pop("command", None)
        if "textvariable" in kwargs:
            kwargs["variable"] = kwargs.pop("textvariable")
        kwargs.setdefault("height", 40)
        kwargs.setdefault("corner_radius", RADIO_CONTROL)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", BORDER)
        kwargs.setdefault("fg_color", "#FBFCFE")
        kwargs.setdefault("text_color", INK)
        kwargs.setdefault("button_color", BLUE_SOFT)
        kwargs.setdefault("button_hover_color", BLUE_SOFT_HOVER)
        kwargs.setdefault("dropdown_fg_color", WHITE)
        kwargs.setdefault("dropdown_text_color", INK)
        kwargs.setdefault("dropdown_hover_color", BLUE_SOFT)
        kwargs.setdefault("font", F_TEXTO)
        kwargs.setdefault("dropdown_font", F_TEXTO)
        kwargs["command"] = self._selection_changed
        super().__init__(master, **kwargs)

    def bind(self, sequence=None, command=None, add=True):
        if sequence == "<<ComboboxSelected>>":
            self._selected_handlers.append(command)
            return None
        return super().bind(sequence, command, add)

    def _selection_changed(self, value):
        for manejador in list(self._selected_handlers):
            manejador(None)
        if self._selection_callback:
            self._selection_callback(value)


class RoundedScrollbar(ctk.CTkScrollbar):
    def __init__(self, master, **kwargs):
        orientation = kwargs.pop("orient", kwargs.pop("orientation", "vertical"))
        kwargs.setdefault("orientation", orientation)
        kwargs.setdefault("button_color", "#C7D6EA")
        kwargs.setdefault("button_hover_color", "#9FB5D0")
        super().__init__(master, **kwargs)


SCROLLBAR_ANCHO = 16  # ancho de la barra de CTkScrollableFrame (en píxeles)


class SCHOSTable(ctk.CTkFrame):
    """Tabla con cabecera personalizada, filas alternadas y estado vacío.

    Mantiene la interfaz mínima de ``ttk.Treeview`` usada por las pantallas
    (``heading``, ``column``, ``insert``). Por defecto crece con su contenido y
    la página hace el desplazamiento; con ``scroll=True`` usa altura fija y
    desplazamiento propio (útil en ventanas emergentes).

    Con ``seleccionable=True`` cada fila se puede elegir con un clic (una sola a
    la vez): ``selection()`` devuelve su ``iid``, ``item(iid, "values")`` sus
    valores y ``al_seleccionar(callback)`` avisa de cada cambio.
    """

    def __init__(self, master, columns, height=240, show=None, scroll=False,
                 vacio="Sin registros todavía.", seleccionable=False, **kwargs):
        super().__init__(
            master,
            fg_color=WHITE,
            border_color=BORDER,
            border_width=1,
            corner_radius=12,
            **kwargs,
        )
        self._columns = tuple(columns)
        self._titles = {column: column for column in self._columns}
        self._weights = {column: 1 for column in self._columns}
        self._rows = 0
        self._vacio_texto = vacio
        self._vacio = None
        self._seleccionable = seleccionable
        self._filas = {}          # iid -> (fila, color base)
        self._valores = {}        # iid -> valores de la fila
        self._seleccionada = None
        self._al_seleccionar = None
        self._header = ctk.CTkFrame(self, fg_color=TABLE_HEAD, corner_radius=10, height=40)
        # Con desplazamiento propio, la cabecera reserva el ancho de la barra
        # vertical para que sus columnas queden alineadas con las filas.
        self._header.pack(fill="x", padx=(6, 6 + (SCROLLBAR_ANCHO if scroll else 0)), pady=(6, 2))
        if scroll:
            self.configure(height=height)
            self.pack_propagate(False)
            self._body = ctk.CTkScrollableFrame(
                self,
                fg_color=WHITE,
                corner_radius=0,
                scrollbar_button_color="#C7D6EA",
                scrollbar_button_hover_color="#9FB5D0",
            )
        else:
            self._body = ctk.CTkFrame(self, fg_color=WHITE, corner_radius=0)
        self._body.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self._render_header()
        self._mostrar_vacio()

    # -- API compatible con Treeview ------------------------------------------
    def heading(self, column, text=None, **_kwargs):
        if text is not None:
            self._titles[column] = text
            self._render_header()

    def column(self, column, width=None, minwidth=None, anchor=None, **_kwargs):
        if width is not None:
            self._weights[column] = max(1, round(max(width, minwidth or 0) / 60))
            self._render_header()

    def insert(self, _parent, _index, values=(), **_kwargs):
        self._ocultar_vacio()
        color = WHITE if self._rows % 2 == 0 else ROW_ALT
        iid = str(_kwargs.get("iid", self._rows))
        fila = ctk.CTkFrame(self._body, fg_color=color, corner_radius=8)
        fila.pack(fill="x", pady=1)
        partes = [fila]
        for indice, column in enumerate(self._columns):
            fila.grid_columnconfigure(indice, weight=self._weights[column], uniform="col")
            valor = values[indice] if indice < len(values) else ""
            etiqueta = ctk.CTkLabel(
                fila,
                text=str(valor),
                text_color=INK,
                fg_color="transparent",
                font=F_PEQUENO,
                anchor="w",
                justify="left",
                wraplength=240,
            )
            etiqueta.grid(row=0, column=indice, sticky="ew", padx=(14 if indice == 0 else 8, 8), pady=10)
            partes.append(etiqueta)
        self._valores[iid] = tuple(values)
        if self._seleccionable:
            self._filas[iid] = (fila, color)
            for parte in partes:
                parte.bind("<Button-1>", lambda _evento, i=iid: self.selection_set(i))
                try:
                    tk.Misc.configure(parte, cursor="hand2")
                except tk.TclError:
                    pass
        self._rows += 1
        return iid

    def selection(self):
        return (self._seleccionada,) if self._seleccionada is not None else ()

    def selection_set(self, iid):
        iid = str(iid)
        if iid not in self._filas:
            return
        if self._seleccionada in self._filas:
            self._pintar(self._seleccionada, False)
        self._seleccionada = iid
        self._pintar(iid, True)
        if self._al_seleccionar is not None:
            self._al_seleccionar(iid)

    def selection_clear(self):
        if self._seleccionada in self._filas:
            self._pintar(self._seleccionada, False)
        self._seleccionada = None
        if self._al_seleccionar is not None:
            self._al_seleccionar(None)

    def item(self, iid, option=None):
        valores = self._valores[str(iid)]
        return valores if option in (None, "values") else None

    def al_seleccionar(self, callback):
        """Registra ``callback(iid)``; recibe ``None`` si se limpia la selección."""
        self._al_seleccionar = callback

    def yview(self, *args):
        canvas = getattr(self._body, "_parent_canvas", None)
        if canvas is not None:
            canvas.yview(*args)

    # -- interno ----------------------------------------------------------------
    def _render_header(self):
        for hijo in self._header.winfo_children():
            hijo.destroy()
        for indice, column in enumerate(self._columns):
            self._header.grid_columnconfigure(indice, weight=self._weights[column], uniform="col")
            ctk.CTkLabel(
                self._header,
                text=self._titles[column],
                text_color=TABLE_HEAD_INK,
                fg_color="transparent",
                font=F_ETIQUETA,
                anchor="w",
            ).grid(row=0, column=indice, sticky="ew", padx=(14 if indice == 0 else 8, 8), pady=9)

    def _pintar(self, iid, seleccionada):
        fila, base = self._filas[iid]
        if seleccionada:
            fila.configure(fg_color=BLUE_SOFT_HOVER, border_width=1, border_color=BLUE)
        else:
            fila.configure(fg_color=base, border_width=0)

    def _mostrar_vacio(self):
        if self._vacio is not None:
            return
        titulo, detalle = (
            self._vacio_texto if isinstance(self._vacio_texto, tuple) else (self._vacio_texto, "")
        )
        self._vacio = ctk.CTkFrame(self._body, fg_color="transparent")
        self._vacio.pack(fill="x", pady=14)
        ctk.CTkLabel(self._vacio, text="", image=icono("documento", 44, "#9DB4D6")).pack()
        ctk.CTkLabel(self._vacio, text=titulo, text_color=INK, font=F_ETIQUETA).pack(pady=(6, 0))
        if detalle:
            ctk.CTkLabel(self._vacio, text=detalle, text_color=MUTED, font=F_PEQUENO).pack()

    def _ocultar_vacio(self):
        if self._vacio is not None:
            self._vacio.destroy()
            self._vacio = None


class UIWidgets:
    """Adaptador para migrar páginas a CTk sin tocar sus reglas de negocio."""

    Frame = RoundedFrame
    Label = RoundedLabel
    Button = RoundedButton
    Entry = RoundedEntry
    Combobox = RoundedComboBox
    Treeview = SCHOSTable
    Scrollbar = RoundedScrollbar
    Style = tkinter_ttk.Style


widgets = UIWidgets()

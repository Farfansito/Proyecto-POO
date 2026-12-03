"""Componentes visuales comunes de SCHOS construidos con CustomTkinter."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk as tkinter_ttk

import customtkinter as ctk


NAVY = "#142A43"
NAVY_ACTIVE = "#21476F"
BLUE = "#1766C2"
BLUE_HOVER = "#0F55A8"
PALE_BLUE = "#E8F0FA"
INK = "#17243A"
MUTED = "#66758B"
WHITE = "#FFFFFF"
BORDER = "#DCE5F0"
CANVAS = "#F3F6FB"


def iniciar_tema() -> None:
    """Fija el aspecto claro y las proporciones para todas las pantallas."""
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
        "TLabel": (INK, ("Segoe UI", 12)),
        "Card.TLabel": (INK, ("Segoe UI", 12)),
        "Muted.TLabel": (MUTED, ("Segoe UI", 10)),
        "CardMuted.TLabel": (MUTED, ("Segoe UI", 10)),
        "Title.TLabel": (INK, ("Segoe UI", 24, "bold")),
        "CardTitle.TLabel": (INK, ("Segoe UI", 14, "bold")),
        "Metric.TLabel": (BLUE, ("Segoe UI", 28, "bold")),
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
    def __init__(self, master, **kwargs):
        style = kwargs.pop("style", "Secondary.TButton")
        kwargs.pop("padding", None)
        if style == "Primary.TButton":
            kwargs.setdefault("fg_color", BLUE)
            kwargs.setdefault("hover_color", BLUE_HOVER)
            kwargs.setdefault("text_color", WHITE)
        else:
            kwargs.setdefault("fg_color", PALE_BLUE)
            kwargs.setdefault("hover_color", "#D8E6F7")
            kwargs.setdefault("text_color", BLUE)
        kwargs.setdefault("height", 38)
        kwargs.setdefault("corner_radius", 10)
        kwargs.setdefault("font", ("Segoe UI", 11, "bold"))
        super().__init__(master, **kwargs)


class RoundedEntry(ctk.CTkEntry):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("height", 38)
        kwargs.setdefault("corner_radius", 9)
        kwargs.setdefault("border_color", BORDER)
        kwargs.setdefault("fg_color", WHITE)
        kwargs.setdefault("text_color", INK)
        kwargs.setdefault("font", ("Segoe UI", 11))
        super().__init__(master, **kwargs)


class RoundedComboBox(ctk.CTkComboBox):
    def __init__(self, master, **kwargs):
        self._selection_callback = kwargs.pop("command", None)
        if "textvariable" in kwargs:
            kwargs["variable"] = kwargs.pop("textvariable")
        kwargs.setdefault("height", 38)
        kwargs.setdefault("corner_radius", 9)
        kwargs.setdefault("border_color", BORDER)
        kwargs.setdefault("fg_color", WHITE)
        kwargs.setdefault("text_color", INK)
        kwargs.setdefault("button_color", PALE_BLUE)
        kwargs.setdefault("button_hover_color", "#D8E6F7")
        kwargs.setdefault("dropdown_fg_color", WHITE)
        kwargs.setdefault("font", ("Segoe UI", 11))
        kwargs["command"] = self._selection_changed
        super().__init__(master, **kwargs)

    def _selection_changed(self, value):
        self.event_generate("<<ComboboxSelected>>")
        if self._selection_callback:
            self._selection_callback(value)


class RoundedScrollbar(ctk.CTkScrollbar):
    def __init__(self, master, **kwargs):
        orientation = kwargs.pop("orient", kwargs.pop("orientation", "vertical"))
        kwargs.setdefault("orientation", orientation)
        kwargs.setdefault("button_color", "#CBD8E8")
        kwargs.setdefault("button_hover_color", "#9FB5D0")
        super().__init__(master, **kwargs)


class SCHOSTable(ctk.CTkFrame):
    """Tabla ligera con cabecera azul pálido y filas limpias y redondeadas."""

    def __init__(self, master, columns, height=240, show=None, **kwargs):
        super().__init__(
            master,
            fg_color=WHITE,
            border_color=BORDER,
            border_width=1,
            corner_radius=12,
            height=height,
            **kwargs,
        )
        self._columns = tuple(columns)
        self._titles = {column: column for column in self._columns}
        self._widths = {column: 140 for column in self._columns}
        self._rows = 0
        self.grid_propagate(False)
        self._header = ctk.CTkFrame(self, fg_color=PALE_BLUE, corner_radius=8, height=38)
        self._header.pack(fill="x", padx=8, pady=(8, 2))
        self._header.pack_propagate(False)
        self._body = ctk.CTkScrollableFrame(
            self,
            fg_color=WHITE,
            corner_radius=0,
            scrollbar_button_color="#CBD8E8",
            scrollbar_button_hover_color="#9FB5D0",
        )
        self._body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._render_header()

    def heading(self, column, text=None, **_kwargs):
        if text is not None:
            self._titles[column] = text
            self._render_header()

    def column(self, column, width=None, minwidth=None, anchor=None, **_kwargs):
        if width is not None:
            self._widths[column] = max(width, minwidth or 0)

    def _render_header(self):
        for child in self._header.winfo_children():
            child.destroy()
        for index, column in enumerate(self._columns):
            self._header.grid_columnconfigure(index, weight=self._widths[column], uniform="table")
            label = ctk.CTkLabel(
                self._header,
                text=self._titles[column],
                text_color="#29466B",
                fg_color="transparent",
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            )
            label.grid(row=0, column=index, sticky="ew", padx=(12 if index == 0 else 7, 7), pady=7)

    def insert(self, _parent, _index, values=(), **_kwargs):
        row_color = WHITE if self._rows % 2 == 0 else "#F8FAFD"
        row = ctk.CTkFrame(self._body, fg_color=row_color, corner_radius=7, height=48)
        row.pack(fill="x", pady=1)
        row.pack_propagate(False)
        for index, column in enumerate(self._columns):
            row.grid_columnconfigure(index, weight=self._widths[column], uniform="table")
            value = values[index] if index < len(values) else ""
            label = ctk.CTkLabel(
                row,
                text=str(value),
                text_color=INK,
                fg_color="transparent",
                font=("Segoe UI", 10),
                anchor="w",
                justify="left",
                wraplength=max(self._widths[column] - 18, 70),
            )
            label.grid(row=0, column=index, sticky="ew", padx=(12 if index == 0 else 7, 7), pady=6)
        self._rows += 1

    def yview(self, *args):
        self._body._parent_canvas.yview(*args)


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

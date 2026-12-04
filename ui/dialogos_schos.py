"""Cuadros de diálogo modales con el estilo visual de SCHOS.

Ofrecen la misma firma que ``tkinter.messagebox`` (título, mensaje y
``parent``) para sustituirlo sin cambiar el flujo de la aplicación.
"""

from __future__ import annotations

import customtkinter as ctk

from ui import tema_schos as tema
from ui.iconos_schos import icono_estado
from ui.tema_schos import RoundedButton


class _Dialogo(ctk.CTkToplevel):
    def __init__(self, parent, titulo, mensaje, tipo, botones):
        super().__init__(parent)
        self.resultado = None
        self.title(titulo)
        self.configure(fg_color=tema.WHITE)
        self.resizable(False, False)
        self.withdraw()

        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=26, pady=(24, 10))
        ctk.CTkLabel(cuerpo, text="", image=icono_estado(tipo, 46)).grid(
            row=0, column=0, rowspan=2, sticky="n", padx=(0, 16)
        )
        ctk.CTkLabel(
            cuerpo, text=titulo, text_color=tema.INK, font=tema.F_SECCION, anchor="w", justify="left", wraplength=380
        ).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(
            cuerpo, text=mensaje, text_color=tema.MUTED, font=tema.F_TEXTO, anchor="w", justify="left", wraplength=380
        ).grid(row=1, column=1, sticky="w", pady=(6, 0))

        barra = ctk.CTkFrame(self, fg_color=tema.CANVAS, corner_radius=0)
        barra.pack(fill="x", pady=(14, 0))
        interior = ctk.CTkFrame(barra, fg_color="transparent")
        interior.pack(side="right", padx=18, pady=14)
        for texto, valor, estilo in botones:
            RoundedButton(
                interior,
                text=texto,
                style=estilo,
                width=104,
                command=lambda v=valor: self._cerrar(v),
            ).pack(side="left", padx=(8, 0))

        self.protocol("WM_DELETE_WINDOW", lambda: self._cerrar(False if len(botones) > 1 else None))
        self.bind("<Escape>", lambda _e: self._cerrar(False if len(botones) > 1 else None))
        self._centrar(parent)
        self.deiconify()
        self.transient(parent)
        try:
            self.wait_visibility()
            self.grab_set()
        except Exception:  # algunos gestores de ventanas no permiten el grab inmediato
            pass
        self.focus_set()

    def _centrar(self, parent):
        self.update_idletasks()
        ancho, alto = max(self.winfo_reqwidth(), 460), self.winfo_reqheight()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - ancho) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - alto) // 3
        except Exception:
            x, y = 200, 200
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")

    def _cerrar(self, valor):
        self.resultado = valor
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


def _mostrar(parent, titulo, mensaje, tipo, botones):
    dialogo = _Dialogo(parent, titulo, mensaje, tipo, botones)
    dialogo.wait_window()
    return dialogo.resultado


def showinfo(titulo, mensaje, parent=None):
    _mostrar(parent, titulo, mensaje, "info", [("Aceptar", None, "Primary.TButton")])


def showsuccess(titulo, mensaje, parent=None):
    _mostrar(parent, titulo, mensaje, "ok", [("Aceptar", None, "Primary.TButton")])


def showwarning(titulo, mensaje, parent=None):
    _mostrar(parent, titulo, mensaje, "aviso", [("Aceptar", None, "Primary.TButton")])


def showerror(titulo, mensaje, parent=None):
    _mostrar(parent, titulo, mensaje, "error", [("Aceptar", None, "Primary.TButton")])


def askyesno(titulo, mensaje, parent=None):
    return bool(
        _mostrar(
            parent,
            titulo,
            mensaje,
            "pregunta",
            [("No", False, "Secondary.TButton"), ("Sí", True, "Primary.TButton")],
        )
    )


def mostrar_texto(titulo, texto, parent=None, tipo="info"):
    """Ventana modal con texto desplazable (horarios, validaciones largas)."""
    ventana = ctk.CTkToplevel(parent)
    ventana.title(titulo)
    ventana.configure(fg_color=tema.WHITE)
    ventana.geometry("580x440")
    ventana.minsize(420, 300)
    ventana.withdraw()

    cabecera = ctk.CTkFrame(ventana, fg_color="transparent")
    cabecera.pack(fill="x", padx=24, pady=(22, 8))
    ctk.CTkLabel(cabecera, text="", image=icono_estado(tipo, 36)).pack(side="left", padx=(0, 12))
    ctk.CTkLabel(
        cabecera, text=titulo, text_color=tema.INK, font=tema.F_SECCION, anchor="w", justify="left", wraplength=440
    ).pack(side="left", fill="x", expand=True)

    caja = ctk.CTkTextbox(
        ventana,
        fg_color=tema.CANVAS,
        text_color=tema.INK,
        border_width=1,
        border_color=tema.BORDER,
        corner_radius=12,
        font=tema.F_TEXTO,
        wrap="word",
    )
    caja.pack(fill="both", expand=True, padx=24, pady=(4, 8))
    caja.insert("1.0", texto)
    caja.configure(state="disabled")

    barra = ctk.CTkFrame(ventana, fg_color="transparent")
    barra.pack(fill="x", padx=24, pady=(4, 18))
    RoundedButton(barra, text="Cerrar", style="Primary.TButton", width=110, command=ventana.destroy).pack(side="right")

    ventana.update_idletasks()
    try:
        x = parent.winfo_rootx() + (parent.winfo_width() - 580) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - 440) // 4
        ventana.geometry(f"580x440+{max(x, 0)}+{max(y, 0)}")
    except Exception:
        pass
    ventana.deiconify()
    ventana.transient(parent)
    try:
        ventana.wait_visibility()
        ventana.grab_set()
    except Exception:
        pass
    ventana.wait_window()

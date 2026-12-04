"""Componentes visuales compuestos de SCHOS: navegación, cabeceras y tarjetas.

No contienen reglas de negocio: reciben textos y *callbacks* desde la ventana
principal, de modo que la interfaz se puede reorganizar sin tocar los servicios.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path

import customtkinter as ctk

from ui import tema_schos as tema
from ui.iconos_schos import decoracion_campus, icono
from ui.tema_schos import RoundedButton, RoundedComboBox

RAIZ = Path(__file__).resolve().parent.parent
RUTA_LOGO_BLANCO = RAIZ / "assets" / "logo_schos_blanco.png"
RUTA_LOGO = RAIZ / "assets" / "logo_schos.png"


def cursor_mano(widget) -> None:
    """Muestra el cursor de mano sobre un widget CTk y sus partes internas."""
    for objetivo in (widget, getattr(widget, "_canvas", None), getattr(widget, "_label", None)):
        if objetivo is None:
            continue
        try:
            tk.Misc.configure(objetivo, cursor="hand2")
        except tk.TclError:
            pass


def cargar_logo(ruta: Path, ancho: int):
    """Carga el logotipo respetando su proporción original."""
    from PIL import Image

    imagen = Image.open(ruta).convert("RGBA")
    alto = round(ancho * imagen.height / imagen.width)
    return ctk.CTkImage(light_image=imagen, dark_image=imagen, size=(ancho, alto))


class BarraLateral(ctk.CTkFrame):
    """Barra lateral azul marino con logotipo, navegación y pie."""

    ANCHO = 252

    def __init__(self, master, paginas, al_navegar, al_salir):
        super().__init__(master, fg_color=tema.NAVY, corner_radius=0, width=self.ANCHO)
        self.grid_propagate(False)
        self.pack_propagate(False)
        self._botones: dict[str, tuple[ctk.CTkButton, str]] = {}
        self._activa = None

        marca = ctk.CTkFrame(self, fg_color="transparent")
        marca.pack(fill="x", padx=20, pady=(26, 6))
        self.logo = None
        if RUTA_LOGO_BLANCO.exists():
            try:
                self.logo = cargar_logo(RUTA_LOGO_BLANCO, 128)
            except Exception:
                self.logo = None
        if self.logo is not None:
            ctk.CTkLabel(marca, text="", image=self.logo).pack(anchor="center")
        else:
            ctk.CTkLabel(marca, text="SCHOS", text_color=tema.WHITE, font=(tema.FUENTE, 26, "bold")).pack()
        ctk.CTkLabel(
            marca,
            text="GESTIÓN ACADÉMICA",
            text_color=tema.SIDEBAR_MUTED,
            font=(tema.FUENTE, 11, "bold"),
        ).pack(anchor="center", pady=(8, 0))

        ctk.CTkFrame(self, fg_color=tema.SIDEBAR_LINE, height=1).pack(fill="x", padx=22, pady=(22, 16))
        ctk.CTkLabel(
            self,
            text="ESPACIO DE TRABAJO",
            text_color=tema.SIDEBAR_MUTED,
            font=(tema.FUENTE, 10, "bold"),
            anchor="w",
        ).pack(fill="x", padx=26, pady=(0, 8))

        for nombre, simbolo in paginas:
            boton = ctk.CTkButton(
                self,
                text=f"  {nombre}",
                image=icono(simbolo, 20, tema.SIDEBAR_TEXT),
                compound="left",
                anchor="w",
                command=lambda destino=nombre: al_navegar(destino),
                fg_color="transparent",
                hover_color=tema.NAVY_HOVER,
                text_color=tema.SIDEBAR_TEXT,
                corner_radius=12,
                height=46,
                font=(tema.FUENTE, 13),
                cursor="hand2",
            )
            boton.pack(fill="x", padx=14, pady=3)
            self._botones[nombre] = (boton, simbolo)

        # Pie de la barra
        pie = ctk.CTkFrame(self, fg_color="transparent")
        pie.pack(side="bottom", fill="x", pady=(0, 18))
        ctk.CTkButton(
            pie,
            text="  Guardar y salir",
            image=icono("salir", 18, tema.SIDEBAR_TEXT),
            compound="left",
            anchor="w",
            command=al_salir,
            fg_color="transparent",
            hover_color=tema.NAVY_HOVER,
            text_color=tema.SIDEBAR_TEXT,
            corner_radius=12,
            height=40,
            font=(tema.FUENTE, 12),
            cursor="hand2",
        ).pack(fill="x", padx=14)
        fila = ctk.CTkFrame(pie, fg_color="transparent")
        fila.pack(fill="x", padx=28, pady=(12, 0))
        ctk.CTkLabel(fila, text="", image=icono("codigo", 18, tema.SIDEBAR_MUTED)).pack(side="left")
        ctk.CTkLabel(
            fila,
            text="  Proyecto de clase · POO",
            text_color=tema.SIDEBAR_MUTED,
            font=(tema.FUENTE, 11),
        ).pack(side="left")
        ctk.CTkFrame(self, fg_color=tema.SIDEBAR_LINE, height=1).pack(side="bottom", fill="x", padx=22, pady=(0, 14))

    def activar(self, nombre: str) -> None:
        self._activa = nombre
        for clave, (boton, simbolo) in self._botones.items():
            activo = clave == nombre
            boton.configure(
                fg_color=tema.BLUE if activo else "transparent",
                hover_color=tema.BLUE if activo else tema.NAVY_HOVER,
                text_color=tema.WHITE if activo else tema.SIDEBAR_TEXT,
                image=icono(simbolo, 20, tema.WHITE if activo else tema.SIDEBAR_TEXT),
                font=(tema.FUENTE, 13, "bold") if activo else (tema.FUENTE, 13),
            )


class BarraSuperior(ctk.CTkFrame):
    """Barra superior: título de sección, estado de guardado y botón Guardar."""

    _TONOS = {
        "ok": (tema.GREEN_SOFT, tema.GREEN),
        "aviso": (tema.AMBER_SOFT, tema.AMBER),
        "error": (tema.RED_SOFT, tema.RED),
    }

    def __init__(self, master, estado_var: tk.StringVar, al_guardar):
        super().__init__(master, fg_color=tema.WHITE, corner_radius=0, height=76)
        self.pack_propagate(False)
        textos = ctk.CTkFrame(self, fg_color="transparent")
        textos.pack(side="left", padx=30, fill="y")
        self._titulo = ctk.CTkLabel(textos, text="", text_color=tema.INK, font=(tema.FUENTE, 20, "bold"), anchor="w")
        self._titulo.pack(anchor="w", pady=(14, 0))
        self._subtitulo = ctk.CTkLabel(textos, text="", text_color=tema.MUTED, font=tema.F_PEQUENO, anchor="w")
        self._subtitulo.pack(anchor="w")

        self._boton = RoundedButton(
            self,
            text="Guardar cambios",
            style="Primary.TButton",
            image=icono("guardar", 18, tema.WHITE),
            command=al_guardar,
            width=170,
        )
        self._boton.pack(side="right", padx=(12, 28))
        self.estado_lbl = ctk.CTkLabel(
            self,
            textvariable=estado_var,
            fg_color=tema.GREEN_SOFT,
            text_color=tema.GREEN,
            corner_radius=16,
            height=32,
            font=(tema.FUENTE, 11, "bold"),
        )
        self.estado_lbl.pack(side="right")
        self._selector = None

    def selector_periodo(self, valores, actual: str, al_cambiar) -> None:
        """Muestra (o actualiza) el selector de periodo académico.

        ``al_cambiar(etiqueta)`` se llama al elegir otra opción de ``valores``.
        """
        valores = list(valores)
        if self._selector is None:
            marco = ctk.CTkFrame(self, fg_color="transparent")
            marco.pack(side="right", padx=(0, 14))
            ctk.CTkLabel(marco, text="Periodo", text_color=tema.MUTED, font=tema.F_ETIQUETA).pack(
                side="left", padx=(0, 8)
            )
            self._periodo_var = tk.StringVar()
            self._selector = RoundedComboBox(
                marco,
                values=valores or [""],
                textvariable=self._periodo_var,
                state="readonly",
                width=230,
                height=36,
                command=al_cambiar,
            )
            self._selector.pack(side="left")
        else:
            self._selector.configure(values=valores or [""])
        self._periodo_var.set(actual)

    def titulo(self, titulo: str, subtitulo: str = "") -> None:
        self._titulo.configure(text=titulo)
        self._subtitulo.configure(text=subtitulo)

    def tono_estado(self, tono: str) -> None:
        fondo, tinta = self._TONOS[tono]
        self.estado_lbl.configure(fg_color=fondo, text_color=tinta)


class TarjetaEstadistica(ctk.CTkFrame):
    """Tarjeta de métrica con icono de color y acceso a la sección relacionada."""

    def __init__(self, master, etiqueta, valor, simbolo, acento, al_abrir):
        fondo, fondo_icono, tinta = tema.ACENTOS[acento]
        super().__init__(master, fg_color=fondo, border_color=tema.BORDER, border_width=1, corner_radius=16)
        self.columnconfigure(1, weight=1)
        icono_caja = ctk.CTkFrame(self, fg_color=fondo_icono, corner_radius=16, width=64, height=64)
        icono_caja.grid(row=0, column=0, rowspan=2, padx=(18, 14), pady=18)
        icono_caja.pack_propagate(False)
        ctk.CTkLabel(icono_caja, text="", image=icono(simbolo, 32, tinta)).place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(self, text=etiqueta, text_color=tema.MUTED, font=(tema.FUENTE, 12, "bold"), anchor="w").grid(
            row=0, column=1, sticky="sw", pady=(18, 0)
        )
        ctk.CTkLabel(self, text=str(valor), text_color=tema.INK, font=tema.F_METRICA, anchor="w").grid(
            row=1, column=1, sticky="nw", pady=(0, 14)
        )
        ctk.CTkButton(
            self,
            text="",
            image=icono("flecha", 18, tinta),
            width=38,
            height=38,
            corner_radius=19,
            fg_color=fondo_icono,
            hover_color=tinta,
            command=al_abrir,
            cursor="hand2",
        ).grid(row=0, column=2, rowspan=2, padx=(6, 18))


class BannerBienvenida(ctk.CTkFrame):
    """Cabecera del panel de control con identidad institucional."""

    def __init__(self, master, titulo, subtitulo):
        super().__init__(master, fg_color=tema.NAVY_2, corner_radius=20, height=120)
        self.pack_propagate(False)
        ctk.CTkLabel(self, text="", image=decoracion_campus(230, 112, "#2A5DA8")).pack(side="right", padx=(8, 26))
        tile = ctk.CTkFrame(self, fg_color=tema.BLUE_SOFT, corner_radius=18, width=72, height=72)
        tile.pack(side="left", padx=(30, 20))
        tile.pack_propagate(False)
        ctk.CTkLabel(tile, text="", image=icono("planificacion", 40, tema.NAVY_2)).place(relx=0.5, rely=0.5, anchor="center")
        textos = ctk.CTkFrame(self, fg_color="transparent")
        textos.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(textos, text=titulo, text_color=tema.WHITE, font=(tema.FUENTE, 24, "bold"), anchor="w").pack(
            anchor="w", pady=(30, 0)
        )
        ctk.CTkLabel(textos, text=subtitulo, text_color="#C9DAF2", font=(tema.FUENTE, 13), anchor="w").pack(
            anchor="w", pady=(4, 0)
        )


class FilaFlujo(ctk.CTkFrame):
    """Fila numerada del flujo de trabajo; navega a la sección indicada."""

    def __init__(self, master, numero, texto, color, al_abrir):
        super().__init__(master, fg_color="#F3F7FD", corner_radius=12, height=48)
        self.pack_propagate(False)
        self._al_abrir = al_abrir
        self._insignia = ctk.CTkLabel(
            self,
            text=numero,
            width=28,
            height=28,
            corner_radius=14,
            fg_color=color,
            text_color=tema.WHITE,
            font=(tema.FUENTE, 10, "bold"),
        )
        self._insignia.pack(side="left", padx=(12, 12))
        self._texto = ctk.CTkLabel(self, text=texto, text_color=tema.INK, font=tema.F_TEXTO, anchor="w")
        self._texto.pack(side="left", fill="x", expand=True)
        self._flecha = ctk.CTkLabel(self, text="", image=icono("chevron", 18, tema.BLUE))
        self._flecha.pack(side="right", padx=(0, 14))
        for parte in (self, self._insignia, self._texto, self._flecha):
            parte.bind("<Button-1>", lambda _e: self._al_abrir())
            parte.bind("<Enter>", lambda _e: self.configure(fg_color=tema.BLUE_SOFT))
            parte.bind("<Leave>", lambda _e: self.configure(fg_color="#F3F7FD"))
            cursor_mano(parte)


class Insignia(ctk.CTkLabel):
    """Pastilla de estado con color semántico."""

    _TONOS = {
        "ok": (tema.GREEN_SOFT, tema.GREEN),
        "aviso": (tema.AMBER_SOFT, tema.AMBER),
        "error": (tema.RED_SOFT, tema.RED),
        "info": (tema.BLUE_SOFT, tema.BLUE),
    }

    def __init__(self, master, texto, tono="info"):
        fondo, tinta = self._TONOS[tono]
        super().__init__(
            master,
            text=f"  {texto}  ",
            fg_color=fondo,
            text_color=tinta,
            corner_radius=14,
            height=26,
            font=(tema.FUENTE, 10, "bold"),
        )

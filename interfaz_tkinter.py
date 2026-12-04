"""Interfaz de escritorio de SCHOS (CustomTkinter).

La ventana compone los componentes de ``ui.componentes_schos`` y el tema de
``ui.tema_schos``; las reglas de negocio viven en los servicios y modelos.
"""

from __future__ import annotations

import tkinter as tk
import customtkinter as ctk
from datetime import date, time
from pathlib import Path
from tkinter import filedialog

from ui import dialogos_schos as dialogos
from ui import tema_schos as tema
from aplicacion import SistemaSCHOS
from ui.componentes_schos import (
    RUTA_LOGO,
    BannerBienvenida,
    BarraLateral,
    BarraSuperior,
    FilaFlujo,
    Insignia,
    TarjetaEstadistica,
)
from configuracion import DIAS, JORNADAS
from ui.iconos_schos import icono
from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from persistencia import AlmacenJSON
from modelos.aulas.creadores.catalogo_creadores import crear_catalogo_por_defecto
from servicios.consulta_horarios import ConsultaHorarios
from servicios.datos_horario import HorarioNoGenerado
from servicios.exportacion_horarios import ServicioExportacion
from servicios.exportadores import exportadores_por_defecto
from servicios.datos_horario import HorarioDelSistema
from servicios.fachada_matricula import FachadaMatricula
from servicios.gestor_horarios import GestorHorarios
from servicios.servicio_generacion import ServicioGeneracion
from servicios.registro_aulas import ServicioRegistroAulas
from servicios.servicio_periodos import ServicioPeriodos
from servicios.renderizador_horario import nombre_dia, nombre_sesion
from ui.tema_schos import iniciar_tema, widgets as ttk


PALETA = {
    "fondo": tema.CANVAS,
    "blanco": tema.WHITE,
    "tinta": tema.INK,
    "suave": tema.MUTED,
    "azul": tema.BLUE,
    "azul_oscuro": tema.NAVY_2,
    "azul_claro": tema.BLUE_SOFT,
    "verde": tema.GREEN,
    "borde": tema.BORDER,
    "ambar": tema.AMBER,
}

PAGINAS = (
    ("Inicio", "inicio"),
    ("Académico", "academico"),
    ("Personas y aulas", "personas"),
    ("Planificación", "planificacion"),
    ("Matrícula", "matricula"),
    ("Exportar horarios", "exportar"),
)

MENSAJE_TABLA_VACIA = ("Sin registros todavía", "Los datos que registres aparecerán aquí.")


class SCHOSApp(ctk.CTk):
    """Ventana principal y flujo de interacción de SCHOS."""

    def __init__(self, ruta_datos=None):
        iniciar_tema()
        super().__init__()
        self.title("SCHOS · Gestión académica")
        self.geometry("1440x900")
        self.minsize(1120, 720)
        self.configure(fg_color=tema.CANVAS)
        if ruta_datos is None:
            ruta_datos = Path(__file__).resolve().parent / "datos" / "schos.json"
        self.almacen = AlmacenJSON(ruta_datos)
        try:
            self.sistema = self.almacen.cargar()
        except (OSError, ValueError) as error:
            self.sistema = SistemaSCHOS()
            dialogos.showwarning(
                "No se cargaron los datos",
                f"Se abrirá un sistema vacío. Revisa el archivo de datos.\n\n{error}",
                parent=self,
            )
        self.servicio_periodos = ServicioPeriodos(self.almacen)
        self._crear_servicios()
        self.estado = tk.StringVar(value="●  Datos guardados")
        self.pagina_actual = "Inicio"
        self._crear_estructura()
        self.mostrar_pagina("Inicio")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.after(250, self._poner_icono_ventana)

    def _crear_servicios(self):
        """(Re)crea los servicios que dependen del sistema cargado."""
        self.servicio_aulas = ServicioRegistroAulas(self.sistema, crear_catalogo_por_defecto())
        self.servicio_exportacion = ServicioExportacion(
            HorarioDelSistema(self.sistema), exportadores_por_defecto()
        )
        self.servicio_generacion = None

    # ------------------------------------------------------------------ periodos
    @staticmethod
    def _etiqueta_periodo(periodo):
        return f"{periodo['nombre']} · {periodo['codigo']}"

    def _actualizar_selector_periodo(self):
        """Sincroniza el selector superior con los periodos no inhabilitados."""
        try:
            disponibles = self.servicio_periodos.disponibles()
        except (OSError, ValueError):
            disponibles = []
        self._periodos_por_etiqueta = {self._etiqueta_periodo(p): p["codigo"] for p in disponibles}
        activo = self.sistema.periodo
        actual = "Sin periodo"
        if activo is not None:
            actual = next(
                (e for e, c in self._periodos_por_etiqueta.items() if c.strip().upper() == activo.codigo.strip().upper()),
                f"{activo.nombre} · {activo.codigo}",
            )
        self.topbar.selector_periodo(list(self._periodos_por_etiqueta), actual, self._cambiar_periodo)

    def _cambiar_periodo(self, etiqueta):
        codigo = self._periodos_por_etiqueta.get(etiqueta)
        activo = self.sistema.periodo
        if codigo is None or (activo is not None and activo.codigo.strip().upper() == codigo.strip().upper()):
            return
        self._reemplazar_sistema(
            lambda: self.servicio_periodos.cambiar(self.sistema, codigo),
            "Periodo cargado",
            "No se pudo cambiar de periodo",
        )

    def _reemplazar_sistema(self, operacion, mensaje, titulo_error="No se pudo completar"):
        """Ejecuta una operación de ``ServicioPeriodos`` y adopta el sistema recargado."""
        try:
            self.sistema = operacion()
        except (OSError, ValueError, KeyError, TypeError) as error:
            dialogos.showerror(titulo_error, str(error), parent=self)
            self._actualizar_selector_periodo()
            return False
        self._crear_servicios()
        self._actualizar_selector_periodo()
        self._fijar_estado(mensaje, "ok")
        self.mostrar_pagina(self.pagina_actual)
        return True

    def _tarjeta_periodos(self, fila):
        """Lista de periodos con las acciones de inhabilitar y volver a habilitar."""
        tarjeta = self._tarjeta(
            self.contenido,
            "Periodos académicos",
            "Cambia de periodo desde el selector superior. Un periodo inhabilitado conserva todos sus datos y puede habilitarse de nuevo.",
            grid={"row": fila, "column": 0, "sticky": "ew", "pady": (16, 0)},
            simbolo="reloj",
        )
        try:
            periodos = self.servicio_periodos.listar()
        except (OSError, ValueError) as error:
            ttk.Label(tarjeta, text=f"No se pudo leer la lista de periodos: {error}", style="CardMuted.TLabel", wraplength=720, justify="left").pack(anchor="w")
            return
        activo = self.sistema.periodo
        clave_activo = activo.codigo.strip().upper() if activo is not None else None
        tabla = self._tabla(
            tarjeta,
            ("codigo", "nombre", "estado", "condicion"),
            ("Código", "Nombre", "Estado", "Condición"),
            alturas=3,
            vacio=("No hay periodos guardados", "Crea un periodo para comenzar."),
        )
        for p in periodos:
            if p["inhabilitado"]:
                condicion = "Inhabilitado"
            elif p["codigo"].strip().upper() == clave_activo:
                condicion = "Activo"
            else:
                condicion = "Disponible"
            tabla.insert("", "end", values=(p["codigo"], p["nombre"], p["estado"] or "—", condicion))

        inhabilitados = {self._etiqueta_periodo(p): p["codigo"] for p in periodos if p["inhabilitado"]}
        ttk.Label(tarjeta, text="Habilitar de nuevo", style="Field.TLabel").pack(anchor="w", pady=(16, 0))
        if inhabilitados:
            _, elegido, _ = self._campo(tarjeta, "Periodo inhabilitado", valores=list(inhabilitados))
            elegido.set(next(iter(inhabilitados)))

            def habilitar():
                codigo = inhabilitados.get(elegido.get())
                if codigo is None:
                    dialogos.showwarning("Habilitar periodo", "Selecciona un periodo inhabilitado.", parent=self)
                    return
                if not self._reemplazar_sistema(
                    lambda: self.servicio_periodos.habilitar(self.sistema, codigo),
                    f"Periodo {codigo} habilitado",
                    "No se pudo habilitar el periodo",
                ):
                    return
                ya_activo = self.sistema.periodo is not None and self.sistema.periodo.codigo.strip().upper() == codigo.strip().upper()
                if not ya_activo and dialogos.askyesno(
                    "Periodo habilitado",
                    f"El periodo {codigo} ya aparece en el selector.\n\n¿Quieres abrirlo ahora?",
                    parent=self,
                ):
                    self._reemplazar_sistema(
                        lambda: self.servicio_periodos.cambiar(self.sistema, codigo),
                        "Periodo cargado",
                        "No se pudo cambiar de periodo",
                    )

            self._boton(tarjeta, "Habilitar periodo", habilitar, "Primary.TButton", "check").pack(anchor="w", pady=(8, 0))
        else:
            ttk.Label(tarjeta, text="No hay periodos inhabilitados.", style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))

        if activo is not None:
            ttk.Label(tarjeta, text="Inhabilitar el periodo activo", style="Field.TLabel").pack(anchor="w", pady=(18, 0))
            _, motivo, _ = self._campo(tarjeta, "Motivo (opcional)")

            def inhabilitar():
                if not dialogos.askyesno(
                    "Inhabilitar periodo",
                    f"El periodo {activo.nombre} dejará de estar disponible, pero conservará todos sus datos y podrás habilitarlo de nuevo.\n\nSe cargará el periodo más reciente que quede disponible.\n\n¿Continuar?",
                    parent=self,
                ):
                    return
                self._reemplazar_sistema(
                    lambda: self.servicio_periodos.inhabilitar(self.sistema, motivo.get()),
                    "Periodo inhabilitado",
                    "No se pudo inhabilitar el periodo",
                )

            self._boton(tarjeta, f"Inhabilitar {activo.nombre}", inhabilitar, "Danger.TButton").pack(anchor="w", pady=(8, 0))

    # ------------------------------------------------------------------ estructura
    def _poner_icono_ventana(self):
        """Icono de la ventana (CustomTkinter lo reemplaza al arrancar, por eso se difiere)."""
        try:
            from PIL import Image, ImageTk

            imagen = Image.open(RUTA_LOGO).convert("RGBA")
            imagen.thumbnail((64, 64), Image.Resampling.LANCZOS)
            self.logo_icono = ImageTk.PhotoImage(imagen)
            self.iconphoto(True, self.logo_icono)
        except Exception:
            pass

    def _crear_estructura(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.sidebar = BarraLateral(self, PAGINAS, self.mostrar_pagina, self._cerrar)
        self.sidebar.grid(row=0, column=0, sticky="nsw")

        self.area = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.area.grid(row=0, column=1, sticky="nsew")
        self.area.rowconfigure(2, weight=1)
        self.area.columnconfigure(0, weight=1)
        self.topbar = BarraSuperior(self.area, self.estado, self.guardar)
        self.topbar.grid(row=0, column=0, columnspan=2, sticky="ew")
        self._actualizar_selector_periodo()
        ctk.CTkFrame(self.area, fg_color=tema.BORDER, height=1, corner_radius=0).grid(
            row=1, column=0, columnspan=2, sticky="ew"
        )

        self.canvas = tk.Canvas(self.area, bg=tema.CANVAS, highlightthickness=0, borderwidth=0)
        self.canvas.grid(row=2, column=0, sticky="nsew")
        self.scroll = ttk.Scrollbar(self.area, orient="vertical", command=self.canvas.yview)
        self.scroll.grid(row=2, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.contenido = ctk.CTkFrame(self.canvas, fg_color="transparent", corner_radius=0)
        self.ventana_contenido = self.canvas.create_window((30, 26), window=self.contenido, anchor="nw")

        def actualizar_region(_evento=None):
            caja = self.canvas.bbox("all")
            if caja:
                self.canvas.configure(scrollregion=(0, 0, caja[2] + 30, caja[3] + 28))

        self.contenido.bind("<Configure>", actualizar_region)

        def ajustar_ancho(evento):
            self.canvas.itemconfigure(self.ventana_contenido, width=max(evento.width - 60, 200))
            actualizar_region()

        self.canvas.bind("<Configure>", ajustar_ancho)
        self.bind_all("<MouseWheel>", self._rueda)
        self.bind_all("<Button-4>", lambda e: self._rueda(e, -1))
        self.bind_all("<Button-5>", lambda e: self._rueda(e, 1))
        self.contenido.columnconfigure(0, weight=1)

    def _rueda(self, evento, paso=None):
        """Desplaza la página, salvo que el puntero esté sobre una lista con scroll propio."""
        try:
            destino = self.winfo_containing(evento.x_root, evento.y_root)
        except (KeyError, tk.TclError):
            return
        if destino is None or destino.winfo_toplevel() is not self:
            return
        actual = destino
        while actual is not None:
            if isinstance(actual, ctk.CTkScrollableFrame):
                return
            actual = getattr(actual, "master", None)
        if paso is None:
            delta = getattr(evento, "delta", 0)
            if delta == 0:
                return
            paso = (-1 if delta > 0 else 1) * max(1, abs(delta) // 120)
        self.canvas.yview_scroll(paso, "units")

    def _limpiar(self):
        for widget in self.contenido.winfo_children():
            widget.destroy()
        self.canvas.yview_moveto(0)

    def _encabezado(self, titulo, subtitulo):
        """Actualiza la barra superior; el panel de control añade además el banner."""
        self.topbar.titulo(titulo, subtitulo)
        if titulo == "Panel de control":
            BannerBienvenida(
                self.contenido,
                "¡Bienvenido al Panel de Control!",
                "Gestiona y organiza los horarios académicos de manera eficiente.",
            ).grid(row=0, column=0, sticky="ew", pady=(0, 20))

    # --------------------------------------------------------------------- helpers
    def _tarjeta(self, parent, titulo=None, texto=None, grid=None, simbolo=None, accion=None):
        """Panel blanco con bordes suaves. ``accion`` = (texto, comando, icono)."""
        tarjeta = ctk.CTkFrame(
            parent,
            fg_color=tema.WHITE,
            border_color=tema.BORDER,
            border_width=1,
            corner_radius=tema.RADIO_TARJETA,
        )
        tarjeta.grid(**(grid or {}))
        tarjeta.columnconfigure(0, weight=1)
        interior = ctk.CTkFrame(tarjeta, fg_color="transparent", corner_radius=14)
        interior.pack(fill="both", expand=True, padx=22, pady=20)
        if titulo:
            cabecera = ctk.CTkFrame(interior, fg_color="transparent")
            cabecera.pack(fill="x")
            if simbolo:
                ctk.CTkLabel(cabecera, text="", image=icono(simbolo, 24, tema.BLUE)).pack(side="left", padx=(0, 10))
            bloque = ctk.CTkFrame(cabecera, fg_color="transparent")
            bloque.pack(side="left", fill="x", expand=True)
            ttk.Label(bloque, text=titulo, style="CardTitle.TLabel").pack(anchor="w")
            if texto:
                ttk.Label(bloque, text=texto, style="CardMuted.TLabel", wraplength=720, justify="left").pack(
                    anchor="w", pady=(2, 0)
                )
            if accion:
                etiqueta, comando, simbolo_accion = accion
                self._boton(cabecera, etiqueta, comando, "Secondary.TButton", simbolo_accion, height=34).pack(side="right")
            ctk.CTkFrame(interior, fg_color="transparent", height=12).pack()
        elif texto:
            ttk.Label(interior, text=texto, style="CardMuted.TLabel", wraplength=720, justify="left").pack(
                anchor="w", pady=(0, 12)
            )
        return interior

    @staticmethod
    def _boton(parent, texto, comando, estilo="Secondary.TButton", simbolo=None, **kwargs):
        """Botón del tema con icono opcional (blanco en primarios, azul en el resto)."""
        if simbolo:
            color = tema.WHITE if estilo == "Primary.TButton" else tema.BLUE
            kwargs["image"] = icono(simbolo, 16, color)
            texto = f" {texto}"
        return ttk.Button(parent, text=texto, style=estilo, command=comando, **kwargs)

    def _campo(self, parent, etiqueta, variable=None, valores=None, ancho=28, place="pack"):
        caja = ttk.Frame(parent)
        ttk.Label(caja, text=etiqueta, style="Field.TLabel").pack(anchor="w", pady=(0, 5))
        if variable is None:
            variable = tk.StringVar()
        if valores is None:
            control = ttk.Entry(caja, textvariable=variable)
        else:
            control = ttk.Combobox(caja, textvariable=variable, values=list(valores), state="readonly")
        control.pack(fill="x")
        if place == "pack":
            caja.pack(fill="x", pady=6)
        return caja, variable, control

    def _formulario(self, parent, campos, columnas=2):
        """Rejilla de campos ``(etiqueta, valores|None)``; devuelve ``[(caja, variable, control)]``."""
        marco = ttk.Frame(parent)
        marco.pack(fill="x")
        resultado = []
        for columna in range(columnas):
            marco.columnconfigure(columna, weight=1, uniform="formulario")
        for indice, (etiqueta, valores) in enumerate(campos):
            fila, columna = divmod(indice, columnas)
            campo = self._campo(marco, etiqueta, valores=valores, place="none")
            campo[0].grid(
                row=fila,
                column=columna,
                sticky="ew",
                padx=(0 if columna == 0 else 8, 8 if columna < columnas - 1 else 0),
                pady=6,
            )
            resultado.append(campo)
        return resultado

    @staticmethod
    def _tabla(parent, columnas, encabezados, alturas=6, vacio=MENSAJE_TABLA_VACIA, scroll=False, seleccionable=False):
        opciones = {"seleccionable": True} if seleccionable else {}
        tabla = ttk.Treeview(parent, columns=columnas, show="headings", height=max(170, alturas * 42), vacio=vacio, scroll=scroll, **opciones)
        if scroll:
            # Altura fija: el contenedor no crece con los registros, solo se desplaza por dentro.
            tabla.pack(fill="x", expand=False, pady=(4, 0))
        else:
            tabla.pack(fill="both", expand=True, pady=(4, 0))
        for col, titulo in zip(columnas, encabezados):
            tabla.heading(col, text=titulo)
            tabla.column(col, width=135, anchor="w")
        return tabla

    def _completar(self, callback):
        try:
            callback()
            self.guardar(silencioso=True)
            self.mostrar_pagina(self.pagina_actual)
        except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
            if isinstance(error, StopIteration):
                error = ValueError("Selecciona una opción válida en cada lista.")
            dialogos.showerror("No se pudo completar", str(error), parent=self)

    def _fijar_estado(self, texto, tono="ok"):
        self.estado.set(f"●  {texto}")
        self.topbar.tono_estado(tono)

    def guardar(self, silencioso=False):
        try:
            self.almacen.guardar(self.sistema)
            self._fijar_estado("Guardado ahora", "ok")
            if not silencioso:
                dialogos.showsuccess("SCHOS", "Los datos se guardaron correctamente.", parent=self)
        except (OSError, ValueError) as error:
            self._fijar_estado("No se pudo guardar", "error")
            if not silencioso:
                dialogos.showerror("Error al guardar", str(error), parent=self)

    def mostrar_pagina(self, nombre):
        self.pagina_actual = nombre
        self.sidebar.activar(nombre)
        self._limpiar()
        paginas = {
            "Inicio": self._pagina_inicio,
            "Académico": self._pagina_academica,
            "Personas y aulas": self._pagina_personas,
            "Planificación": self._pagina_planificacion,
            "Matrícula": self._pagina_matricula,
            "Exportar horarios": self._pagina_exportacion,
        }
        paginas[nombre]()

    # ---------------------------------------------------------------------- inicio
    def _pagina_inicio(self):
        self._encabezado("Panel de control", "Sistema de Organización de Horarios Académicos")
        periodo = self.sistema.periodo

        resumen = ttk.Frame(self.contenido)
        resumen.grid(row=1, column=0, sticky="ew")
        for columna in range(4):
            resumen.columnconfigure(columna, weight=1, uniform="metricas")
        metricas = (
            ("PERSONAS", len(self.sistema.usuarios), "personas", "azul", "Personas y aulas"),
            ("AULAS", len(self.sistema.aulas), "aulas", "verde", "Personas y aulas"),
            ("ASIGNATURAS", len(self.sistema.asignaturas), "asignaturas", "morado", "Académico"),
            ("PARALELOS", len(periodo.paralelos) if periodo else 0, "paralelos", "naranja", "Académico"),
        )
        for columna, (etiqueta, valor, simbolo, acento, destino) in enumerate(metricas):
            TarjetaEstadistica(
                resumen, etiqueta, valor, simbolo, acento, lambda d=destino: self.mostrar_pagina(d)
            ).grid(row=0, column=columna, sticky="nsew", padx=(0 if columna == 0 else 8, 8 if columna < 3 else 0))

        inferior = ttk.Frame(self.contenido)
        inferior.grid(row=2, column=0, sticky="nsew", pady=(16, 0))
        inferior.columnconfigure(0, weight=11, uniform="inicio")
        inferior.columnconfigure(1, weight=9, uniform="inicio")

        tarjeta = self._tarjeta(
            inferior,
            "Periodo académico",
            grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 8)},
            simbolo="planificacion",
            accion=("Editar", lambda: self.mostrar_pagina("Académico"), "editar"),
        )
        panel = ctk.CTkFrame(tarjeta, fg_color=tema.BLUE_SOFT, corner_radius=14)
        panel.pack(fill="x")
        fila = ttk.Frame(panel)
        fila.pack(fill="x", padx=18, pady=(16, 4))
        ctk.CTkLabel(fila, text="", image=icono("reloj", 24, tema.BLUE)).pack(side="left", padx=(0, 10))
        ttk.Label(
            fila,
            text="Periodo actual:  " + (periodo.nombre if periodo else "No definido"),
            style="CardTitle.TLabel",
        ).pack(side="left")
        if periodo:
            Insignia(fila, periodo.estado, "ok" if periodo.estado == PeriodoAcademico.ABIERTO else "aviso").pack(side="right")
            detalle = f"Código {periodo.codigo}   ·   Vigencia {periodo.fecha_inicio} — {periodo.fecha_fin}"
        else:
            detalle = "Configura el periodo académico para comenzar."
        ttk.Label(panel, text=detalle, style="CardMuted.TLabel").pack(anchor="w", padx=18, pady=(0, 16))
        self._boton(
            tarjeta,
            "Ir a configuración académica",
            lambda: self.mostrar_pagina("Académico"),
            "Primary.TButton",
            "play",
            height=44,
        ).pack(fill="x", pady=(14, 0))

        flujo = self._tarjeta(
            inferior,
            "Flujo de trabajo",
            "Configura los procesos principales del sistema.",
            grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (8, 0)},
            simbolo="lista",
        )
        pasos = (
            ("01", "Periodo, niveles y asignaturas", "#2563EB", "Académico"),
            ("02", "Docentes, estudiantes y aulas", "#12946A", "Personas y aulas"),
            ("03", "Asignaciones y bloques horarios", "#6D3FD8", "Planificación"),
            ("04", "Matrículas y consultas", "#EE7A12", "Matrícula"),
        )
        for numero, texto, color, destino in pasos:
            FilaFlujo(flujo, numero, texto, color, lambda d=destino: self.mostrar_pagina(d)).pack(fill="x", pady=4)

        agenda = self._tarjeta(
            self.contenido,
            "Actividad planificada",
            "Bloques registrados en el periodo actual.",
            grid={"row": 3, "column": 0, "sticky": "nsew", "pady": (16, 0)},
            simbolo="grafica",
        )
        tabla = self._tabla(
            agenda,
            ("dia", "horas", "asignatura", "paralelo", "aula"),
            ("Día", "Horario", "Asignatura", "Paralelo", "Aula"),
            alturas=5,
            vacio=("No hay bloques planificados aún", "Comienza agregando bloques de horarios."),
        )
        for paralelo in periodo.paralelos if periodo else []:
            for asignacion in paralelo.asignaciones:
                for bloque in asignacion.horarios:
                    tabla.insert("", "end", values=(bloque.dia, f"{bloque.hora_inicio:%H:%M}–{bloque.hora_fin:%H:%M}", asignacion.asignatura.nombre, paralelo.codigo, bloque.aula.codigo_aula))

        if periodo and periodo.paralelos:
            vista = self._tarjeta(
                self.contenido,
                "Vista semanal",
                "Distribución visual por día y hora. Selecciona un paralelo para revisar sus bloques.",
                grid={"row": 4, "column": 0, "sticky": "ew", "pady": (16, 0)},
                simbolo="planificacion",
            )
            opciones = [f"{p.codigo} · {p.nivel.nombre} · {p.jornada}" for p in periodo.paralelos]
            _, paralelo_var, paralelo_combo = self._campo(vista, "Paralelo", valores=opciones)
            paralelo_var.set(opciones[0])
            lienzo = tk.Canvas(vista, height=548, bg=tema.WHITE, highlightthickness=0)
            lienzo.pack(fill="x", pady=(12, 0))
            leyenda = ttk.Frame(vista)
            leyenda.pack(fill="x", pady=(8, 0))
            for color, borde, texto in ((tema.BLUE_SOFT, "#4a83bd", "Teoría"), ("#e5f4e7", "#4b9660", "Práctica")):
                muestra = tk.Canvas(leyenda, width=16, height=16, bg=tema.WHITE, highlightthickness=0)
                muestra.create_rectangle(2, 2, 14, 14, fill=color, outline=borde)
                muestra.pack(side="left", padx=(0, 6))
                ttk.Label(leyenda, text=texto, style="CardMuted.TLabel").pack(side="left", padx=(0, 18))

            def dibujar(_evento=None):
                codigo = paralelo_var.get().split(" · ", 1)[0]
                seleccionado = next((p for p in periodo.paralelos if p.codigo == codigo), None)
                self._dibujar_semana(lienzo, seleccionado)

            paralelo_combo.bind("<<ComboboxSelected>>", dibujar)
            lienzo.bind("<Configure>", dibujar)

    def _dibujar_semana(self, canvas, paralelo):
        """Pinta una cuadrícula semanal sencilla para el paralelo seleccionado."""
        canvas.delete("all")
        ancho = max(canvas.winfo_width(), 640)
        alto_cabecera = 40
        inicio_y = alto_cabecera
        alto_hora = 30
        primera_hora = 7
        ultima_hora = 22
        ancho_hora = 62
        ancho_dia = (ancho - ancho_hora - 8) / len(DIAS)
        canvas.configure(scrollregion=(0, 0, ancho, alto_cabecera + (ultima_hora - primera_hora) * alto_hora))
        canvas.create_rectangle(0, 0, ancho, alto_cabecera, fill=tema.NAVY_2, outline="")
        canvas.create_text(ancho_hora / 2, alto_cabecera / 2, text="Hora", fill="white", font=(tema.FUENTE, 9, "bold"))
        for indice, dia in enumerate(DIAS):
            x0 = ancho_hora + indice * ancho_dia
            canvas.create_text(x0 + ancho_dia / 2, alto_cabecera / 2, text=nombre_dia(dia), fill="white", font=(tema.FUENTE, 9, "bold"))
            canvas.create_line(x0, inicio_y, x0, inicio_y + (ultima_hora - primera_hora) * alto_hora, fill=tema.BORDER)
        canvas.create_line(ancho_hora + len(DIAS) * ancho_dia, inicio_y, ancho_hora + len(DIAS) * ancho_dia, inicio_y + (ultima_hora - primera_hora) * alto_hora, fill=tema.BORDER)
        for hora in range(primera_hora, ultima_hora + 1):
            y = inicio_y + (hora - primera_hora) * alto_hora
            canvas.create_line(ancho_hora, y, ancho, y, fill=tema.BORDER)
            if hora < ultima_hora:
                canvas.create_text(ancho_hora - 8, y + 2, text=f"{hora:02}:00", anchor="ne", fill=tema.MUTED, font=(tema.FUENTE, 8))
        if paralelo is None:
            canvas.create_text(ancho / 2, inicio_y + 80, text="No hay paralelo seleccionado", fill=tema.MUTED, font=(tema.FUENTE, 10))
            return
        bloques = [(a, b) for a in paralelo.asignaciones for b in a.horarios]
        if not bloques:
            canvas.create_text(ancho / 2, inicio_y + 80, text="Este paralelo todavía no tiene bloques programados", fill=tema.MUTED, font=(tema.FUENTE, 10))
            return
        for asignacion, bloque in bloques:
            if bloque.dia not in DIAS:
                continue
            hora_inicio = bloque.hora_inicio.hour + bloque.hora_inicio.minute / 60
            hora_fin = bloque.hora_fin.hour + bloque.hora_fin.minute / 60
            y0 = inicio_y + (max(hora_inicio, primera_hora) - primera_hora) * alto_hora
            y1 = inicio_y + (min(hora_fin, ultima_hora) - primera_hora) * alto_hora
            if y1 <= y0:
                continue
            x0 = ancho_hora + DIAS.index(bloque.dia) * ancho_dia + 4
            x1 = x0 + ancho_dia - 8
            practica = bloque.tipo_sesion == "PRACTICA"
            relleno, borde = ("#e5f4e7", "#4b9660") if practica else (tema.BLUE_SOFT, "#4a83bd")
            canvas.create_rectangle(x0, y0 + 2, x1, y1 - 2, fill=relleno, outline=borde, width=1)
            detalle = f"{asignacion.asignatura.nombre}\n{asignacion.docente.nombre}\n{bloque.aula.codigo_aula} · {nombre_sesion(bloque.tipo_sesion)}\n{bloque.hora_inicio:%H:%M}–{bloque.hora_fin:%H:%M}"
            canvas.create_text(x0 + 8, y0 + 8, text=detalle, anchor="nw", width=max(40, ancho_dia - 24), fill=tema.INK, font=(tema.FUENTE, 8))

    # ------------------------------------------------------------------- académico
    def _pagina_academica(self):
        self._encabezado("Configuración académica", "Define el periodo, organiza niveles y asignaturas y abre paralelos.")
        if self.sistema.periodo is None:
            tarjeta = self._tarjeta(self.contenido, "Crear periodo", "Usa el formato AAAA-MM-DD para las fechas.", grid={"row": 1, "column": 0, "sticky": "ew"}, simbolo="planificacion")
            pares = self._formulario(tarjeta, [(t, None) for t in ("Código", "Nombre", "Fecha inicial (AAAA-MM-DD)", "Fecha final (AAAA-MM-DD)")])

            def crear_periodo():
                codigo, nombre, inicio, fin = [v.get().strip() for _, v, _ in pares]
                periodo = PeriodoAcademico(codigo, nombre, date.fromisoformat(inicio), date.fromisoformat(fin))
                self.sistema.establecer_periodo(periodo)

            self._boton(tarjeta, "Crear periodo", lambda: self._completar(crear_periodo), "Primary.TButton", "mas").pack(anchor="w", pady=(12, 0))
            self._tarjeta_periodos(2)
            return

        periodo = self.sistema.periodo
        estado = self._tarjeta(
            self.contenido,
            f"{periodo.nombre}",
            f"Código {periodo.codigo}   |   {periodo.fecha_inicio} — {periodo.fecha_fin}",
            grid={"row": 1, "column": 0, "sticky": "ew"},
            simbolo="reloj",
        )
        fila_estado = ttk.Frame(estado)
        fila_estado.pack(fill="x")
        Insignia(fila_estado, periodo.estado, "ok" if periodo.estado == PeriodoAcademico.ABIERTO else "aviso").pack(side="left")
        if periodo.estado == PeriodoAcademico.PLANIFICADO:
            self._boton(fila_estado, "Abrir periodo para planificación", lambda: self._completar(periodo.abrir_periodo), "Primary.TButton", "play").pack(side="right")

        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=2, column=0, sticky="nsew", pady=(16, 0))
        cuerpo.columnconfigure(0, weight=1, uniform="academico")
        cuerpo.columnconfigure(1, weight=1, uniform="academico")

        # Niveles
        tarjeta_nivel = self._tarjeta(cuerpo, "Niveles", "Crea niveles y asigna las materias que se dictan en ellos.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 8)}, simbolo="lista")
        numero_campo, nombre_campo = self._formulario(tarjeta_nivel, [("Número (1–9)", None), ("Nombre", None)])
        numero, nombre_nivel = numero_campo[1], nombre_campo[1]
        self._boton(tarjeta_nivel, "Registrar nivel", lambda: self._completar(lambda: self.sistema.registrar_nivel(Nivel(int(numero.get()), nombre_nivel.get()))), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 8))
        asignaturas = [f"{a.codigo} · {a.nombre}" for a in self.sistema.asignaturas.values()]
        niveles = list(self.sistema.niveles.values())
        if niveles and asignaturas:
            _, nivel_sel, _ = self._campo(tarjeta_nivel, "Nivel", valores=[f"{n.numero} · {n.nombre}" for n in niveles])
            _, asignatura_sel, _ = self._campo(tarjeta_nivel, "Asignatura", valores=asignaturas)

            def agregar_materia():
                nivel = next(n for n in niveles if f"{n.numero} · {n.nombre}" == nivel_sel.get())
                codigo = asignatura_sel.get().split(" · ", 1)[0]
                nivel.agregar_asignatura(self.sistema.asignaturas[codigo])

            self._boton(tarjeta_nivel, "Agregar asignatura al nivel", lambda: self._completar(agregar_materia), "Secondary.TButton", "mas").pack(anchor="w", pady=(9, 8))
        tabla_niveles = self._tabla(tarjeta_nivel, ("nivel", "asignaturas"), ("Nivel", "Asignaturas"), alturas=4)
        for nivel in niveles:
            tabla_niveles.insert("", "end", values=(f"{nivel.numero} · {nivel.nombre}", ", ".join(a.nombre for a in nivel.obtener_asignaturas()) or "—"))

        # Asignaturas
        tarjeta_asig = self._tarjeta(cuerpo, "Asignaturas", "Las horas son semanales.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (8, 0)}, simbolo="asignaturas")
        entradas = self._formulario(tarjeta_asig, [(e, None) for e in ("Código", "Nombre", "Créditos", "Horas teóricas", "Horas prácticas")])

        def registrar_asignatura():
            valores = [variable.get().strip() for _, variable, _ in entradas]
            self.sistema.registrar_asignatura(Asignatura(valores[0], valores[1], int(valores[2]), int(valores[3]), int(valores[4])))

        self._boton(tarjeta_asig, "Registrar asignatura", lambda: self._completar(registrar_asignatura), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 8))
        tabla_asig = self._tabla(tarjeta_asig, ("codigo", "nombre", "horas"), ("Código", "Nombre", "Horas (T/P)"), alturas=4)
        for asignatura in self.sistema.asignaturas.values():
            tabla_asig.insert("", "end", values=(asignatura.codigo, asignatura.nombre, f"{asignatura.horas_teoricas} / {asignatura.horas_practicas}"))

        # Paralelos
        tarjeta_par = self._tarjeta(self.contenido, "Paralelos", "Para crear un paralelo el periodo debe estar abierto.", grid={"row": 3, "column": 0, "sticky": "ew", "pady": (16, 0)}, simbolo="paralelos")
        if niveles:
            campos_par = self._formulario(
                tarjeta_par,
                [
                    ("Nivel del paralelo", [f"{n.numero} · {n.nombre}" for n in niveles]),
                    ("Código del paralelo", None),
                    ("Jornada", list(JORNADAS)),
                    ("Cupo máximo", None),
                ],
                columnas=4,
            )
            nivel_par, codigo_par, jornada, cupo = [c[1] for c in campos_par]

            def crear_paralelo():
                if periodo.estado != PeriodoAcademico.ABIERTO:
                    raise ValueError("Abre el periodo antes de crear paralelos.")
                nivel = next(n for n in niveles if f"{n.numero} · {n.nombre}" == nivel_par.get())
                periodo.agregar_paralelo(Paralelo(codigo_par.get(), jornada.get(), int(cupo.get()), nivel, periodo))

            self._boton(tarjeta_par, "Crear paralelo", lambda: self._completar(crear_paralelo), "Primary.TButton", "mas").pack(anchor="w", pady=(10, 8))
        tabla_par = self._tabla(tarjeta_par, ("codigo", "nivel", "jornada", "cupo"), ("Código", "Nivel", "Jornada", "Ocupación"), alturas=4)
        for paralelo in periodo.paralelos:
            tabla_par.insert("", "end", values=(paralelo.codigo, paralelo.nivel.nombre, paralelo.jornada, f"{paralelo.numero_estudiantes}/{paralelo.cupo_maximo}"))
        self._tarjeta_periodos(4)

    # ------------------------------------------------------------ personas y aulas
    def _pagina_personas(self):
        self._encabezado("Personas y aulas", "Registra docentes, estudiantes y aulas para habilitar la planificación.")
        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        for columna in range(2):
            cuerpo.columnconfigure(columna, weight=1, uniform="personas")

        docentes = self._tarjeta(cuerpo, "Docente", "El máximo de horas corresponde a la carga semanal.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 8), "pady": 8}, simbolo="usuario")
        doc_campos = self._formulario(docentes, [(t, None) for t in ("Nombre", "Correo", "Especialidad", "Máximo de horas semanales")])

        def registrar_docente():
            v = [x[1].get().strip() for x in doc_campos]
            doc = Docente(self.sistema.nuevo_id("usuario"), v[0], v[1], v[2], int(v[3]))
            self.sistema.registrar_usuario(doc)

        self._boton(docentes, "Registrar docente", lambda: self._completar(registrar_docente), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 0))

        estudiantes = self._tarjeta(cuerpo, "Estudiante", "Datos de identificación y carrera.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (8, 0), "pady": 8}, simbolo="personas")
        est_campos = self._formulario(estudiantes, [(t, None) for t in ("Nombre", "Correo", "Cédula (10 dígitos)", "Carrera")])

        def registrar_estudiante():
            v = [x[1].get().strip() for x in est_campos]
            estudiante = Estudiante(self.sistema.nuevo_id("usuario"), v[0], v[1], v[2], v[3])
            self.sistema.registrar_usuario(estudiante)

        self._boton(estudiantes, "Registrar estudiante", lambda: self._completar(registrar_estudiante), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 0))

        aulas = self._tarjeta(cuerpo, "Aula", "El formulario se adapta a los tipos registrados en el catálogo Factory Method.", grid={"row": 1, "column": 0, "sticky": "nsew", "padx": (0, 8), "pady": 8}, simbolo="aulas")
        creadores = self.servicio_aulas.tipos_disponibles()
        _, tipo_aula, control_tipo = self._campo(
            aulas,
            "Tipo de aula",
            valores=[f"{c.clave} · {c.nombre}" for c in creadores],
        )
        aula_campos = self._formulario(aulas, [(t, None) for t in ("Código", "Capacidad", "Piso", "Tiene proyector (sí/no)")])
        extras_frame = ttk.Frame(aulas)
        extras_frame.pack(fill="x")
        extras_vars = {}
        extras_campos = {}

        def actualizar_tipo(_evento=None):
            for widget in extras_frame.winfo_children():
                widget.destroy()
            extras_vars.clear()
            extras_campos.clear()
            creador = next((c for c in creadores if f"{c.clave} · {c.nombre}" == tipo_aula.get()), None)
            if creador is None:
                return
            for campo in self.servicio_aulas.campos_adicionales(creador.clave):
                opciones = ("Sí", "No") if campo.tipo == "booleano" else None
                _, variable, _ = self._campo(extras_frame, campo.etiqueta, valores=opciones)
                extras_vars[campo.nombre] = variable
                extras_campos[campo.nombre] = campo

        control_tipo.bind("<<ComboboxSelected>>", actualizar_tipo)

        def registrar_aula():
            v = [x[1].get().strip() for x in aula_campos]
            proyector = v[3].lower() in ("si", "sí", "s", "true", "1")
            if v[3].lower() not in ("si", "sí", "s", "true", "1", "no", "n", "false", "0"):
                raise ValueError("Indica sí o no para el proyector.")
            creador = next(c for c in creadores if f"{c.clave} · {c.nombre}" == tipo_aula.get())
            extras = {}
            for nombre, variable in extras_vars.items():
                valor = variable.get().strip()
                campo = extras_campos[nombre]
                if campo.tipo == "booleano":
                    extras[nombre] = valor == "Sí"
                else:
                    extras[nombre] = valor
            self.servicio_aulas.registrar_aula(
                creador.clave, v[0], int(v[1]), int(v[2]), proyector, **extras
            )

        self._boton(aulas, "Registrar aula", lambda: self._completar(registrar_aula), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 0))

        listado = self._tarjeta(cuerpo, "Registros actuales", "Docentes, estudiantes y aulas ya registrados.", grid={"row": 1, "column": 1, "sticky": "nsew", "padx": (8, 0), "pady": 8}, simbolo="lista")
        tabla = self._tabla(listado, ("tipo", "nombre", "detalle"), ("Tipo", "Nombre", "Detalle"), alturas=9, scroll=True)
        for usuario in self.sistema.usuarios.values():
            if isinstance(usuario, Docente):
                tabla.insert("", "end", values=("Docente", usuario.nombre, f"{usuario.especialidad} · {usuario.max_horas_semanales} h/sem"))
            elif isinstance(usuario, Estudiante):
                tabla.insert("", "end", values=("Estudiante", usuario.nombre, usuario.carrera))
        for aula in self.sistema.aulas.values():
            tabla.insert("", "end", values=(aula.tipo(), aula.codigo_aula, f"Capacidad {aula.capacidad}"))

        disponibilidad = self._tarjeta(cuerpo, "Disponibilidad docente", "Registra las franjas en que cada docente puede impartir clases.", grid={"row": 2, "column": 0, "columnspan": 2, "sticky": "ew", "pady": 8}, simbolo="reloj")
        lista_docentes = [u for u in self.sistema.usuarios.values() if isinstance(u, Docente)]
        campos_disp = self._formulario(
            disponibilidad,
            [
                ("Docente", [f"{d.id} · {d.nombre}" for d in lista_docentes]),
                ("Día", DIAS),
                ("Desde (HH:MM)", None),
                ("Hasta (HH:MM)", None),
            ],
            columnas=4,
        )
        docente_disp, dia_disp, inicio_disp, fin_disp = [c[1] for c in campos_disp]

        def agregar_disponibilidad():
            identificador = int(docente_disp.get().split(" · ", 1)[0])
            docente = self.sistema.usuarios[identificador]
            docente.agregar_disponibilidad(dia_disp.get(), time.fromisoformat(inicio_disp.get()), time.fromisoformat(fin_disp.get()))

        self._boton(disponibilidad, "Guardar disponibilidad", lambda: self._completar(agregar_disponibilidad), "Secondary.TButton", "mas").pack(anchor="w", pady=(10, 0))

    # ---------------------------------------------------------------- planificación
    def _aviso_periodo(self, titulo, texto):
        tarjeta = self._tarjeta(self.contenido, titulo, texto, grid={"row": 1, "column": 0, "sticky": "ew"}, simbolo="reloj")
        self._boton(tarjeta, "Ir a Configuración académica", lambda: self.mostrar_pagina("Académico"), "Primary.TButton", "flecha").pack(anchor="w")

    def _pagina_planificacion(self):
        self._encabezado("Planificación de horarios", "Asigna responsables y registra los bloques; el sistema valida restricciones al guardar.")
        periodo = self.sistema.periodo
        if periodo is None:
            self._aviso_periodo("Falta configurar el periodo", "Crea y abre un periodo desde Configuración académica antes de planificar.")
            return
        if periodo.estado != PeriodoAcademico.ABIERTO:
            self._aviso_periodo("Periodo no abierto", "Abre el periodo desde Configuración académica para modificar la planificación.")
            return
        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.columnconfigure(0, weight=2, uniform="plan")
        cuerpo.columnconfigure(1, weight=3, uniform="plan")
        asignacion_card = self._tarjeta(cuerpo, "Asignación académica", "Vincula una materia del nivel con un docente y un paralelo.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 8)}, simbolo="asignaturas")
        paralelos = periodo.paralelos
        docentes = [u for u in self.sistema.usuarios.values() if isinstance(u, Docente)]
        pares = [self._campo(asignacion_card, etiqueta, valores=valores) for etiqueta, valores in (
            ("Paralelo", [f"{p.codigo} · {p.nivel.nombre}" for p in paralelos]),
            ("Docente", [f"{d.id} · {d.nombre}" for d in docentes]),
        )]
        _, paralelo_sel, control_par = pares[0]
        _, docente_sel, _ = pares[1]
        _, asignatura_sel, control_asig = self._campo(asignacion_card, "Asignatura", valores=[])

        def materias_paralelo(*_):
            seleccionado = paralelo_sel.get().split(" · ", 1)[0]
            paralelo = next((p for p in paralelos if p.codigo == seleccionado), None)
            opciones = [f"{a.codigo} · {a.nombre}" for a in paralelo.nivel.obtener_asignaturas()] if paralelo else []
            control_asig.configure(values=opciones)
            asignatura_sel.set("")

        control_par.bind("<<ComboboxSelected>>", materias_paralelo)
        gestor = GestorHorarios(periodo, self.sistema.aulas)

        def crear_asignacion():
            codigo_par = paralelo_sel.get().split(" · ", 1)[0]
            paralelo = next(p for p in paralelos if p.codigo == codigo_par)
            id_doc = int(docente_sel.get().split(" · ", 1)[0])
            docente = self.sistema.usuarios[id_doc]
            codigo_asig = asignatura_sel.get().split(" · ", 1)[0]
            asignatura = self.sistema.asignaturas[codigo_asig]
            gestor.crear_asignacion(self.sistema.nuevo_id("asignacion"), docente, asignatura, paralelo)

        self._boton(asignacion_card, "Crear asignación", lambda: self._completar(crear_asignacion), "Primary.TButton", "mas").pack(anchor="w", pady=(12, 0))

        bloque_card = self._tarjeta(cuerpo, "Bloque horario", "Cada bloque debe respetar disponibilidad, aula, jornada y horas de la asignatura.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (8, 0)}, simbolo="planificacion")
        asignaciones = [(a, p) for p in paralelos for a in p.asignaciones]
        campos_bloque = self._formulario(
            bloque_card,
            [
                ("Asignación", [f"{a.id_asignacion} · {a.asignatura.nombre} · {p.codigo}" for a, p in asignaciones]),
                ("Día", DIAS),
                ("Hora inicial (HH:MM)", None),
                ("Hora final (HH:MM)", None),
                ("Aula", [f"{a.codigo_aula} · {a.tipo()}" for a in self.sistema.aulas.values()]),
                ("Tipo de sesión", ("TEORIA", "PRACTICA")),
            ],
        )
        asig_sel, dia, inicio, fin, aula_sel, tipo_sesion = [c[1] for c in campos_bloque]

        def crear_bloque():
            ident = int(asig_sel.get().split(" · ", 1)[0])
            asignacion = next(a for a, _ in asignaciones if a.id_asignacion == ident)
            codigo_aula = aula_sel.get().split(" · ", 1)[0]
            gestor.crear_horario(self.sistema.nuevo_id("horario"), asignacion, dia.get(), time.fromisoformat(inicio.get()), time.fromisoformat(fin.get()), self.sistema.aulas[codigo_aula], tipo_sesion.get())

        self._boton(bloque_card, "Agregar bloque", lambda: self._completar(crear_bloque), "Primary.TButton", "mas").pack(anchor="w", pady=(12, 0))

        agenda = self._tarjeta(self.contenido, "Horario del periodo", "Bloques programados en todos los paralelos. Selecciona uno para eliminarlo: los demás no se modifican.", grid={"row": 2, "column": 0, "sticky": "nsew", "pady": (16, 0)}, simbolo="lista")
        tabla = self._tabla(agenda, ("asignatura", "docente", "paralelo", "dia", "hora", "aula", "tipo"), ("Asignatura", "Docente", "Paralelo", "Día", "Hora", "Aula", "Sesión"), alturas=6, vacio=("No hay bloques planificados aún", "Comienza agregando bloques de horarios."), seleccionable=True)
        bloques = {}
        for paralelo in paralelos:
            for asignacion in paralelo.asignaciones:
                for horario in asignacion.horarios:
                    iid = str(horario.id_horario)
                    bloques[iid] = (asignacion, horario)
                    tabla.insert("", "end", iid=iid, values=(asignacion.asignatura.nombre, asignacion.docente.nombre, paralelo.codigo, horario.dia, f"{horario.hora_inicio:%H:%M}–{horario.hora_fin:%H:%M}", horario.aula.codigo_aula, horario.tipo_sesion))

        def describir_bloque(asignacion, horario):
            return f"{asignacion.asignatura.nombre} · {asignacion.paralelo.codigo} · {horario.dia} {horario.hora_inicio:%H:%M}–{horario.hora_fin:%H:%M} · aula {horario.aula.codigo_aula}"

        seleccionado = tk.StringVar(value="Ningún bloque seleccionado.")
        ttk.Label(agenda, textvariable=seleccionado, style="CardMuted.TLabel", wraplength=900, justify="left").pack(anchor="w", pady=(12, 0))
        tabla.al_seleccionar(lambda iid: seleccionado.set("Seleccionado: " + describir_bloque(*bloques[iid]) if iid in bloques else "Ningún bloque seleccionado."))

        def eliminar_bloque():
            elegido = tabla.selection()
            if not elegido:
                dialogos.showwarning("Eliminar bloque", "Selecciona en la tabla el bloque que deseas eliminar.", parent=self)
                return
            asignacion, horario = bloques[elegido[0]]
            if dialogos.askyesno(
                "Eliminar bloque",
                f"Se eliminará únicamente este bloque:\n\n{describir_bloque(asignacion, horario)}\n\nLos demás bloques y horarios no se modifican. ¿Continuar?",
                parent=self,
            ):
                self._completar(lambda: gestor.eliminar_horario(asignacion, horario))

        acciones_agenda = ttk.Frame(agenda)
        acciones_agenda.pack(fill="x", pady=(8, 0))
        self._boton(acciones_agenda, "Validar planificación", lambda: self._validar_plan(gestor), "Secondary.TButton", "check").pack(side="left", padx=(0, 8))
        self._boton(acciones_agenda, "Eliminar bloque seleccionado", eliminar_bloque, "Danger.TButton", state="normal" if bloques else "disabled").pack(side="left")
        self._crear_panel_generacion(self.contenido, paralelos, docentes)

    def _crear_panel_generacion(self, parent, paralelos, docentes):
        asignaturas = {
            asignatura.codigo: asignatura
            for paralelo in paralelos
            for asignatura in paralelo.nivel.obtener_asignaturas()
        }
        aviso = self._tarjeta(
            parent,
            "Generación automática",
            "Define los docentes habilitados por asignatura. La propuesta se puede revisar antes de aplicarla.",
            grid={"row": 3, "column": 0, "sticky": "ew", "pady": (16, 0)},
            simbolo="reloj",
        )
        if not asignaturas:
            ttk.Label(
                aviso,
                text="No hay asignaturas asociadas a los paralelos del periodo.",
                style="CardMuted.TLabel",
            ).pack(anchor="w", pady=(8, 0))
            return

        valores = [f"{a.codigo} · {a.nombre}" for a in sorted(asignaturas.values(), key=lambda a: (a.nombre.casefold(), a.codigo))]
        _, materia_sel, control_materia = self._campo(aviso, "Asignatura", valores=valores)
        ttk.Label(
            aviso,
            text="Selecciona uno o más docentes compatibles. Esta lista se guarda en el JSON del sistema.",
            style="CardMuted.TLabel",
            wraplength=850,
        ).pack(anchor="w", pady=(3, 5))

        marco_lista = ttk.Frame(aviso)
        marco_lista.pack(fill="x", pady=(4, 8))
        docentes = sorted(docentes, key=lambda d: d.id)
        lista = ctk.CTkScrollableFrame(
            marco_lista,
            fg_color="#FBFCFE",
            border_color=tema.BORDER,
            border_width=1,
            corner_radius=12,
            height=170,
        )
        lista.pack(fill="x", expand=True)
        docente_vars = {}
        for docente in docentes:
            seleccion = tk.BooleanVar(value=False)
            docente_vars[docente.id] = seleccion
            ctk.CTkCheckBox(
                lista,
                text=f"{docente.nombre} · {docente.especialidad}",
                variable=seleccion,
                text_color=tema.INK,
                fg_color=tema.BLUE,
                hover_color=tema.BLUE_HOVER,
                border_color="#A9BBD6",
                corner_radius=6,
                font=tema.F_TEXTO,
            ).pack(anchor="w", fill="x", padx=10, pady=7)

        estado_matriz = tk.StringVar(value="")
        ttk.Label(aviso, textvariable=estado_matriz, style="CardMuted.TLabel").pack(anchor="w", pady=(0, 8))

        def actualizar_seleccion(*_):
            codigo = materia_sel.get().split(" · ", 1)[0]
            ids_guardados = self.sistema.candidatos_docente.get(codigo, ())
            for identificador, variable in docente_vars.items():
                variable.set(identificador in ids_guardados)
            cantidad = len(self.sistema.candidatos_docente.get(codigo, ()))
            estado_matriz.set(f"{cantidad} docente(s) habilitado(s) para esta asignatura.")

        control_materia.bind("<<ComboboxSelected>>", actualizar_seleccion)
        actualizar_seleccion()

        acciones = ttk.Frame(aviso)
        acciones.pack(fill="x", pady=(4, 0))

        def guardar_candidatos():
            codigo = materia_sel.get().split(" · ", 1)[0]
            if codigo not in asignaturas:
                raise ValueError("Selecciona una asignatura.")
            ids = [identificador for identificador, variable in docente_vars.items() if variable.get()]
            self.sistema.establecer_candidatos_docente(codigo, ids)

        self._boton(acciones, "Guardar docentes compatibles", lambda: self._completar(guardar_candidatos), "Secondary.TButton", "guardar").pack(side="left", padx=(0, 8))
        self._boton(
            acciones,
            "Generar propuesta",
            self._generar_horario,
            "Primary.TButton",
            "play",
            state="normal" if docentes else "disabled",
        ).pack(side="left")

    def _generar_horario(self):
        try:
            por_id = {
                usuario.id: usuario
                for usuario in self.sistema.usuarios.values()
                if isinstance(usuario, Docente)
            }
            candidatos = {
                codigo: tuple(por_id[identificador] for identificador in ids)
                for codigo, ids in self.sistema.candidatos_docente.items()
            }
            self.servicio_generacion = ServicioGeneracion(self.sistema, candidatos)
            resultado = self.servicio_generacion.generar()
        except (ValueError, KeyError, TypeError) as error:
            dialogos.showerror("No se pudo generar", str(error), parent=self)
            return

        if not resultado.exito:
            self.servicio_generacion = None
            detalle = resultado.motivo
            if resultado.paralelos_omitidos:
                detalle += "\n\nSe conservaron los paralelos ya asignados: " + ", ".join(resultado.paralelos_omitidos) + "."
            dialogos.showwarning("No hay propuesta completa", detalle, parent=self)
            return
        self._mostrar_propuesta_generacion(resultado)

    def _mostrar_propuesta_generacion(self, resultado):
        propuesta = resultado.propuesta
        ventana = ctk.CTkToplevel(self)
        ventana.title("Revisar propuesta de horario")
        ventana.configure(fg_color=tema.CANVAS)
        ventana.geometry("1060x640")
        ventana.minsize(840, 460)
        ventana.transient(self)
        cuerpo = ctk.CTkFrame(
            ventana,
            fg_color=tema.WHITE,
            border_color=tema.BORDER,
            border_width=1,
            corner_radius=tema.RADIO_TARJETA,
        )
        cuerpo.pack(fill="both", expand=True, padx=20, pady=20)
        interior = ttk.Frame(cuerpo)
        interior.pack(fill="both", expand=True, padx=22, pady=20)
        cabecera = ttk.Frame(interior)
        cabecera.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(cabecera, text="", image=icono("planificacion", 26, tema.BLUE)).pack(side="left", padx=(0, 10))
        textos = ttk.Frame(cabecera)
        textos.pack(side="left", fill="x", expand=True)
        ttk.Label(textos, text="Revisar propuesta de horario", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(textos, text=resultado.motivo, wraplength=900, style="CardMuted.TLabel", justify="left").pack(anchor="w", pady=(2, 0))
        if resultado.paralelos_omitidos:
            ttk.Label(
                interior,
                text="Se mantienen sin cambios los paralelos ya asignados: " + ", ".join(resultado.paralelos_omitidos) + ".",
                style="CardMuted.TLabel",
            ).pack(anchor="w", pady=(0, 8))

        botones = ttk.Frame(interior)
        botones.pack(side="bottom", fill="x", pady=(14, 0))
        columnas = ("paralelo", "asignatura", "docente", "dia", "hora", "aula", "sesion")
        tabla = ttk.Treeview(interior, columns=columnas, show="headings", height=380, scroll=True, vacio=("La propuesta no contiene bloques", ""))
        titulos = ("Paralelo", "Asignatura", "Docente", "Día", "Horario", "Aula", "Sesión")
        anchos = (85, 220, 160, 105, 115, 95, 95)
        for columna, titulo, ancho in zip(columnas, titulos, anchos):
            tabla.heading(columna, text=titulo)
            tabla.column(columna, width=ancho, minwidth=70, anchor="w")
        tabla.pack(fill="both", expand=True)

        docentes = {
            d.id: d for d in self.sistema.usuarios.values() if isinstance(d, Docente)
        }
        for bloque in propuesta.bloques:
            asignatura = self.sistema.asignaturas[bloque.codigo_asignatura]
            docente = docentes[bloque.id_docente]
            tabla.insert(
                "",
                "end",
                values=(
                    bloque.codigo_paralelo,
                    asignatura.nombre,
                    docente.nombre,
                    bloque.dia,
                    f"{bloque.hora_inicio:%H:%M}-{bloque.hora_fin:%H:%M}",
                    bloque.codigo_aula,
                    bloque.tipo_sesion,
                ),
            )

        def descartar():
            self.servicio_generacion.descartar()
            self.servicio_generacion = None
            ventana.destroy()

        def aceptar():
            try:
                creadas = self.servicio_generacion.aceptar()
            except (ValueError, KeyError, TypeError) as error:
                dialogos.showerror("No se pudo aplicar la propuesta", str(error), parent=ventana)
                return
            self.servicio_generacion = None
            ventana.destroy()
            self.mostrar_pagina("Planificación")
            try:
                self.almacen.guardar(self.sistema)
            except (OSError, ValueError) as error:
                self._fijar_estado("Horario aplicado; falta guardar", "aviso")
                dialogos.showwarning(
                    "Horario aplicado en memoria",
                    f"Se crearon {len(creadas)} asignaciones, pero no se pudo guardar el JSON: {error}\nUsa Guardar cambios para volver a intentarlo.",
                    parent=self,
                )
                return
            self._fijar_estado("Horario generado y guardado", "ok")
            dialogos.showsuccess(
                "Horario generado",
                f"Propuesta aceptada: {len(creadas)} asignacion(es) creada(s) y guardada(s).",
                parent=self,
            )

        self._boton(botones, "Descartar", descartar, "Secondary.TButton").pack(side="right", padx=(8, 0))
        self._boton(botones, "Aceptar y guardar", aceptar, "Primary.TButton", "check").pack(side="right")
        ventana.protocol("WM_DELETE_WINDOW", descartar)
        ventana.after(150, lambda: self._modal(ventana))

    @staticmethod
    def _modal(ventana):
        """Convierte una ventana secundaria en modal una vez visible."""
        try:
            ventana.wait_visibility()
            ventana.grab_set()
            ventana.focus_set()
        except tk.TclError:
            pass

    def _validar_plan(self, gestor):
        observaciones = gestor.validar_planificacion()
        if not observaciones:
            dialogos.showsuccess("Validación de planificación", "La planificación está completa según las validaciones del sistema.", parent=self)
        else:
            dialogos.mostrar_texto(
                "Validación de planificación",
                "Pendientes:\n\n• " + "\n• ".join(observaciones),
                parent=self,
                tipo="aviso",
            )

    # -------------------------------------------------------------------- matrícula
    def _pagina_matricula(self):
        self._encabezado("Matrícula", "Registra solicitudes y confirma al estudiante en un paralelo disponible.")
        periodo = self.sistema.periodo
        if periodo is None:
            self._tarjeta(self.contenido, "No hay periodo activo", "Configura el periodo académico antes de registrar matrículas.", grid={"row": 1, "column": 0, "sticky": "ew"}, simbolo="reloj")
            return
        estudiantes = [u for u in self.sistema.usuarios.values() if isinstance(u, Estudiante)]
        paralelos = periodo.paralelos
        tarjeta = self._tarjeta(self.contenido, "Gestión de matrícula", f"Periodo: {periodo.nombre} · {periodo.estado}", grid={"row": 1, "column": 0, "sticky": "ew"}, simbolo="matricula")
        campos = self._formulario(
            tarjeta,
            [
                ("Estudiante", [f"{e.id} · {e.nombre}" for e in estudiantes]),
                ("Paralelo", [f"{p.codigo} · {p.nivel.nombre} · {p.numero_estudiantes}/{p.cupo_maximo}" for p in paralelos]),
            ],
        )
        estudiante_sel, paralelo_sel = campos[0][1], campos[1][1]

        def estudiante_actual():
            ident = int(estudiante_sel.get().split(" · ", 1)[0])
            return next(e for e in estudiantes if e.id == ident)

        def solicitar():
            FachadaMatricula(self.sistema).solicitar_matricula(estudiante_actual().id)

        def confirmar():
            estudiante = estudiante_actual()
            codigo = paralelo_sel.get().split(" · ", 1)[0]
            FachadaMatricula(self.sistema).confirmar_matricula(estudiante.id, codigo)

        def consultar_horario():
            try:
                estudiante = estudiante_actual()
                consulta = ConsultaHorarios(periodo).por_estudiante(estudiante)
                texto = "\n".join(consulta.mostrar())
            except (ValueError, KeyError, TypeError, StopIteration) as error:
                if isinstance(error, StopIteration):
                    error = ValueError("Selecciona un estudiante.")
                dialogos.showerror("No se pudo consultar", str(error), parent=self)
                return
            dialogos.mostrar_texto(f"Horario · {estudiante.nombre}", texto, parent=self)

        acciones = ttk.Frame(tarjeta)
        acciones.pack(fill="x", pady=(10, 0))
        self._boton(acciones, "Crear solicitud", lambda: self._completar(solicitar), "Secondary.TButton", "mas").pack(side="left", padx=(0, 8))
        self._boton(acciones, "Consultar horario", consultar_horario, "Secondary.TButton", "planificacion").pack(side="left", padx=(0, 8))
        self._boton(acciones, "Confirmar en paralelo", lambda: self._completar(confirmar), "Primary.TButton", "check").pack(side="left")

        listado = self._tarjeta(self.contenido, "Matrículas registradas", "Historial de solicitudes y confirmaciones.", grid={"row": 2, "column": 0, "sticky": "nsew", "pady": (16, 0)}, simbolo="lista")
        tabla = self._tabla(listado, ("estudiante", "fecha", "paralelo", "estado"), ("Estudiante", "Fecha", "Paralelo", "Estado"), alturas=8, vacio=("No hay matrículas registradas", "Crea una solicitud para empezar."))
        for estudiante in estudiantes:
            for matricula in estudiante.matriculas:
                tabla.insert("", "end", values=(estudiante.nombre, matricula.fecha, matricula.paralelo.codigo if matricula.paralelo else "—", matricula.estado))

    # ------------------------------------------------------------------ exportación
    def _pagina_exportacion(self):
        self._encabezado("Exportar horarios", "Descarga la planificación actual en un formato listo para compartir.")
        formatos = self.servicio_exportacion.formatos()
        disponibles = ttk.Frame(self.contenido)
        disponibles.grid(row=2, column=0, sticky="ew", pady=(16, 0))
        for columna in range(max(len(formatos), 1)):
            disponibles.columnconfigure(columna, weight=1, uniform="formatos")

        try:
            resumen = self.servicio_exportacion.verificar_horario()
            texto_estado = (
                f"{resumen.nombre_periodo} · {resumen.total_bloques} bloques · "
                f"{len(resumen.paralelos)} paralelo(s)"
            )
            hay_horario = True
        except HorarioNoGenerado as error:
            texto_estado = str(error)
            hay_horario = False

        estado = self._tarjeta(
            self.contenido,
            "Estado de la planificación",
            texto_estado,
            grid={"row": 1, "column": 0, "sticky": "ew"},
            simbolo="check" if hay_horario else "reloj",
        )
        Insignia(
            estado,
            "LISTO PARA EXPORTAR" if hay_horario else "FALTAN BLOQUES HORARIOS",
            "ok" if hay_horario else "aviso",
        ).pack(anchor="w")

        for indice, exportador in enumerate(formatos):
            tarjeta = self._tarjeta(
                disponibles,
                exportador.nombre,
                f"Formato {exportador.extension.upper()} · Genera el horario completo con todos los paralelos programados.",
                grid={"row": 0, "column": indice, "sticky": "nsew", "padx": (0 if indice == 0 else 8, 8 if indice < len(formatos) - 1 else 0)},
                simbolo="exportar",
            )
            self._boton(
                tarjeta,
                f"Guardar {exportador.nombre}",
                lambda exp=exportador: self._exportar_horario(exp),
                "Primary.TButton",
                "exportar",
                state="normal" if hay_horario else "disabled",
            ).pack(anchor="w", pady=(8, 0))

    def _exportar_horario(self, exportador):
        try:
            sugerido = self.servicio_exportacion.destino_sugerido(exportador.nombre)
            destino = filedialog.asksaveasfilename(
                parent=self,
                title=f"Guardar horario en {exportador.nombre}",
                initialdir=str(sugerido.parent),
                initialfile=sugerido.name,
                defaultextension=exportador.extension,
                filetypes=[(exportador.nombre, f"*{exportador.extension}")],
            )
            if not destino:
                return
            ruta = Path(destino)
            if ruta.exists() and not dialogos.askyesno(
                "Reemplazar archivo",
                f"{ruta.name} ya existe. ¿Deseas reemplazarlo?",
                parent=self,
            ):
                return
            resultado = self.servicio_exportacion.exportar(exportador.nombre, ruta)
            dialogos.showsuccess("Exportación completa", f"Horario guardado en:\n{resultado}", parent=self)
        except (ValueError, OSError, ImportError, HorarioNoGenerado) as error:
            dialogos.showerror("No se pudo exportar", str(error), parent=self)

    def _cerrar(self):
        try:
            self.almacen.guardar(self.sistema)
        except (OSError, ValueError) as error:
            salir = dialogos.askyesno("No se guardaron los datos", f"Ocurrió un error al guardar:\n{error}\n\n¿Deseas cerrar de todos modos?", parent=self)
            if not salir:
                return
        self.destroy()


if __name__ == "__main__":
    SCHOSApp().mainloop()

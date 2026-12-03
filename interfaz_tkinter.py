"""Interfaz de escritorio para SCHOS, basada en Tkinter y ttk."""

from __future__ import annotations

import tkinter as tk
from datetime import date, time
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from aplicacion import SistemaSCHOS
from configuracion import DIAS, JORNADAS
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
from servicios.renderizador_horario import nombre_dia, nombre_sesion


PALETA = {
    "fondo": "#f4f6fa",
    "blanco": "#ffffff",
    "tinta": "#17243a",
    "suave": "#66758b",
    "azul": "#234b78",
    "azul_oscuro": "#173453",
    "azul_claro": "#e8f0fa",
    "verde": "#238267",
    "borde": "#e1e7ef",
    "sidebar": "#142a43",
    "sidebar_texto": "#d5e0ec",
    "sidebar_activo": "#264767",
    "ambar": "#a96a12",
}


class SCHOSApp(tk.Tk):
    """Ventana principal y flujo de interacción de SCHOS."""

    def __init__(self, ruta_datos=None):
        super().__init__()
        self.title("SCHOS · Gestión académica")
        self.geometry("1360x860")
        self.minsize(1120, 720)
        self.configure(bg=PALETA["fondo"])
        if ruta_datos is None:
            ruta_datos = Path(__file__).resolve().parent / "datos" / "schos.json"
        self.almacen = AlmacenJSON(ruta_datos)
        try:
            self.sistema = self.almacen.cargar()
        except (OSError, ValueError) as error:
            self.sistema = SistemaSCHOS()
            messagebox.showwarning(
                "No se cargaron los datos",
                f"Se abrirá un sistema vacío. Revisa el archivo de datos.\n\n{error}",
                parent=self,
            )
        self.servicio_aulas = ServicioRegistroAulas(self.sistema, crear_catalogo_por_defecto())
        self.servicio_exportacion = ServicioExportacion(
            HorarioDelSistema(self.sistema), exportadores_por_defecto()
        )
        self.estado = tk.StringVar(value="Datos guardados")
        self.pagina_actual = "Inicio"
        self._configurar_estilos()
        self._crear_estructura()
        self.mostrar_pagina("Inicio")
        self.protocol("WM_DELETE_WINDOW", self._cerrar)

    def _configurar_estilos(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure("TFrame", background=PALETA["fondo"])
        estilo.configure("Card.TFrame", background=PALETA["blanco"])
        estilo.configure("TLabel", background=PALETA["fondo"], foreground=PALETA["tinta"], font=("Segoe UI", 10))
        estilo.configure("Card.TLabel", background=PALETA["blanco"], foreground=PALETA["tinta"], font=("Segoe UI", 10))
        estilo.configure("Muted.TLabel", background=PALETA["fondo"], foreground=PALETA["suave"], font=("Segoe UI", 9))
        estilo.configure("CardMuted.TLabel", background=PALETA["blanco"], foreground=PALETA["suave"], font=("Segoe UI", 9))
        estilo.configure("Title.TLabel", background=PALETA["fondo"], foreground=PALETA["tinta"], font=("Segoe UI Semibold", 23))
        estilo.configure("CardTitle.TLabel", background=PALETA["blanco"], foreground=PALETA["tinta"], font=("Segoe UI Semibold", 13))
        estilo.configure("Metric.TLabel", background=PALETA["blanco"], foreground=PALETA["azul"], font=("Segoe UI Semibold", 26))
        estilo.configure("Primary.TButton", background=PALETA["azul"], foreground="white", padding=(13, 9), font=("Segoe UI Semibold", 9), borderwidth=0)
        estilo.map("Primary.TButton", background=[("active", PALETA["azul_oscuro"]), ("disabled", "#aeb9c7")])
        estilo.configure("Secondary.TButton", background=PALETA["azul_claro"], foreground=PALETA["azul"], padding=(11, 8), borderwidth=0)
        estilo.map("Secondary.TButton", background=[("active", "#d9e6f5")])
        estilo.configure("Treeview", background=PALETA["blanco"], fieldbackground=PALETA["blanco"], foreground=PALETA["tinta"], rowheight=32, borderwidth=0, font=("Segoe UI", 9))
        estilo.configure("Treeview.Heading", background="#edf2f8", foreground=PALETA["suave"], font=("Segoe UI Semibold", 9), padding=(8, 9), borderwidth=0)
        estilo.map("Treeview", background=[("selected", PALETA["azul_claro"])], foreground=[("selected", PALETA["tinta"])])
        estilo.configure("TEntry", padding=8, fieldbackground=PALETA["blanco"])
        estilo.configure("TCombobox", padding=7, fieldbackground=PALETA["blanco"])

    def _crear_estructura(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self.sidebar = tk.Frame(self, bg=PALETA["sidebar"], width=226)
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)
        marca = tk.Frame(self.sidebar, bg=PALETA["sidebar"])
        marca.pack(fill="x", padx=20, pady=(22, 26))
        ruta_logo = Path(__file__).resolve().parent / "assets" / "logo_schos_blanco.png"
        ruta_icono = Path(__file__).resolve().parent / "assets" / "logo_schos.png"
        self.logo_marca = None
        if ruta_logo.exists():
            try:
                from PIL import Image, ImageTk
                imagen = Image.open(ruta_logo).convert("RGBA")
                imagen.thumbnail((170, 136), Image.Resampling.LANCZOS)
                self.logo_marca = ImageTk.PhotoImage(imagen)
                icono = Image.open(ruta_icono).convert("RGBA")
                icono.thumbnail((48, 48), Image.Resampling.LANCZOS)
                self.logo_icono = ImageTk.PhotoImage(icono)
            except ImportError:
                imagen = tk.PhotoImage(file=str(ruta_logo))
                factor = max(1, (imagen.width() + 169) // 170)
                self.logo_marca = imagen.subsample(factor, factor)
                icono = tk.PhotoImage(file=str(ruta_icono))
                self.logo_icono = icono.subsample(max(1, (icono.width() + 47) // 48))
            tk.Label(marca, image=self.logo_marca, bg=PALETA["sidebar"]).pack(anchor="center", pady=(0, 7))
            self.iconphoto(True, self.logo_icono)
        else:
            tk.Label(marca, text="SCHOS", bg=PALETA["sidebar"], fg="white", font=("Segoe UI Semibold", 20)).pack(anchor="center")
        tk.Label(marca, text="GESTI\u00d3N ACAD\u00c9MICA", bg=PALETA["sidebar"], fg="#b8c9dc", font=("Segoe UI Semibold", 8)).pack(anchor="center")
        tk.Label(self.sidebar, text="ESPACIO DE TRABAJO", bg=PALETA["sidebar"], fg="#8098b0", font=("Segoe UI Semibold", 8)).pack(anchor="w", padx=21, pady=(0, 10))
        for nombre, icono in (("Inicio", "⌂"), ("Académico", "▦"), ("Personas y aulas", "◉"), ("Planificación", "▤"), ("Matrícula", "＋"), ("Exportar horarios", "⇩")):
            boton = tk.Button(
                self.sidebar,
                text=f"{icono}   {nombre}",
                anchor="w",
                command=lambda pagina=nombre: self.mostrar_pagina(pagina),
                bg=PALETA["sidebar"],
                fg=PALETA["sidebar_texto"],
                activebackground=PALETA["sidebar_activo"],
                activeforeground="white",
                relief="flat",
                bd=0,
                padx=19,
                pady=12,
                font=("Segoe UI", 10),
                cursor="hand2",
            )
            boton.pack(fill="x", padx=10, pady=2)
            boton.bind("<Enter>", lambda e, b=boton: b.configure(bg=PALETA["sidebar_activo"]))
            boton.bind("<Leave>", lambda e, b=boton: self._restaurar_boton(b))
            boton.pagina = nombre
            if not hasattr(self, "botones_nav"):
                self.botones_nav = []
            self.botones_nav.append(boton)
        tk.Frame(self.sidebar, bg="#34506c", height=1).pack(fill="x", padx=18, pady=(25, 14))
        tk.Label(self.sidebar, text="Proyecto de clase · POO", bg=PALETA["sidebar"], fg="#98aec4", font=("Segoe UI", 9)).pack(anchor="w", padx=21)

        self.area = ttk.Frame(self)
        self.area.grid(row=0, column=1, sticky="nsew")
        self.area.rowconfigure(1, weight=1)
        self.area.columnconfigure(0, weight=1)
        self.topbar = tk.Frame(self.area, bg=PALETA["blanco"], height=65)
        self.topbar.grid(row=0, column=0, sticky="ew")
        self.topbar.grid_propagate(False)
        tk.Label(self.topbar, text="Sistema de Organización de Horarios Académicos", bg=PALETA["blanco"], fg=PALETA["suave"], font=("Segoe UI", 10)).pack(side="left", padx=28)
        self.estado_lbl = tk.Label(self.topbar, textvariable=self.estado, bg=PALETA["blanco"], fg=PALETA["verde"], font=("Segoe UI", 9))
        self.estado_lbl.pack(side="right", padx=(0, 14))
        ttk.Button(self.topbar, text="Guardar cambios", style="Secondary.TButton", command=self.guardar).pack(side="right", pady=10)

        self.canvas = tk.Canvas(self.area, bg=PALETA["fondo"], highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.scroll = ttk.Scrollbar(self.area, orient="vertical", command=self.canvas.yview)
        self.scroll.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.contenido = ttk.Frame(self.canvas, padding=(30, 25, 30, 28))
        self.ventana_contenido = self.canvas.create_window((0, 0), window=self.contenido, anchor="nw")
        self.contenido.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda evento: self.canvas.itemconfigure(self.ventana_contenido, width=evento.width))
        self.canvas.bind_all("<MouseWheel>", self._rueda)
        self.contenido.columnconfigure(0, weight=1)
        self.area.bind("<Configure>", lambda _e: self._ajustar_sidebar())

    def _ajustar_sidebar(self):
        alto = max(self.winfo_height(), 720)
        self.sidebar.configure(height=alto)

    def _rueda(self, evento):
        self.canvas.yview_scroll(int(-evento.delta / 120), "units")

    def _restaurar_boton(self, boton):
        color = PALETA["sidebar_activo"] if boton.pagina == self.pagina_actual else PALETA["sidebar"]
        boton.configure(bg=color)

    def _limpiar(self):
        for widget in self.contenido.winfo_children():
            widget.destroy()

    def _encabezado(self, titulo, subtitulo):
        if titulo == "Panel de control":
            bloque = tk.Frame(self.contenido, bg="#173f70", height=112)
            bloque.grid(row=0, column=0, sticky="ew", pady=(0, 22))
            bloque.grid_propagate(False)
            tk.Frame(bloque, bg="#4d9cff", width=5).pack(side="left", fill="y")
            icono = tk.Canvas(bloque, width=58, height=58, bg="#e8f0fa", highlightthickness=0)
            icono.pack(side="left", padx=(22, 16))
            icono.create_rectangle(12, 13, 46, 47, fill="white", outline="#1d5da8", width=2)
            icono.create_rectangle(12, 13, 46, 23, fill="#1d5da8", outline="#1d5da8")
            icono.create_line(21, 9, 21, 17, fill="#1d5da8", width=3)
            icono.create_line(37, 9, 37, 17, fill="#1d5da8", width=3)
            for x in (21, 29, 37):
                for y in (31, 39):
                    icono.create_rectangle(x - 2, y - 2, x + 2, y + 2, fill="#5b8fcd", outline="")
            textos = tk.Frame(bloque, bg="#173f70")
            textos.pack(side="left", fill="both", expand=True, pady=23)
            tk.Label(textos, text="Bienvenido al panel de control", bg="#173f70", fg="white", font=("Segoe UI Semibold", 20)).pack(anchor="w")
            tk.Label(textos, text=subtitulo, bg="#173f70", fg="#d6e4f4", font=("Segoe UI", 10)).pack(anchor="w", pady=(5, 0))
            return
        bloque = ttk.Frame(self.contenido)
        bloque.grid(row=0, column=0, sticky="ew", pady=(0, 22))
        ttk.Label(bloque, text=titulo, style="Title.TLabel").pack(anchor="w")
        ttk.Label(bloque, text=subtitulo, style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

    def _tarjeta(self, parent, titulo=None, texto=None, grid=None):
        tarjeta = tk.Frame(parent, bg=PALETA["blanco"], highlightbackground=PALETA["borde"], highlightthickness=1, bd=0)
        tarjeta.grid(**(grid or {}))
        tarjeta.columnconfigure(0, weight=1)
        interior = ttk.Frame(tarjeta, style="Card.TFrame", padding=18)
        interior.pack(fill="both", expand=True)
        if titulo:
            ttk.Label(interior, text=titulo, style="CardTitle.TLabel").pack(anchor="w")
        if texto:
            ttk.Label(interior, text=texto, style="CardMuted.TLabel", wraplength=680).pack(anchor="w", pady=(4, 12))
        return interior

    def _campo(self, parent, etiqueta, variable=None, valores=None, ancho=28, place="pack"):
        caja = ttk.Frame(parent, style="Card.TFrame")
        ttk.Label(caja, text=etiqueta, style="CardMuted.TLabel").pack(anchor="w", pady=(0, 5))
        if variable is None:
            variable = tk.StringVar()
        if valores is None:
            control = ttk.Entry(caja, textvariable=variable, width=ancho)
        else:
            control = ttk.Combobox(caja, textvariable=variable, values=valores, width=ancho, state="readonly")
        control.pack(fill="x")
        if place == "pack":
            caja.pack(fill="x", pady=5)
        return caja, variable, control

    @staticmethod
    def _tabla(parent, columnas, encabezados, alturas=6):
        marco = ttk.Frame(parent, style="Card.TFrame")
        marco.pack(fill="both", expand=True, pady=(12, 0))
        tabla = ttk.Treeview(marco, columns=columnas, show="headings", height=alturas)
        for col, titulo in zip(columnas, encabezados):
            tabla.heading(col, text=titulo)
            tabla.column(col, width=135, anchor="w")
        scroll = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        tabla.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return tabla

    def _completar(self, callback):
        try:
            callback()
            self.guardar(silencioso=True)
            self.mostrar_pagina(self.pagina_actual)
        except (ValueError, OSError, KeyError, TypeError, StopIteration) as error:
            if isinstance(error, StopIteration):
                error = ValueError("Selecciona una opción válida en cada lista.")
            messagebox.showerror("No se pudo completar", str(error), parent=self)

    def guardar(self, silencioso=False):
        try:
            self.almacen.guardar(self.sistema)
            self.estado.set("Guardado ahora")
            self.estado_lbl.configure(fg=PALETA["verde"])
            if not silencioso:
                messagebox.showinfo("SCHOS", "Los datos se guardaron correctamente.", parent=self)
        except (OSError, ValueError) as error:
            self.estado.set("No se pudo guardar")
            self.estado_lbl.configure(fg="#b44343")
            if not silencioso:
                messagebox.showerror("Error al guardar", str(error), parent=self)

    def mostrar_pagina(self, nombre):
        self.pagina_actual = nombre
        for boton in getattr(self, "botones_nav", []):
            self._restaurar_boton(boton)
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

    def _pagina_inicio(self):
        self._encabezado("Panel de control", "Resumen del periodo académico y acceso a las tareas habituales.")
        resumen = ttk.Frame(self.contenido)
        resumen.grid(row=1, column=0, sticky="ew")
        for columna in range(4):
            resumen.columnconfigure(columna, weight=1, uniform="metricas")
        metricas = (
            ("PERSONAS", len(self.sistema.usuarios)),
            ("AULAS", len(self.sistema.aulas)),
            ("ASIGNATURAS", len(self.sistema.asignaturas)),
            ("PARALELOS", len(self.sistema.periodo.paralelos) if self.sistema.periodo else 0),
        )
        for columna, (etiqueta, valor) in enumerate(metricas):
            tarjeta = self._tarjeta(resumen, grid={"row": 0, "column": columna, "sticky": "nsew", "padx": (0 if columna == 0 else 7, 7 if columna < 3 else 0)})
            ttk.Label(tarjeta, text=etiqueta, style="CardMuted.TLabel").pack(anchor="w")
            ttk.Label(tarjeta, text=str(valor), style="Metric.TLabel").pack(anchor="w", pady=(7, 0))

        inferior = ttk.Frame(self.contenido)
        inferior.grid(row=2, column=0, sticky="nsew", pady=(16, 0))
        inferior.columnconfigure(0, weight=3)
        inferior.columnconfigure(1, weight=2)
        periodo = self.sistema.periodo
        datos_periodo = "Todavía no se ha creado un periodo académico."
        if periodo:
            datos_periodo = f"{periodo.nombre}\nCódigo: {periodo.codigo}\nEstado: {periodo.estado}\nVigencia: {periodo.fecha_inicio} — {periodo.fecha_fin}"
        tarjeta = self._tarjeta(inferior, "Periodo académico", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 8)})
        ttk.Label(tarjeta, text=datos_periodo, style="Card.TLabel", justify="left").pack(anchor="w", pady=(15, 10))
        ttk.Button(tarjeta, text="Ir a configuración académica", style="Secondary.TButton", command=lambda: self.mostrar_pagina("Académico")).pack(anchor="w")
        tarjeta2 = self._tarjeta(inferior, "Flujo de trabajo", texto="Configura los recursos primero; después organiza y valida los horarios.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (8, 0)})
        for numero, texto in (("01", "Periodo, niveles y asignaturas"), ("02", "Docentes, estudiantes y aulas"), ("03", "Asignaciones y bloques horarios"), ("04", "Matrículas y consultas")):
            fila = ttk.Frame(tarjeta2, style="Card.TFrame")
            fila.pack(fill="x", pady=7)
            tk.Label(fila, text=numero, bg=PALETA["azul_claro"], fg=PALETA["azul"], font=("Segoe UI Semibold", 9), padx=8, pady=5).pack(side="left")
            ttk.Label(fila, text=texto, style="Card.TLabel").pack(side="left", padx=10)

        agenda = self._tarjeta(self.contenido, "Actividad planificada", "Bloques registrados en el periodo actual.", grid={"row": 3, "column": 0, "sticky": "nsew", "pady": (16, 0)})
        tabla = self._tabla(agenda, ("dia", "horas", "asignatura", "paralelo", "aula"), ("Día", "Horario", "Asignatura", "Paralelo", "Aula"), alturas=5)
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
            )
            opciones = [f"{p.codigo} · {p.nivel.nombre} · {p.jornada}" for p in periodo.paralelos]
            _, paralelo_var, paralelo_combo = self._campo(vista, "Paralelo", valores=opciones)
            paralelo_var.set(opciones[0])
            lienzo = tk.Canvas(vista, height=548, bg=PALETA["blanco"], highlightthickness=0)
            lienzo.pack(fill="x", pady=(12, 0))
            leyenda = ttk.Frame(vista, style="Card.TFrame")
            leyenda.pack(fill="x", pady=(8, 0))
            for color, borde, texto in (("#e7f0fb", "#4a83bd", "Teoría"), ("#e5f4e7", "#4b9660", "Práctica")):
                muestra = tk.Canvas(leyenda, width=16, height=16, bg=PALETA["blanco"], highlightthickness=0)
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
        ancho = max(canvas.winfo_width(), 940)
        alto_cabecera = 40
        inicio_y = alto_cabecera
        alto_hora = 30
        primera_hora = 7
        ultima_hora = 22
        ancho_hora = 62
        ancho_dia = (ancho - ancho_hora - 8) / len(DIAS)
        canvas.configure(scrollregion=(0, 0, ancho, alto_cabecera + (ultima_hora - primera_hora) * alto_hora))
        canvas.create_rectangle(0, 0, ancho, alto_cabecera, fill=PALETA["azul"], outline="")
        canvas.create_text(ancho_hora / 2, alto_cabecera / 2, text="Hora", fill="white", font=("Segoe UI Semibold", 9))
        for indice, dia in enumerate(DIAS):
            x0 = ancho_hora + indice * ancho_dia
            canvas.create_text(x0 + ancho_dia / 2, alto_cabecera / 2, text=nombre_dia(dia), fill="white", font=("Segoe UI Semibold", 9))
            canvas.create_line(x0, inicio_y, x0, inicio_y + (ultima_hora - primera_hora) * alto_hora, fill=PALETA["borde"])
        canvas.create_line(ancho_hora + len(DIAS) * ancho_dia, inicio_y, ancho_hora + len(DIAS) * ancho_dia, inicio_y + (ultima_hora - primera_hora) * alto_hora, fill=PALETA["borde"])
        for hora in range(primera_hora, ultima_hora + 1):
            y = inicio_y + (hora - primera_hora) * alto_hora
            canvas.create_line(ancho_hora, y, ancho, y, fill=PALETA["borde"])
            if hora < ultima_hora:
                canvas.create_text(ancho_hora - 8, y + 2, text=f"{hora:02}:00", anchor="ne", fill=PALETA["suave"], font=("Segoe UI", 8))
        if paralelo is None:
            canvas.create_text(ancho / 2, inicio_y + 80, text="No hay paralelo seleccionado", fill=PALETA["suave"], font=("Segoe UI", 10))
            return
        bloques = [(a, b) for a in paralelo.asignaciones for b in a.horarios]
        if not bloques:
            canvas.create_text(ancho / 2, inicio_y + 80, text="Este paralelo todavía no tiene bloques programados", fill=PALETA["suave"], font=("Segoe UI", 10))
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
            relleno, borde = ("#e5f4e7", "#4b9660") if practica else ("#e7f0fb", "#4a83bd")
            canvas.create_rectangle(x0, y0 + 2, x1, y1 - 2, fill=relleno, outline=borde, width=1)
            detalle = f"{asignacion.asignatura.nombre}\n{asignacion.docente.nombre}\n{bloque.aula.codigo_aula} · {nombre_sesion(bloque.tipo_sesion)}\n{bloque.hora_inicio:%H:%M}–{bloque.hora_fin:%H:%M}"
            canvas.create_text(x0 + 8, y0 + 8, text=detalle, anchor="nw", width=max(40, ancho_dia - 24), fill=PALETA["tinta"], font=("Segoe UI", 8))

    def _pagina_academica(self):
        self._encabezado("Configuración académica", "Define el periodo, organiza niveles y asignaturas y abre paralelos.")
        if self.sistema.periodo is None:
            tarjeta = self._tarjeta(self.contenido, "Crear periodo", "Usa el formato AAAA-MM-DD para las fechas.", grid={"row": 1, "column": 0, "sticky": "ew"})
            campos = ttk.Frame(tarjeta, style="Card.TFrame")
            campos.pack(fill="x")
            pares = [self._campo(campos, texto, place="none") for texto in ("Código", "Nombre", "Fecha inicial", "Fecha final")]
            for i, (caja, _, _) in enumerate(pares):
                caja.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 10), pady=7)
            for col in range(2):
                campos.columnconfigure(col, weight=1)
            def crear_periodo():
                codigo, nombre, inicio, fin = [v.get().strip() for _, v, _ in pares]
                periodo = PeriodoAcademico(codigo, nombre, date.fromisoformat(inicio), date.fromisoformat(fin))
                self.sistema.establecer_periodo(periodo)
            ttk.Button(tarjeta, text="Crear periodo", style="Primary.TButton", command=lambda: self._completar(crear_periodo)).pack(anchor="w", pady=(12, 0))
            return

        periodo = self.sistema.periodo
        estado = self._tarjeta(self.contenido, f"{periodo.nombre} · {periodo.estado}", f"Código {periodo.codigo}   |   {periodo.fecha_inicio} — {periodo.fecha_fin}", grid={"row": 1, "column": 0, "sticky": "ew"})
        if periodo.estado == PeriodoAcademico.PLANIFICADO:
            ttk.Button(estado, text="Abrir periodo para planificación", style="Primary.TButton", command=lambda: self._completar(periodo.abrir_periodo)).pack(anchor="w")
        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=2, column=0, sticky="nsew", pady=(14, 0))
        cuerpo.columnconfigure(0, weight=1)
        cuerpo.columnconfigure(1, weight=1)
        tarjeta_nivel = self._tarjeta(cuerpo, "Niveles", "Crea niveles y asigna las materias que se dictan en ellos.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 7)})
        fila = ttk.Frame(tarjeta_nivel, style="Card.TFrame")
        fila.pack(fill="x", pady=(7, 0))
        fila.columnconfigure(0, weight=1)
        fila.columnconfigure(1, weight=1)
        caja_numero, numero, _ = self._campo(fila, "Número (1–9)", place="none")
        caja_nombre, nombre_nivel, _ = self._campo(fila, "Nombre", place="none")
        caja_numero.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        caja_nombre.grid(row=0, column=1, sticky="ew", padx=(5, 0))
        ttk.Button(tarjeta_nivel, text="Registrar nivel", style="Secondary.TButton", command=lambda: self._completar(lambda: self.sistema.registrar_nivel(Nivel(int(numero.get()), nombre_nivel.get())))).pack(anchor="w", pady=(10, 8))
        asignaturas = [f"{a.codigo} · {a.nombre}" for a in self.sistema.asignaturas.values()]
        niveles = list(self.sistema.niveles.values())
        if niveles and asignaturas:
            _, nivel_sel, _ = self._campo(tarjeta_nivel, "Nivel", valores=[f"{n.numero} · {n.nombre}" for n in niveles])
            _, asignatura_sel, _ = self._campo(tarjeta_nivel, "Asignatura", valores=asignaturas)
            def agregar_materia():
                nivel = next(n for n in niveles if f"{n.numero} · {n.nombre}" == nivel_sel.get())
                codigo = asignatura_sel.get().split(" · ", 1)[0]
                nivel.agregar_asignatura(self.sistema.asignaturas[codigo])
            ttk.Button(tarjeta_nivel, text="Agregar asignatura al nivel", style="Secondary.TButton", command=lambda: self._completar(agregar_materia)).pack(anchor="w", pady=(9, 0))
        tabla_niveles = self._tabla(tarjeta_nivel, ("nivel", "asignaturas"), ("Nivel", "Asignaturas"), alturas=4)
        for nivel in niveles:
            tabla_niveles.insert("", "end", values=(f"{nivel.numero} · {nivel.nombre}", ", ".join(a.nombre for a in nivel.obtener_asignaturas()) or "—"))

        tarjeta_asig = self._tarjeta(cuerpo, "Asignaturas y paralelos", "Las horas son semanales. Para crear un paralelo el periodo debe estar abierto.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (7, 0)})
        entradas = [self._campo(tarjeta_asig, etiqueta) for etiqueta in ("Código", "Nombre", "Créditos", "Horas teóricas", "Horas prácticas")]
        def registrar_asignatura():
            valores = [variable.get().strip() for _, variable, _ in entradas]
            self.sistema.registrar_asignatura(Asignatura(valores[0], valores[1], int(valores[2]), int(valores[3]), int(valores[4])))
        ttk.Button(tarjeta_asig, text="Registrar asignatura", style="Secondary.TButton", command=lambda: self._completar(registrar_asignatura)).pack(anchor="w", pady=(10, 12))
        if niveles:
            _, nivel_par, _ = self._campo(tarjeta_asig, "Nivel del paralelo", valores=[f"{n.numero} · {n.nombre}" for n in niveles])
            _, codigo_par, _ = self._campo(tarjeta_asig, "Código del paralelo")
            _, jornada, _ = self._campo(tarjeta_asig, "Jornada", valores=list(JORNADAS))
            _, cupo, _ = self._campo(tarjeta_asig, "Cupo máximo")
            def crear_paralelo():
                if periodo.estado != PeriodoAcademico.ABIERTO:
                    raise ValueError("Abre el periodo antes de crear paralelos.")
                nivel = next(n for n in niveles if f"{n.numero} · {n.nombre}" == nivel_par.get())
                periodo.agregar_paralelo(Paralelo(codigo_par.get(), jornada.get(), int(cupo.get()), nivel, periodo))
            ttk.Button(tarjeta_asig, text="Crear paralelo", style="Primary.TButton", command=lambda: self._completar(crear_paralelo)).pack(anchor="w", pady=(10, 0))
        tabla_par = self._tabla(tarjeta_asig, ("codigo", "nivel", "jornada", "cupo"), ("Código", "Nivel", "Jornada", "Ocupación"), alturas=4)
        for paralelo in periodo.paralelos:
            tabla_par.insert("", "end", values=(paralelo.codigo, paralelo.nivel.nombre, paralelo.jornada, f"{paralelo.numero_estudiantes}/{paralelo.cupo_maximo}"))

    def _pagina_personas(self):
        self._encabezado("Personas y espacios", "Registra docentes, estudiantes y aulas para habilitar la planificación.")
        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        for columna in range(2):
            cuerpo.columnconfigure(columna, weight=1, uniform="personas")
        docentes = self._tarjeta(cuerpo, "Docente", "El máximo de horas corresponde a la carga semanal.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 7), "pady": 7})
        doc_campos = [self._campo(docentes, t) for t in ("Nombre", "Correo", "Especialidad", "Máximo de horas semanales")]
        def registrar_docente():
            v = [x[1].get().strip() for x in doc_campos]
            doc = Docente(self.sistema.nuevo_id("usuario"), v[0], v[1], v[2], int(v[3]))
            self.sistema.registrar_usuario(doc)
        ttk.Button(docentes, text="Registrar docente", style="Secondary.TButton", command=lambda: self._completar(registrar_docente)).pack(anchor="w", pady=(10, 0))

        estudiantes = self._tarjeta(cuerpo, "Estudiante", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (7, 0), "pady": 7})
        est_campos = [self._campo(estudiantes, t) for t in ("Nombre", "Correo", "Cédula (10 dígitos)", "Carrera")]
        def registrar_estudiante():
            v = [x[1].get().strip() for x in est_campos]
            estudiante = Estudiante(self.sistema.nuevo_id("usuario"), v[0], v[1], v[2], v[3])
            self.sistema.registrar_usuario(estudiante)
        ttk.Button(estudiantes, text="Registrar estudiante", style="Secondary.TButton", command=lambda: self._completar(registrar_estudiante)).pack(anchor="w", pady=(10, 0))

        aulas = self._tarjeta(cuerpo, "Aula", "El formulario se adapta a los tipos registrados en el catálogo Factory Method.", grid={"row": 1, "column": 0, "sticky": "nsew", "padx": (0, 7), "pady": 7})
        creadores = self.servicio_aulas.tipos_disponibles()
        _, tipo_aula, control_tipo = self._campo(
            aulas,
            "Tipo de aula",
            valores=[f"{c.clave} · {c.nombre}" for c in creadores],
        )
        aula_campos = [self._campo(aulas, t) for t in ("Código", "Capacidad", "Piso", "Tiene proyector (sí/no)")]
        extras_frame = ttk.Frame(aulas, style="Card.TFrame")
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
                _, variable, _ = self._campo(
                    extras_frame, campo.etiqueta, valores=opciones
                )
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
        ttk.Button(aulas, text="Registrar aula", style="Secondary.TButton", command=lambda: self._completar(registrar_aula)).pack(anchor="w", pady=(10, 0))

        listado = self._tarjeta(cuerpo, "Registros actuales", grid={"row": 1, "column": 1, "sticky": "nsew", "padx": (7, 0), "pady": 7})
        tabla = self._tabla(listado, ("tipo", "nombre", "detalle"), ("Tipo", "Nombre", "Detalle"), alturas=9)
        for usuario in self.sistema.usuarios.values():
            if isinstance(usuario, Docente):
                tabla.insert("", "end", values=("Docente", usuario.nombre, f"{usuario.especialidad} · {usuario.max_horas_semanales} h/sem"))
            elif isinstance(usuario, Estudiante):
                tabla.insert("", "end", values=("Estudiante", usuario.nombre, usuario.carrera))
        for aula in self.sistema.aulas.values():
            tabla.insert("", "end", values=(aula.tipo(), aula.codigo_aula, f"Capacidad {aula.capacidad}"))

        disponibilidad = self._tarjeta(cuerpo, "Disponibilidad docente", "Registra las franjas en que cada docente puede impartir clases.", grid={"row": 2, "column": 0, "columnspan": 2, "sticky": "ew", "pady": 7})
        lista_docentes = [u for u in self.sistema.usuarios.values() if isinstance(u, Docente)]
        _, docente_disp, _ = self._campo(disponibilidad, "Docente", valores=[f"{d.id} · {d.nombre}" for d in lista_docentes])
        _, dia_disp, _ = self._campo(disponibilidad, "Día", valores=DIAS)
        _, inicio_disp, _ = self._campo(disponibilidad, "Desde (HH:MM)")
        _, fin_disp, _ = self._campo(disponibilidad, "Hasta (HH:MM)")
        def agregar_disponibilidad():
            identificador = int(docente_disp.get().split(" · ", 1)[0])
            docente = self.sistema.usuarios[identificador]
            docente.agregar_disponibilidad(dia_disp.get(), time.fromisoformat(inicio_disp.get()), time.fromisoformat(fin_disp.get()))
        ttk.Button(disponibilidad, text="Guardar disponibilidad", style="Secondary.TButton", command=lambda: self._completar(agregar_disponibilidad)).pack(anchor="w", pady=(10, 0))

    def _pagina_planificacion(self):
        self._encabezado("Planificación de horarios", "Asigna responsables y registra los bloques; el sistema valida restricciones al guardar.")
        periodo = self.sistema.periodo
        if periodo is None:
            tarjeta = self._tarjeta(self.contenido, "Falta configurar el periodo", "Crea y abre un periodo desde Configuración académica antes de planificar.", grid={"row": 1, "column": 0, "sticky": "ew"})
            ttk.Button(tarjeta, text="Ir a Configuración académica", style="Primary.TButton", command=lambda: self.mostrar_pagina("Académico")).pack(anchor="w")
            return
        if periodo.estado != PeriodoAcademico.ABIERTO:
            tarjeta = self._tarjeta(self.contenido, "Periodo no abierto", "Abre el periodo desde Configuración académica para modificar la planificación.", grid={"row": 1, "column": 0, "sticky": "ew"})
            ttk.Button(tarjeta, text="Ir a Configuración académica", style="Primary.TButton", command=lambda: self.mostrar_pagina("Académico")).pack(anchor="w")
            return
        cuerpo = ttk.Frame(self.contenido)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.columnconfigure(0, weight=1)
        cuerpo.columnconfigure(1, weight=2)
        asignacion_card = self._tarjeta(cuerpo, "Asignación académica", "Vincula una materia del nivel con un docente y un paralelo.", grid={"row": 0, "column": 0, "sticky": "nsew", "padx": (0, 7)})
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
        ttk.Button(asignacion_card, text="Crear asignación", style="Primary.TButton", command=lambda: self._completar(crear_asignacion)).pack(anchor="w", pady=(12, 0))

        bloque_card = self._tarjeta(cuerpo, "Bloque horario", "Cada bloque debe respetar disponibilidad, aula, jornada y horas de la asignatura.", grid={"row": 0, "column": 1, "sticky": "nsew", "padx": (7, 0)})
        asignaciones = [(a, p) for p in paralelos for a in p.asignaciones]
        _, asig_sel, _ = self._campo(bloque_card, "Asignación", valores=[f"{a.id_asignacion} · {a.asignatura.nombre} · {p.codigo}" for a, p in asignaciones])
        _, dia, _ = self._campo(bloque_card, "Día", valores=DIAS)
        _, inicio, _ = self._campo(bloque_card, "Hora inicial (HH:MM)")
        _, fin, _ = self._campo(bloque_card, "Hora final (HH:MM)")
        _, aula_sel, _ = self._campo(bloque_card, "Aula", valores=[f"{a.codigo_aula} · {a.tipo()}" for a in self.sistema.aulas.values()])
        _, tipo_sesion, _ = self._campo(bloque_card, "Tipo de sesión", valores=("TEORIA", "PRACTICA"))
        def crear_bloque():
            ident = int(asig_sel.get().split(" · ", 1)[0])
            asignacion = next(a for a, _ in asignaciones if a.id_asignacion == ident)
            codigo_aula = aula_sel.get().split(" · ", 1)[0]
            gestor.crear_horario(self.sistema.nuevo_id("horario"), asignacion, dia.get(), time.fromisoformat(inicio.get()), time.fromisoformat(fin.get()), self.sistema.aulas[codigo_aula], tipo_sesion.get())
        ttk.Button(bloque_card, text="Agregar bloque", style="Primary.TButton", command=lambda: self._completar(crear_bloque)).pack(anchor="w", pady=(12, 0))

        agenda = self._tarjeta(self.contenido, "Horario del periodo", grid={"row": 2, "column": 0, "sticky": "nsew", "pady": (15, 0)})
        tabla = self._tabla(agenda, ("asignatura", "docente", "paralelo", "dia", "hora", "aula", "tipo"), ("Asignatura", "Docente", "Paralelo", "Día", "Hora", "Aula", "Sesión"), alturas=6)
        for paralelo in paralelos:
            for asignacion in paralelo.asignaciones:
                for horario in asignacion.horarios:
                    tabla.insert("", "end", values=(asignacion.asignatura.nombre, asignacion.docente.nombre, paralelo.codigo, horario.dia, f"{horario.hora_inicio:%H:%M}–{horario.hora_fin:%H:%M}", horario.aula.codigo_aula, horario.tipo_sesion))
        ttk.Button(agenda, text="Validar planificación", style="Secondary.TButton", command=lambda: self._validar_plan(gestor)).pack(anchor="w", pady=(10, 0))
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
            grid={"row": 3, "column": 0, "sticky": "ew", "pady": (12, 0)},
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

        marco_lista = ttk.Frame(aviso, style="Card.TFrame")
        marco_lista.pack(fill="x", pady=(4, 8))
        docentes = sorted(docentes, key=lambda d: d.id)
        lista = tk.Listbox(
            marco_lista,
            selectmode=tk.MULTIPLE,
            exportselection=False,
            height=min(max(len(docentes), 3), 7),
            bg=PALETA["blanco"],
            fg=PALETA["tinta"],
            selectbackground=PALETA["azul"],
            selectforeground="white",
            relief="flat",
            highlightthickness=1,
            highlightbackground=PALETA["borde"],
            font=("Segoe UI", 9),
        )
        lista.pack(side="left", fill="x", expand=True)
        scroll_lista = ttk.Scrollbar(marco_lista, orient="vertical", command=lista.yview)
        scroll_lista.pack(side="right", fill="y")
        lista.configure(yscrollcommand=scroll_lista.set)
        for docente in docentes:
            lista.insert("end", f"ID {docente.id} · {docente.nombre} · {docente.especialidad}")

        estado_matriz = tk.StringVar(value="")
        ttk.Label(aviso, textvariable=estado_matriz, style="CardMuted.TLabel").pack(anchor="w", pady=(0, 8))

        def actualizar_seleccion(*_):
            lista.selection_clear(0, "end")
            codigo = materia_sel.get().split(" · ", 1)[0]
            for indice, docente in enumerate(docentes):
                if docente.id in self.sistema.candidatos_docente.get(codigo, ()):
                    lista.selection_set(indice)
            cantidad = len(self.sistema.candidatos_docente.get(codigo, ()))
            estado_matriz.set(f"{cantidad} docente(s) habilitado(s) para esta asignatura.")

        control_materia.bind("<<ComboboxSelected>>", actualizar_seleccion)
        actualizar_seleccion()

        acciones = ttk.Frame(aviso, style="Card.TFrame")
        acciones.pack(fill="x", pady=(4, 0))

        def guardar_candidatos():
            codigo = materia_sel.get().split(" · ", 1)[0]
            if codigo not in asignaturas:
                raise ValueError("Selecciona una asignatura.")
            ids = [docentes[indice].id for indice in lista.curselection()]
            self.sistema.establecer_candidatos_docente(codigo, ids)

        ttk.Button(
            acciones,
            text="Guardar docentes compatibles",
            style="Secondary.TButton",
            command=lambda: self._completar(guardar_candidatos),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            acciones,
            text="Generar propuesta",
            style="Primary.TButton",
            command=self._generar_horario,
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
            messagebox.showerror("No se pudo generar", str(error), parent=self)
            return

        if not resultado.exito:
            self.servicio_generacion = None
            detalle = resultado.motivo
            if resultado.paralelos_omitidos:
                detalle += "\n\nSe conservaron los paralelos ya asignados: " + ", ".join(resultado.paralelos_omitidos) + "."
            messagebox.showwarning("No hay propuesta completa", detalle, parent=self)
            return
        self._mostrar_propuesta_generacion(resultado)

    def _mostrar_propuesta_generacion(self, resultado):
        propuesta = resultado.propuesta
        ventana = tk.Toplevel(self)
        ventana.title("Revisar propuesta de horario")
        ventana.geometry("1000x560")
        ventana.minsize(820, 420)
        ventana.transient(self)
        ventana.grab_set()
        cuerpo = ttk.Frame(ventana, padding=18)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=resultado.motivo, wraplength=940, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 12))
        if resultado.paralelos_omitidos:
            ttk.Label(
                cuerpo,
                text="Se mantienen sin cambios los paralelos ya asignados: " + ", ".join(resultado.paralelos_omitidos) + ".",
                style="CardMuted.TLabel",
            ).pack(anchor="w", pady=(0, 8))

        columnas = ("paralelo", "asignatura", "docente", "dia", "hora", "aula", "sesion")
        tabla = ttk.Treeview(cuerpo, columns=columnas, show="headings", height=14)
        titulos = ("Paralelo", "Asignatura", "Docente", "Día", "Horario", "Aula", "Sesión")
        anchos = (85, 220, 160, 105, 115, 95, 95)
        for columna, titulo, ancho in zip(columnas, titulos, anchos):
            tabla.heading(columna, text=titulo)
            tabla.column(columna, width=ancho, minwidth=70, anchor="w")
        scroll = ttk.Scrollbar(cuerpo, orient="vertical", command=tabla.yview)
        tabla.configure(yscrollcommand=scroll.set)
        tabla.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        paralelos = {p.codigo: p for p in self.sistema.periodo.paralelos}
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

        botones = ttk.Frame(cuerpo)
        botones.pack(side="bottom", fill="x", pady=(12, 0))

        def descartar():
            self.servicio_generacion.descartar()
            self.servicio_generacion = None
            ventana.destroy()

        def aceptar():
            try:
                creadas = self.servicio_generacion.aceptar()
            except (ValueError, KeyError, TypeError) as error:
                messagebox.showerror("No se pudo aplicar la propuesta", str(error), parent=ventana)
                return
            self.servicio_generacion = None
            ventana.destroy()
            self.mostrar_pagina("Planificación")
            try:
                self.almacen.guardar(self.sistema)
            except (OSError, ValueError) as error:
                self.estado.set("Horario aplicado; falta guardar")
                self.estado_lbl.configure(fg=PALETA["ambar"])
                messagebox.showwarning(
                    "Horario aplicado en memoria",
                    f"Se crearon {len(creadas)} asignaciones, pero no se pudo guardar el JSON: {error}\nUsa Guardar cambios para volver a intentarlo.",
                    parent=self,
                )
                return
            self.estado.set("Horario generado y guardado")
            self.estado_lbl.configure(fg=PALETA["verde"])
            messagebox.showinfo(
                "Horario generado",
                f"Propuesta aceptada: {len(creadas)} asignacion(es) creada(s) y guardada(s).",
                parent=self,
            )

        ttk.Button(botones, text="Descartar", style="Secondary.TButton", command=descartar).pack(side="right", padx=(8, 0))
        ttk.Button(botones, text="Aceptar y guardar", style="Primary.TButton", command=aceptar).pack(side="right")
        ventana.protocol("WM_DELETE_WINDOW", descartar)

    def _validar_plan(self, gestor):
        observaciones = gestor.validar_planificacion()
        texto = "La planificación está completa según las validaciones del sistema." if not observaciones else "Pendientes:\n\n• " + "\n• ".join(observaciones)
        messagebox.showinfo("Validación de planificación", texto, parent=self)

    def _pagina_matricula(self):
        self._encabezado("Matrícula", "Registra solicitudes y confirma al estudiante en un paralelo disponible.")
        periodo = self.sistema.periodo
        if periodo is None:
            self._tarjeta(self.contenido, "No hay periodo activo", "Configura el periodo académico antes de registrar matrículas.", grid={"row": 1, "column": 0, "sticky": "ew"})
            return
        estudiantes = [u for u in self.sistema.usuarios.values() if isinstance(u, Estudiante)]
        paralelos = periodo.paralelos
        tarjeta = self._tarjeta(self.contenido, "Gestión de matrícula", f"Periodo: {periodo.nombre} · {periodo.estado}", grid={"row": 1, "column": 0, "sticky": "ew"})
        _, estudiante_sel, _ = self._campo(tarjeta, "Estudiante", valores=[f"{e.id} · {e.nombre}" for e in estudiantes])
        def estudiante_actual():
            ident = int(estudiante_sel.get().split(" · ", 1)[0])
            return next(e for e in estudiantes if e.id == ident)
        acciones = ttk.Frame(tarjeta, style="Card.TFrame")
        acciones.pack(fill="x", pady=(10, 14))
        def solicitar():
            FachadaMatricula(self.sistema).solicitar_matricula(estudiante_actual().id)
        ttk.Button(acciones, text="Crear solicitud", style="Secondary.TButton", command=lambda: self._completar(solicitar)).pack(side="left", padx=(0, 8))
        _, paralelo_sel, _ = self._campo(tarjeta, "Paralelo", valores=[f"{p.codigo} · {p.nivel.nombre} · {p.numero_estudiantes}/{p.cupo_maximo}" for p in paralelos])
        def confirmar():
            estudiante = estudiante_actual()
            codigo = paralelo_sel.get().split(" · ", 1)[0]
            FachadaMatricula(self.sistema).confirmar_matricula(estudiante.id, codigo)
        ttk.Button(tarjeta, text="Confirmar en paralelo", style="Primary.TButton", command=lambda: self._completar(confirmar)).pack(anchor="w", pady=(9, 0))
        def consultar_horario():
            estudiante = estudiante_actual()
            consulta = ConsultaHorarios(periodo).por_estudiante(estudiante)
            messagebox.showinfo(
                f"Horario · {estudiante.nombre}",
                "\n".join(consulta.mostrar()),
                parent=self,
            )
        ttk.Button(acciones, text="Consultar horario", style="Secondary.TButton", command=consultar_horario).pack(side="left")

        listado = self._tarjeta(self.contenido, "Matrículas registradas", grid={"row": 2, "column": 0, "sticky": "nsew", "pady": (15, 0)})
        tabla = self._tabla(listado, ("estudiante", "fecha", "paralelo", "estado"), ("Estudiante", "Fecha", "Paralelo", "Estado"), alturas=8)
        for estudiante in estudiantes:
            for matricula in estudiante.matriculas:
                tabla.insert("", "end", values=(estudiante.nombre, matricula.fecha, matricula.paralelo.codigo if matricula.paralelo else "—", matricula.estado))

    def _pagina_exportacion(self):
        self._encabezado("Exportar horarios", "Descarga la planificación actual en un formato listo para compartir.")
        formatos = self.servicio_exportacion.formatos()
        disponibles = ttk.Frame(self.contenido)
        disponibles.grid(row=1, column=0, sticky="ew")
        for columna in range(len(formatos)):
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
            grid={"row": 2, "column": 0, "sticky": "ew", "pady": (14, 0)},
        )
        color = PALETA["verde"] if hay_horario else PALETA["ambar"]
        tk.Label(
            estado,
            text="LISTO PARA EXPORTAR" if hay_horario else "FALTAN BLOQUES HORARIOS",
            bg="#e7f4ee" if hay_horario else "#fff3df",
            fg=color,
            font=("Segoe UI Semibold", 8),
            padx=9,
            pady=5,
        ).pack(anchor="w", pady=(8, 0))

        for indice, exportador in enumerate(formatos):
            tarjeta = self._tarjeta(
                disponibles,
                exportador.nombre,
                f"Formato {exportador.extension.upper()} · Genera el horario completo con todos los paralelos programados.",
                grid={"row": 0, "column": indice, "sticky": "nsew", "padx": (0 if indice == 0 else 8, 8 if indice < len(formatos) - 1 else 0)},
            )
            ttk.Button(
                tarjeta,
                text=f"Guardar {exportador.nombre}",
                style="Primary.TButton",
                state="normal" if hay_horario else "disabled",
                command=lambda exp=exportador: self._exportar_horario(exp),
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
            if ruta.exists() and not messagebox.askyesno(
                "Reemplazar archivo",
                f"{ruta.name} ya existe. ¿Deseas reemplazarlo?",
                parent=self,
            ):
                return
            resultado = self.servicio_exportacion.exportar(exportador.nombre, ruta)
            messagebox.showinfo("Exportación completa", f"Horario guardado en:\n{resultado}", parent=self)
        except (ValueError, OSError, ImportError, HorarioNoGenerado) as error:
            messagebox.showerror("No se pudo exportar", str(error), parent=self)

    def _cerrar(self):
        try:
            self.almacen.guardar(self.sistema)
        except (OSError, ValueError) as error:
            salir = messagebox.askyesno("No se guardaron los datos", f"Ocurrió un error al guardar:\n{error}\n\n¿Deseas cerrar de todos modos?", parent=self)
            if not salir:
                return
        self.destroy()


if __name__ == "__main__":
    SCHOSApp().mainloop()

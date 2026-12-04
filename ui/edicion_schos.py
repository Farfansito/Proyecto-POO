"""Edición de datos desde la interfaz de SCHOS.

Contiene un diálogo modal genérico (``DialogoEdicion``) y ``EdicionMixin``,
cuyos métodos se suman a ``SCHOSApp``. Las reglas de negocio no viven aquí:
cada cambio se delega en ``ServicioEdicion`` (o en ``GestorHorarios`` para los
bloques horarios) y este módulo solo muestra el formulario y los errores.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from datetime import date, time

import customtkinter as ctk

from configuracion import DIAS, JORNADAS, TIPOS_SESION
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from ui import dialogos_schos as dialogos
from ui import tema_schos as tema
from ui.tema_schos import widgets as ttk


# --------------------------------------------------------------------- utilidades
def entero(texto, nombre):
    try:
        return int(str(texto).strip())
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número entero.") from None


def hora(texto, nombre):
    try:
        return time.fromisoformat(str(texto).strip())
    except ValueError:
        raise ValueError(f"{nombre} debe tener el formato HH:MM (por ejemplo 08:30).") from None


def fecha(texto, nombre):
    try:
        return date.fromisoformat(str(texto).strip())
    except ValueError:
        raise ValueError(f"{nombre} debe tener el formato AAAA-MM-DD (por ejemplo 2027-03-15).") from None


@dataclass
class Campo:
    """Un campo del formulario de edición."""

    clave: str
    etiqueta: str
    valor: str = ""
    opciones: object = None   # lista de opciones => lista desplegable
    bloqueado: bool = False   # se muestra, pero no se puede modificar


# ------------------------------------------------------------------------- diálogo
class DialogoEdicion(ctk.CTkToplevel):
    """Formulario modal. ``al_guardar(valores)`` puede lanzar ValueError: el
    mensaje se muestra dentro del diálogo y este permanece abierto."""

    def __init__(self, parent, titulo, descripcion, campos, al_guardar, al_exito=None, texto_boton="Guardar cambios"):
        super().__init__(parent)
        self._al_guardar = al_guardar
        self._al_exito = al_exito
        self._variables = {}
        self.title(titulo)
        self.configure(fg_color=tema.WHITE)
        self.resizable(False, False)
        self.withdraw()

        columnas = 2 if len(campos) > 4 else 1
        ancho = 780 if columnas == 2 else 480
        cuerpo = ctk.CTkFrame(self, fg_color="transparent")
        cuerpo.pack(fill="both", expand=True, padx=26, pady=(22, 8))
        ttk.Label(cuerpo, text=titulo, style="CardTitle.TLabel", wraplength=ancho - 60, justify="left").pack(anchor="w")
        if descripcion:
            ttk.Label(cuerpo, text=descripcion, style="CardMuted.TLabel", wraplength=ancho - 60, justify="left").pack(
                anchor="w", pady=(2, 8)
            )

        marco = ttk.Frame(cuerpo)
        marco.pack(fill="x", pady=(6, 0))
        for columna in range(columnas):
            marco.columnconfigure(columna, weight=1, uniform="campos")
        primero = None
        for indice, campo in enumerate(campos):
            fila, columna = divmod(indice, columnas)
            caja = ttk.Frame(marco)
            caja.grid(
                row=fila,
                column=columna,
                sticky="ew",
                padx=(0 if columna == 0 else 8, 8 if columna < columnas - 1 else 0),
                pady=6,
            )
            ttk.Label(caja, text=campo.etiqueta, style="Field.TLabel").pack(anchor="w", pady=(0, 5))
            variable = tk.StringVar(value=campo.valor)
            self._variables[campo.clave] = variable
            if campo.bloqueado:
                fijo = ctk.CTkFrame(
                    caja,
                    fg_color=tema.CANVAS,
                    border_color=tema.BORDER,
                    border_width=1,
                    corner_radius=tema.RADIO_CONTROL,
                )
                fijo.pack(fill="x")
                ctk.CTkLabel(fijo, text=campo.valor, text_color=tema.MUTED, font=tema.F_TEXTO, anchor="w").pack(
                    fill="x", padx=12, pady=9
                )
            elif campo.opciones is not None:
                ttk.Combobox(caja, textvariable=variable, values=list(campo.opciones), state="readonly").pack(fill="x")
            else:
                entrada = ttk.Entry(caja, textvariable=variable)
                entrada.pack(fill="x")
                if primero is None:
                    primero = entrada

        self._error = tk.StringVar(value="")
        ttk.Label(
            cuerpo,
            textvariable=self._error,
            text_color=tema.RED,
            font=tema.F_PEQUENO,
            wraplength=ancho - 60,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))

        barra = ctk.CTkFrame(self, fg_color=tema.CANVAS, corner_radius=0)
        barra.pack(fill="x", pady=(14, 0))
        interior = ctk.CTkFrame(barra, fg_color="transparent")
        interior.pack(side="right", padx=18, pady=14)
        ttk.Button(interior, text="Cancelar", style="Secondary.TButton", width=110, command=self._cancelar).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(interior, text=texto_boton, style="Primary.TButton", width=150, command=self._guardar).pack(
            side="left", padx=(8, 0)
        )

        self.protocol("WM_DELETE_WINDOW", self._cancelar)
        self.bind("<Escape>", lambda _evento: self._cancelar())
        self._centrar(parent, ancho)
        self.deiconify()
        self.transient(parent)
        try:
            self.wait_visibility()
            self.grab_set()
        except Exception:  # algunos gestores de ventanas no permiten el grab inmediato
            pass
        try:
            (primero or self).focus_set()
        except Exception:
            pass

    def _centrar(self, parent, ancho_minimo):
        self.update_idletasks()
        ancho, alto = max(self.winfo_reqwidth(), ancho_minimo), self.winfo_reqheight()
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - ancho) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - alto) // 3
        except Exception:
            x, y = 200, 200
        self.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")

    def _mostrar_error(self, mensaje):
        self._error.set(mensaje)
        # Un mensaje largo (varias líneas) necesita más alto que el calculado al abrir.
        self.update_idletasks()
        self.geometry(f"{self.winfo_width()}x{self.winfo_reqheight()}")

    def _guardar(self):
        valores = {clave: variable.get().strip() for clave, variable in self._variables.items()}
        try:
            self._al_guardar(valores)
        except KeyError:
            self._mostrar_error("No se encontró el registro seleccionado. Cierra esta ventana e inténtalo de nuevo.")
            return
        except (ValueError, TypeError, OSError) as error:
            self._mostrar_error(str(error))
            return
        self._cerrar()
        if self._al_exito is not None:
            self._al_exito()

    def _cancelar(self):
        self._cerrar()

    def _cerrar(self):
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


# ----------------------------------------------------------------------- métodos
class EdicionMixin:
    """Métodos de edición de ``SCHOSApp`` (usa sus ayudantes ``_tabla``, ``_boton``,
    ``_tarjeta`` y ``_completar``, y los servicios ``servicio_edicion`` y ``servicio_aulas``)."""

    # ---------------------------------------------------------------- infraestructura
    def _abrir_edicion(self, titulo, descripcion, campos, aplicar, texto_boton="Guardar cambios"):
        def terminado():
            self.guardar(silencioso=True)
            self._actualizar_selector_periodo()
            self.mostrar_pagina(self.pagina_actual)

        DialogoEdicion(self, titulo, descripcion, campos, aplicar, terminado, texto_boton)

    def _barra_botones(self, parent, *botones):
        """Fila de botones ``(texto, comando, estilo, icono)`` alineados a la izquierda."""
        barra = ttk.Frame(parent)
        barra.pack(fill="x", pady=(8, 0))
        for texto, comando, estilo, simbolo in botones:
            self._boton(barra, texto, comando, estilo, simbolo).pack(side="left", padx=(0, 8))
        return barra

    def _elegido(self, tabla, titulo):
        seleccion = tabla.selection()
        if not seleccion:
            dialogos.showwarning(titulo, "Selecciona primero una fila de la tabla.", parent=self)
            return None
        return seleccion[0]

    # --------------------------------------------------------- personas y aulas
    def _listado_personas(self, listado):
        tabla = self._tabla(
            listado,
            ("tipo", "nombre", "detalle"),
            ("Tipo", "Nombre", "Detalle"),
            alturas=9,
            scroll=True,
            seleccionable=True,
        )
        for usuario in self.sistema.usuarios.values():
            if isinstance(usuario, Docente):
                tabla.insert("", "end", iid=f"U{usuario.id}", values=("Docente", usuario.nombre, f"{usuario.especialidad} · {usuario.max_horas_semanales} h/sem"))
            elif isinstance(usuario, Estudiante):
                tabla.insert("", "end", iid=f"U{usuario.id}", values=("Estudiante", usuario.nombre, usuario.carrera))
        for clave, aula in self.sistema.aulas.items():
            tabla.insert("", "end", iid=f"A{clave}", values=(aula.tipo(), aula.codigo_aula, f"Capacidad {aula.capacidad}"))

        def editar():
            iid = self._elegido(tabla, "Editar registro")
            if iid is None:
                return
            if iid.startswith("A"):
                self._editar_aula(iid[1:])
                return
            usuario = self.sistema.usuarios.get(int(iid[1:]))
            if isinstance(usuario, Docente):
                self._editar_docente(usuario.id)
            elif isinstance(usuario, Estudiante):
                self._editar_estudiante(usuario.id)

        self._barra_botones(listado, ("Editar seleccionado", editar, "Primary.TButton", "editar"))

    def _editar_docente(self, id_docente):
        docente = self.sistema.usuarios[id_docente]
        campos = [
            Campo("nombre", "Nombre", docente.nombre),
            Campo("correo", "Correo", docente.correo),
            Campo("especialidad", "Especialidad", docente.especialidad),
            Campo("max_horas", "Máximo de horas semanales", str(docente.max_horas_semanales)),
        ]

        def aplicar(v):
            self.servicio_edicion.editar_docente(
                id_docente, v["nombre"], v["correo"], v["especialidad"],
                entero(v["max_horas"], "El máximo de horas semanales"),
            )

        self._abrir_edicion(
            f"Editar docente · {docente.nombre}",
            "Se comprueba que el cambio no deje la planificación vigente inconsistente (carga semanal, disponibilidad, cruces).",
            campos,
            aplicar,
        )

    def _editar_estudiante(self, id_estudiante):
        estudiante = self.sistema.usuarios[id_estudiante]
        campos = [
            Campo("nombre", "Nombre", estudiante.nombre),
            Campo("correo", "Correo", estudiante.correo),
            Campo("cedula", "Cédula (10 dígitos)", estudiante.cedula),
            Campo("carrera", "Carrera", estudiante.carrera),
        ]

        def aplicar(v):
            self.servicio_edicion.editar_estudiante(id_estudiante, v["nombre"], v["correo"], v["cedula"], v["carrera"])

        self._abrir_edicion(f"Editar estudiante · {estudiante.nombre}", "", campos, aplicar)

    def _editar_aula(self, clave):
        aula = self.sistema.aulas[clave]
        extras = self.servicio_aulas.campos_adicionales(aula.tipo())
        campos = [
            Campo("tipo", "Tipo de aula", aula.tipo(), bloqueado=True),
            Campo("codigo", "Código", aula.codigo_aula, bloqueado=True),
            Campo("capacidad", "Capacidad", str(aula.capacidad)),
            Campo("piso", "Piso", str(aula.piso)),
            Campo("proyector", "¿Tiene proyector?", "Sí" if aula.tiene_proyector else "No", opciones=("Sí", "No")),
        ]
        for extra in extras:
            valor = getattr(aula, extra.nombre)
            if extra.tipo == "booleano":
                campos.append(Campo(extra.nombre, extra.etiqueta, "Sí" if valor else "No", opciones=("Sí", "No")))
            else:
                campos.append(Campo(extra.nombre, extra.etiqueta, str(valor)))

        def aplicar(v):
            datos = {
                extra.nombre: (v[extra.nombre] == "Sí") if extra.tipo == "booleano" else v[extra.nombre]
                for extra in extras
            }
            self.servicio_edicion.editar_aula(
                clave, entero(v["capacidad"], "La capacidad"), entero(v["piso"], "El piso"), v["proyector"] == "Sí", **datos
            )

        self._abrir_edicion(
            f"Editar aula · {aula.codigo_aula}",
            "El tipo y el código identifican al aula y no se pueden cambiar.",
            campos,
            aplicar,
        )

    # -------------------------------------------------- disponibilidad docente
    def _tabla_disponibilidades(self, parent):
        ttk.Label(parent, text="Franjas registradas", style="Field.TLabel").pack(anchor="w", pady=(18, 0))
        tabla = self._tabla(
            parent,
            ("docente", "dia", "desde", "hasta"),
            ("Docente", "Día", "Desde", "Hasta"),
            alturas=5,
            scroll=True,
            seleccionable=True,
            vacio=("Sin franjas registradas", "Las franjas que guardes aparecerán aquí."),
        )
        for usuario in self.sistema.usuarios.values():
            if isinstance(usuario, Docente):
                for indice, franja in enumerate(usuario.disponibilidades):
                    tabla.insert(
                        "", "end", iid=f"{usuario.id}:{indice}",
                        values=(usuario.nombre, franja.dia, f"{franja.hora_inicio:%H:%M}", f"{franja.hora_fin:%H:%M}"),
                    )

        def franja_elegida(titulo):
            iid = self._elegido(tabla, titulo)
            if iid is None:
                return None
            id_docente, indice = (int(parte) for parte in iid.split(":"))
            docente = self.sistema.usuarios[id_docente]
            return docente, indice, docente.disponibilidades[indice]

        def editar():
            elegida = franja_elegida("Editar franja")
            if elegida is None:
                return
            docente, indice, franja = elegida
            campos = [
                Campo("docente", "Docente", docente.nombre, bloqueado=True),
                Campo("dia", "Día", franja.dia, opciones=DIAS),
                Campo("inicio", "Desde (HH:MM)", f"{franja.hora_inicio:%H:%M}"),
                Campo("fin", "Hasta (HH:MM)", f"{franja.hora_fin:%H:%M}"),
            ]

            def aplicar(v):
                self.servicio_edicion.editar_disponibilidad(
                    docente.id, indice, v["dia"], hora(v["inicio"], "La hora inicial"), hora(v["fin"], "La hora final")
                )

            self._abrir_edicion(
                "Editar franja de disponibilidad",
                "No se permite dejar sin disponibilidad a un bloque ya programado.",
                campos,
                aplicar,
            )

        def eliminar():
            elegida = franja_elegida("Eliminar franja")
            if elegida is None:
                return
            docente, indice, franja = elegida
            if dialogos.askyesno(
                "Eliminar franja",
                f"Se eliminará la franja de {docente.nombre}: {franja.dia} {franja.hora_inicio:%H:%M}–{franja.hora_fin:%H:%M}.\n\n"
                "No se eliminará si deja algún bloque programado sin disponibilidad. ¿Continuar?",
                parent=self,
            ):
                self._completar(lambda: self.servicio_edicion.quitar_disponibilidad(docente.id, indice))

        self._barra_botones(
            parent,
            ("Editar franja", editar, "Secondary.TButton", "editar"),
            ("Eliminar franja", eliminar, "Danger.TButton", None),
        )

    # ------------------------------------------------------------------ académico
    def _editar_periodo(self):
        periodo = self.sistema.periodo
        campos = [
            Campo("codigo", "Código", periodo.codigo, bloqueado=True),
            Campo("nombre", "Nombre", periodo.nombre),
            Campo("inicio", "Fecha inicial (AAAA-MM-DD)", periodo.fecha_inicio.isoformat()),
            Campo("fin", "Fecha final (AAAA-MM-DD)", periodo.fecha_fin.isoformat()),
        ]

        def aplicar(v):
            self.servicio_edicion.editar_periodo(
                v["nombre"], fecha(v["inicio"], "La fecha inicial"), fecha(v["fin"], "La fecha final")
            )

        self._abrir_edicion(
            f"Editar periodo · {periodo.nombre}",
            "El código identifica al periodo (da nombre a su archivo) y no se puede cambiar.",
            campos,
            aplicar,
        )

    def _tabla_niveles(self, parent, niveles):
        tabla = self._tabla(parent, ("nivel", "asignaturas"), ("Nivel", "Asignaturas"), alturas=4, seleccionable=True)
        for nivel in niveles:
            tabla.insert(
                "", "end", iid=str(nivel.numero),
                values=(f"{nivel.numero} · {nivel.nombre}", ", ".join(a.nombre for a in nivel.obtener_asignaturas()) or "—"),
            )

        def editar():
            iid = self._elegido(tabla, "Editar nivel")
            if iid is None:
                return
            nivel = self.sistema.niveles[int(iid)]
            campos = [
                Campo("numero", "Número", str(nivel.numero), bloqueado=True),
                Campo("nombre", "Nombre", nivel.nombre),
            ]
            self._abrir_edicion(
                f"Editar nivel {nivel.numero}",
                "El número identifica al nivel y no se puede cambiar.",
                campos,
                lambda v: self.servicio_edicion.editar_nivel(nivel.numero, v["nombre"]),
            )

        def quitar():
            iid = self._elegido(tabla, "Quitar asignatura")
            if iid is None:
                return
            nivel = self.sistema.niveles[int(iid)]
            opciones = [f"{a.codigo} · {a.nombre}" for a in nivel.obtener_asignaturas()]
            if not opciones:
                dialogos.showwarning("Quitar asignatura", "Este nivel todavía no tiene asignaturas.", parent=self)
                return

            def aplicar(v):
                if not v["asignatura"]:
                    raise ValueError("Selecciona la asignatura que quieres quitar.")
                self.servicio_edicion.quitar_asignatura_de_nivel(nivel.numero, v["asignatura"].split(" · ", 1)[0])

            self._abrir_edicion(
                f"Quitar asignatura · nivel {nivel.numero}",
                "La asignatura sigue registrada; solo deja de dictarse en este nivel.",
                [Campo("asignatura", "Asignatura a quitar", "", opciones=opciones)],
                aplicar,
                "Quitar",
            )

        self._barra_botones(
            parent,
            ("Editar nivel", editar, "Secondary.TButton", "editar"),
            ("Quitar asignatura del nivel", quitar, "Danger.TButton", None),
        )

    def _tabla_asignaturas(self, parent):
        tabla = self._tabla(parent, ("codigo", "nombre", "horas"), ("Código", "Nombre", "Horas (T/P)"), alturas=4, seleccionable=True)
        for asignatura in self.sistema.asignaturas.values():
            tabla.insert(
                "", "end", iid=asignatura.codigo,
                values=(asignatura.codigo, asignatura.nombre, f"{asignatura.horas_teoricas} / {asignatura.horas_practicas}"),
            )

        def editar():
            iid = self._elegido(tabla, "Editar asignatura")
            if iid is None:
                return
            a = self.sistema.asignaturas[iid]
            campos = [
                Campo("codigo", "Código", a.codigo, bloqueado=True),
                Campo("nombre", "Nombre", a.nombre),
                Campo("creditos", "Créditos", str(a.creditos)),
                Campo("ht", "Horas teóricas (por semana)", str(a.horas_teoricas)),
                Campo("hp", "Horas prácticas (por semana)", str(a.horas_practicas)),
                Campo("descripcion", "Descripción", a.descripcion),
            ]

            def aplicar(v):
                self.servicio_edicion.editar_asignatura(
                    a.codigo, v["nombre"], entero(v["creditos"], "Los créditos"),
                    entero(v["ht"], "Las horas teóricas"), entero(v["hp"], "Las horas prácticas"), v["descripcion"],
                )

            self._abrir_edicion(
                f"Editar asignatura · {a.codigo}",
                "Si cambias las horas se revisan los bloques ya programados y la carga de los docentes.",
                campos,
                aplicar,
            )

        self._barra_botones(parent, ("Editar asignatura", editar, "Secondary.TButton", "editar"))

    def _tabla_paralelos(self, parent, periodo):
        tabla = self._tabla(
            parent, ("codigo", "nivel", "jornada", "cupo"), ("Código", "Nivel", "Jornada", "Ocupación"),
            alturas=4, seleccionable=True,
        )
        for paralelo in periodo.paralelos:
            tabla.insert(
                "", "end", iid=paralelo.codigo,
                values=(paralelo.codigo, paralelo.nivel.nombre, paralelo.jornada, f"{paralelo.numero_estudiantes}/{paralelo.cupo_maximo}"),
            )

        def editar():
            iid = self._elegido(tabla, "Editar paralelo")
            if iid is None:
                return
            p = periodo.buscar_paralelo(iid)
            campos = [
                Campo("codigo", "Código", p.codigo, bloqueado=True),
                Campo("nivel", "Nivel", f"{p.nivel.numero} · {p.nivel.nombre}", bloqueado=True),
                Campo("jornada", "Jornada", p.jornada, opciones=list(JORNADAS)),
                Campo("cupo", "Cupo máximo", str(p.cupo_maximo)),
            ]

            def aplicar(v):
                self.servicio_edicion.editar_paralelo(p.codigo, v["jornada"], entero(v["cupo"], "El cupo máximo"))

            self._abrir_edicion(
                f"Editar paralelo · {p.codigo}",
                "El cupo no puede ser menor que los estudiantes inscritos ni que la capacidad exigida a las aulas ya usadas.",
                campos,
                aplicar,
            )

        self._barra_botones(parent, ("Editar paralelo", editar, "Secondary.TButton", "editar"))

    # --------------------------------------------------------------- planificación
    def _editar_bloque(self, gestor, asignacion, horario):
        aulas = {f"{a.codigo_aula} · {a.tipo()}": a for a in self.sistema.aulas.values()}
        campos = [
            Campo("asignacion", "Asignación", f"{asignacion.asignatura.nombre} · {asignacion.paralelo.codigo}", bloqueado=True),
            Campo("dia", "Día", horario.dia, opciones=DIAS),
            Campo("inicio", "Hora inicial (HH:MM)", f"{horario.hora_inicio:%H:%M}"),
            Campo("fin", "Hora final (HH:MM)", f"{horario.hora_fin:%H:%M}"),
            Campo("aula", "Aula", f"{horario.aula.codigo_aula} · {horario.aula.tipo()}", opciones=list(aulas)),
            Campo("tipo", "Tipo de sesión", horario.tipo_sesion, opciones=list(TIPOS_SESION)),
        ]

        def aplicar(v):
            aula = aulas.get(v["aula"])
            if aula is None:
                raise ValueError("Selecciona un aula.")
            gestor.modificar_horario(
                asignacion, horario, v["dia"], hora(v["inicio"], "La hora inicial"), hora(v["fin"], "La hora final"),
                aula, v["tipo"],
            )

        self._abrir_edicion(
            "Editar bloque horario",
            "Se validan jornada, disponibilidad del docente, aula, cruces y horas de la asignatura.",
            campos,
            aplicar,
        )

    def _tarjeta_asignaciones(self, periodo, gestor, fila):
        tarjeta = self._tarjeta(
            self.contenido,
            "Asignaciones del periodo",
            "Cambia el docente responsable de una asignatura (se revalidan carga, disponibilidad y cruces de sus bloques) o elimina una asignación sin bloques.",
            grid={"row": fila, "column": 0, "sticky": "ew", "pady": (16, 0)},
            simbolo="asignaturas",
        )
        tabla = self._tabla(
            tarjeta,
            ("id", "asignatura", "paralelo", "docente", "bloques"),
            ("ID", "Asignatura", "Paralelo", "Docente", "Bloques"),
            alturas=5,
            scroll=True,
            seleccionable=True,
            vacio=("No hay asignaciones todavía", "Crea una asignación para verla aquí."),
        )
        asignaciones = {}
        for paralelo in periodo.paralelos:
            for asignacion in paralelo.asignaciones:
                iid = str(asignacion.id_asignacion)
                asignaciones[iid] = asignacion
                tabla.insert(
                    "", "end", iid=iid,
                    values=(asignacion.id_asignacion, asignacion.asignatura.nombre, paralelo.codigo, asignacion.docente.nombre, len(asignacion.horarios)),
                )

        def cambiar():
            iid = self._elegido(tabla, "Cambiar docente")
            if iid is None:
                return
            asignacion = asignaciones[iid]
            docentes = sorted(
                (u for u in self.sistema.usuarios.values() if isinstance(u, Docente)),
                key=lambda d: d.nombre.casefold(),
            )
            etiquetas = {f"{d.id} · {d.nombre}": d for d in docentes}
            campos = [
                Campo("asignacion", "Asignación", f"{asignacion.asignatura.nombre} · {asignacion.paralelo.codigo}", bloqueado=True),
                Campo("docente", "Nuevo docente", f"{asignacion.docente.id} · {asignacion.docente.nombre}", opciones=list(etiquetas)),
            ]

            def aplicar(v):
                nuevo = etiquetas.get(v["docente"])
                if nuevo is None:
                    raise ValueError("Selecciona un docente.")
                self.servicio_edicion.cambiar_docente(asignacion, nuevo)

            self._abrir_edicion("Cambiar docente de la asignación", "", campos, aplicar, "Cambiar docente")

        def eliminar():
            iid = self._elegido(tabla, "Eliminar asignación")
            if iid is None:
                return
            asignacion = asignaciones[iid]
            if dialogos.askyesno(
                "Eliminar asignación",
                f"Se eliminará la asignación de {asignacion.asignatura.nombre} en el paralelo {asignacion.paralelo.codigo} "
                f"(docente: {asignacion.docente.nombre}).\n\nSolo es posible si no tiene bloques programados. ¿Continuar?",
                parent=self,
            ):
                self._completar(lambda: gestor.eliminar_asignacion(asignacion))

        self._barra_botones(
            tarjeta,
            ("Cambiar docente", cambiar, "Secondary.TButton", "editar"),
            ("Eliminar asignación", eliminar, "Danger.TButton", None),
        )
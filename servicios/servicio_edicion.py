"""Servicio de edición de datos ya registrados.

Cada operación sigue los mismos pasos:
1. Valida los datos nuevos reutilizando los constructores del modelo
   (así las reglas de validación viven en un solo lugar).
2. Aplica el cambio.
3. Revisa que la planificación vigente no quede inconsistente por culpa del
   cambio (carga docente, capacidad de aulas, jornadas, cruces...). Los
   problemas que ya existían antes de editar no bloquean la edición.
4. Si el cambio introduce un problema nuevo, lo revierte y lanza ValueError.
"""
from __future__ import annotations

from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.horarios.disponibilidad_docente import DisponibilidadDocente
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from servicios.reglas_bloque import reglas_estandar
from servicios.validador_bloques import ValidadorBloques


class ServicioEdicion:
    def __init__(self, sistema, catalogo_aulas):
        self._sistema = sistema
        self._catalogo = catalogo_aulas

    # ------------------------------------------------------------ infraestructura
    def _problemas(self) -> set[str]:
        """Inconsistencias actuales del periodo activo (vacío si no hay periodo)."""
        periodo = self._sistema.periodo
        problemas: set[str] = set()
        if periodo is None:
            return problemas

        validador = ValidadorBloques(reglas_estandar(list(self._sistema.aulas.values())))
        asignaciones = [a for p in periodo.paralelos for a in p.asignaciones]
        for asignacion in asignaciones:
            for horario in asignacion.horarios:
                try:
                    # Se revalida el bloque ya existente contra sí mismo (original=horario).
                    validador.validar(asignacion, horario, asignaciones, original=horario)
                except ValueError as error:
                    problemas.add(
                        f"Bloque {horario.id_horario} ({asignacion.asignatura.codigo} · "
                        f"{asignacion.paralelo.codigo}): {error}"
                    )

        for usuario in self._sistema.usuarios.values():
            if isinstance(usuario, Docente):
                carga = usuario.horas_asignadas(periodo)
                if carga > usuario.max_horas_semanales:
                    problemas.add(
                        f"El docente {usuario.nombre} quedaría con {carga} h semanales "
                        f"y su máximo es {usuario.max_horas_semanales} h."
                    )
        for paralelo in periodo.paralelos:
            if paralelo.numero_estudiantes > paralelo.cupo_maximo:
                problemas.add(
                    f"El paralelo {paralelo.codigo} tiene {paralelo.numero_estudiantes} "
                    f"estudiantes y su cupo sería {paralelo.cupo_maximo}."
                )
        return problemas

    def _transaccion(self, aplicar, revertir) -> None:
        antes = self._problemas()
        aplicar()
        try:
            nuevos = self._problemas() - antes
            if nuevos:
                raise ValueError(
                    "El cambio dejaría la planificación inconsistente:\n• "
                    + "\n• ".join(sorted(nuevos))
                )
        except Exception:
            revertir()
            raise

    def _cambiar_atributos(self, cambios) -> None:
        """``cambios``: lista de (objeto, atributo, valor nuevo)."""
        anteriores = [(objeto, atributo, getattr(objeto, atributo)) for objeto, atributo, _ in cambios]

        def aplicar():
            for objeto, atributo, valor in cambios:
                setattr(objeto, atributo, valor)

        def revertir():
            for objeto, atributo, valor in reversed(anteriores):
                setattr(objeto, atributo, valor)

        self._transaccion(aplicar, revertir)

    def _usuario(self, id_usuario, tipo):
        usuario = self._sistema.usuarios.get(id_usuario)
        if not isinstance(usuario, tipo):
            raise ValueError("El registro seleccionado ya no existe.")
        return usuario

    def _exigir_correo_libre(self, correo: str, propietario) -> None:
        clave = correo.strip().lower()
        for usuario in self._sistema.usuarios.values():
            if usuario is not propietario and usuario.correo.strip().lower() == clave:
                raise ValueError("Ya existe un usuario con ese correo.")

    # ------------------------------------------------------------------ personas
    def editar_docente(self, id_docente, nombre, correo, especialidad, max_horas) -> None:
        docente = self._usuario(id_docente, Docente)
        nuevo = Docente(docente.id, nombre, correo, especialidad, max_horas)  # valida
        self._exigir_correo_libre(nuevo.correo, docente)
        self._cambiar_atributos([
            (docente, "nombre", nuevo.nombre),
            (docente, "correo", nuevo.correo),
            (docente, "especialidad", nuevo.especialidad),
            (docente, "max_horas_semanales", nuevo.max_horas_semanales),
        ])

    def editar_estudiante(self, id_estudiante, nombre, correo, cedula, carrera) -> None:
        estudiante = self._usuario(id_estudiante, Estudiante)
        nuevo = Estudiante(estudiante.id, nombre, correo, cedula, carrera)  # valida
        self._exigir_correo_libre(nuevo.correo, estudiante)
        self._cambiar_atributos([
            (estudiante, "nombre", nuevo.nombre),
            (estudiante, "correo", nuevo.correo),
            (estudiante, "cedula", nuevo.cedula),
            (estudiante, "carrera", nuevo.carrera),
        ])

    # ------------------------------------------------------- disponibilidad docente
    # ------------------------------------------------------- disponibilidad docente
    def _cambiar_disponibilidades(self, id_docente, construir) -> None:
        docente = self._usuario(id_docente, Docente)
        previas = list(docente.disponibilidades)
        nuevas = construir(list(previas))

        def aplicar_franjas(lista_franjas):
            if hasattr(docente, "establecer_disponibilidades"):
                docente.establecer_disponibilidades(lista_franjas)
            elif hasattr(docente, "_disponibilidades") and isinstance(docente._disponibilidades, list):
                docente._disponibilidades[:] = lista_franjas
            else:
                docente.disponibilidades = lista_franjas

        self._transaccion(
            lambda: aplicar_franjas(list(nuevas)),
            lambda: aplicar_franjas(list(previas)),
        )

    def editar_disponibilidad(self, id_docente, indice, dia, inicio, fin) -> None:
        franja = DisponibilidadDocente(dia, inicio, fin)  # valida

        def construir(lista):
            if not 0 <= indice < len(lista):
                raise ValueError("La franja seleccionada ya no existe.")
            lista[indice] = franja
            return lista

        self._cambiar_disponibilidades(id_docente, construir)

    def quitar_disponibilidad(self, id_docente, indice) -> None:
        def construir(lista):
            if not 0 <= indice < len(lista):
                raise ValueError("La franja seleccionada ya no existe.")
            del lista[indice]
            return lista

        self._cambiar_disponibilidades(id_docente, construir)

    # --------------------------------------------------------------------- aulas
    def editar_aula(self, clave_aula, capacidad, piso, tiene_proyector, **extras) -> None:
        aula = self._sistema.aulas.get(str(clave_aula).strip().upper())
        if aula is None:
            raise ValueError("El aula seleccionada ya no existe.")
        creador = self._catalogo.obtener(aula.tipo())
        nueva = creador.crear_aula(aula.codigo_aula, capacidad, piso, tiene_proyector, **extras)  # valida
        cambios = [
            (aula, "capacidad", nueva.capacidad),
            (aula, "piso", nueva.piso),
            (aula, "tiene_proyector", nueva.tiene_proyector),
        ]
        cambios += [(aula, c.nombre, getattr(nueva, c.nombre)) for c in creador.campos_adicionales()]
        self._cambiar_atributos(cambios)

    # ---------------------------------------------------------------- académico
    def editar_asignatura(self, codigo, nombre, creditos, horas_teoricas, horas_practicas, descripcion) -> None:
        asignatura = self._sistema.asignaturas.get(str(codigo).strip().upper())
        if asignatura is None:
            raise ValueError("La asignatura seleccionada ya no existe.")
        nueva = Asignatura(asignatura.codigo, nombre, creditos, horas_teoricas, horas_practicas, descripcion)  # valida
        self._cambiar_atributos([
            (asignatura, "nombre", nueva.nombre),
            (asignatura, "creditos", nueva.creditos),
            (asignatura, "horas_teoricas", nueva.horas_teoricas),
            (asignatura, "horas_practicas", nueva.horas_practicas),
            (asignatura, "descripcion", nueva.descripcion),
        ])

    def editar_nivel(self, numero, nombre) -> None:
        nivel = self._sistema.niveles.get(numero)
        if nivel is None:
            raise ValueError("El nivel seleccionado ya no existe.")
        nuevo = Nivel(nivel.numero, nombre)  # valida
        self._cambiar_atributos([(nivel, "nombre", nuevo.nombre)])

    def quitar_asignatura_de_nivel(self, numero, codigo_asignatura) -> None:
        nivel = self._sistema.niveles.get(numero)
        if nivel is None:
            raise ValueError("El nivel seleccionado ya no existe.")
        asignatura = nivel.buscar_asignatura(codigo_asignatura)
        if asignatura is None:
            raise ValueError("Esa asignatura no pertenece al nivel.")
        periodo = self._sistema.periodo
        if periodo is not None:
            for paralelo in periodo.paralelos:
                if paralelo.nivel is nivel and any(a.asignatura is asignatura for a in paralelo.asignaciones):
                    raise ValueError(
                        f"El paralelo {paralelo.codigo} ya tiene una asignación de {asignatura.codigo}. "
                        "Elimina esa asignación (Planificación → Asignaciones del periodo) y vuelve a intentarlo."
                    )
        if hasattr(nivel, "quitar_asignatura"):
            nivel.quitar_asignatura(asignatura)
        elif hasattr(nivel, "_asignaturas"):
            coleccion = nivel._asignaturas
            if isinstance(coleccion, dict):
                coleccion.pop(asignatura.codigo, None)
            elif isinstance(coleccion, list):
                if asignatura in coleccion:
                    coleccion.remove(asignatura)
                else:
                    coleccion[:] = [a for a in coleccion if getattr(a, "codigo", None) != asignatura.codigo]
            elif isinstance(coleccion, set):
                coleccion.discard(asignatura)
            else:
                raise ValueError("No se pudo quitar la asignatura del nivel.")
        else:
            raise ValueError("No se pudo quitar la asignatura del nivel.")

    def editar_paralelo(self, codigo, jornada, cupo_maximo) -> None:
        periodo = self._sistema.periodo
        if periodo is None:
            raise ValueError("No hay un periodo activo.")
        paralelo = periodo.buscar_paralelo(codigo)
        if paralelo is None:
            raise ValueError("El paralelo seleccionado ya no existe.")
        nuevo = Paralelo(paralelo.codigo, jornada, cupo_maximo, paralelo.nivel, paralelo.periodo)  # valida
        if nuevo.cupo_maximo < paralelo.numero_estudiantes:
            raise ValueError(
                f"El cupo no puede ser menor que los {paralelo.numero_estudiantes} estudiantes ya inscritos."
            )
        self._cambiar_atributos([
            (paralelo, "jornada", nuevo.jornada),
            (paralelo, "cupo_maximo", nuevo.cupo_maximo),
        ])

    def editar_periodo(self, nombre, fecha_inicio, fecha_fin) -> None:
        periodo = self._sistema.periodo
        if periodo is None:
            raise ValueError("No hay un periodo activo.")
        nuevo = PeriodoAcademico(periodo.codigo, nombre, fecha_inicio, fecha_fin)  # valida
        self._cambiar_atributos([
            (periodo, "nombre", nuevo.nombre),
            (periodo, "fecha_inicio", nuevo.fecha_inicio),
            (periodo, "fecha_fin", nuevo.fecha_fin),
        ])

    # ------------------------------------------------------------- asignaciones
    def cambiar_docente(self, asignacion, nuevo_docente) -> None:
        """Cambia el docente de una asignación y revalida sus bloques."""
        if not isinstance(nuevo_docente, Docente):
            raise ValueError("Selecciona un docente válido.")
        anterior = asignacion.docente
        if nuevo_docente is anterior:
            return

        def aplicar():
            asignacion.docente = nuevo_docente
            try:
                nuevo_docente.asignar_asignatura(asignacion)  # valida carga máxima
            except Exception:
                asignacion.docente = anterior
                raise
            anterior.quitar_asignacion(asignacion)

        def revertir():
            asignacion.docente = anterior
            nuevo_docente.quitar_asignacion(asignacion)
            anterior.asignar_asignatura(asignacion)

        self._transaccion(aplicar, revertir)
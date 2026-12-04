"""Generador automático de horarios.

Convierte la demanda semanal de cada paralelo (horas de teoría y práctica por
asignatura) en bloques concretos: día, hora, docente y aula. Cada bloque se
comprueba con las mismas reglas de planificación que usa el gestor, así que
una propuesta completa nunca contiene cruces ni incumple aforo, jornada,
disponibilidad, equipos ni carga máxima de los docentes.
"""
from __future__ import annotations

import time as reloj
from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from datetime import time

from configuracion import DIAS, JORNADAS, TIPOS_SESION
from modelos.academico.asignacion_academica import AsignacionAcademica
from modelos.horarios.horario import Horario
from servicios.contratos import VerificadorBloques
from servicios.propuesta_horario import (
    BloquePropuesto,
    PropuestaHorario,
    ResultadoGeneracion,
    problemas_de_reglas_diarias,
)
from servicios.reglas_bloque import reglas_estandar
from servicios.validador_bloques import ValidadorBloques


@dataclass(frozen=True)
class ConfiguracionGenerador:
    """Parámetros de la búsqueda.

    duracion_bloque_min: duración máxima de un bloque; las horas semanales se
        reparten en bloques de este tamaño (el último puede ser más corto).
    paso_min: separación entre horas de inicio candidatas (60 = en punto).
    limite_nodos / limite_segundos: tope de la búsqueda. Si se alcanza sin una
        propuesta completa, el generador informa y no cambia nada.
    minimizar_huecos: si es True, cada bloque prueba primero las ubicaciones
        que dejan menos minutos libres entre clases del mismo paralelo.
    """

    duracion_bloque_min: int = 120
    paso_min: int = 60
    limite_nodos: int = 20_000
    limite_segundos: float = 15.0
    minimizar_huecos: bool = True

    def __post_init__(self):
        for nombre in ("duracion_bloque_min", "paso_min", "limite_nodos"):
            valor = getattr(self, nombre)
            if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
                raise ValueError(f"{nombre} debe ser un entero positivo.")
        if 60 % self.paso_min != 0:
            raise ValueError("paso_min debe dividir exactamente una hora (15, 30 o 60).")
        if self.duracion_bloque_min % self.paso_min != 0:
            raise ValueError("duracion_bloque_min debe ser múltiplo de paso_min.")
        if not isinstance(self.limite_segundos, (int, float)) or self.limite_segundos <= 0:
            raise ValueError("limite_segundos debe ser un número positivo.")
        if not isinstance(self.minimizar_huecos, bool):
            raise ValueError("minimizar_huecos debe ser verdadero o falso.")

@dataclass(frozen=True)
class TareaBloque:
    """Un bloque que hay que ubicar: de qué paralelo, asignatura y tipo, y cuánto dura."""

    paralelo: object
    asignatura: object
    tipo_sesion: str
    minutos: int


def dividir_en_bloques(horas: int, duracion_bloque_min: int) -> list[int]:
    """Reparte horas semanales en duraciones de bloque, en minutos.

    3 horas con bloques de 120 min -> [120, 60].
    """
    pendiente = horas * 60
    bloques = []
    while pendiente > 0:
        duracion = min(pendiente, duracion_bloque_min)
        bloques.append(duracion)
        pendiente -= duracion
    return bloques


def tareas_de_paralelo(paralelo, duracion_bloque_min: int) -> list[TareaBloque]:
    """Bloques que necesita un paralelo para cubrir todas las asignaturas de su nivel."""
    tareas = []
    for asignatura in paralelo.nivel.obtener_asignaturas():
        for tipo in TIPOS_SESION:
            for minutos in dividir_en_bloques(asignatura.horas_requeridas(tipo), duracion_bloque_min):
                tareas.append(TareaBloque(paralelo, asignatura, tipo, minutos))
    return tareas

def _hora(minutos: int) -> time:
    return time(minutos // 60, minutos % 60)


def _minutos(hora: time) -> int:
    return hora.hour * 60 + hora.minute

def _minutos_de_huecos(intervalos: list[tuple[int, int]]) -> int:
    """Minutos libres entre intervalos (inicio, fin) de un mismo día."""
    ordenados = sorted(intervalos)
    return sum(max(0, siguiente[0] - anterior[1])
               for anterior, siguiente in zip(ordenados, ordenados[1:]))


@dataclass(frozen=True)
class _Opcion:
    """Una forma válida de ubicar una tarea: docente, día, hora y aula."""

    docente: object
    dia: str
    inicio: int
    fin: int
    aula: object


@dataclass(frozen=True)
class _Aplicada:
    """Lo que se hizo al ubicar una opción, para poder deshacerlo."""

    clave: tuple
    asignacion: AsignacionAcademica
    horario: Horario
    creo_asignacion: bool


class _Busqueda:
    """Búsqueda en profundidad con retroceso (una instancia por ejecución).

    Trabaja con objetos temporales (AsignacionAcademica y Horario que NO se
    registran en docentes, paralelos ni aulas reales), así que nunca modifica
    la planificación vigente. Las reglas las decide el verificador de bloques.
    """

    def __init__(self, periodo, aulas, verificador, configuracion, tareas, candidatos):
        self._periodo = periodo
        self._aulas = aulas
        self._verificador = verificador
        self._config = configuracion
        self._tareas = tareas
        self._candidatos = candidatos
        self._vigentes = [a for p in periodo.paralelos for a in p.asignaciones]
        self._asignaciones: dict[tuple, AsignacionAcademica] = {}
        self._carga_extra: dict[int, int] = {}
        self._ocupacion: dict[str, list[Horario]] = {}
        self._ids = iter(range(1, 10**9))
        self.nodos = 0
        self.limite_alcanzado = False
        self._bloqueo = (-1, None, Counter())
        # Posiciones de las tareas de cada paralelo, para saber cuántas faltan
        # por ubicar después de la actual (poda de la regla "todos los días").
        self._posiciones: dict[str, list[int]] = {}
        for posicion, tarea in enumerate(tareas):
            self._posiciones.setdefault(tarea.paralelo.codigo, []).append(posicion)

    # ---- estado temporal -------------------------------------------------
    def _aplicar(self, tarea: TareaBloque, opcion: _Opcion) -> _Aplicada:
        clave = (tarea.paralelo.codigo, tarea.asignatura.codigo)
        asignacion = self._asignaciones.get(clave)
        creo = asignacion is None
        if creo:
            asignacion = AsignacionAcademica(
                next(self._ids), opcion.docente, tarea.asignatura, tarea.paralelo
            )
            self._asignaciones[clave] = asignacion
            docente_id = opcion.docente.id
            self._carga_extra[docente_id] = (
                self._carga_extra.get(docente_id, 0) + asignacion.horas_semanales
            )
        horario = Horario(
            next(self._ids), opcion.dia, _hora(opcion.inicio), _hora(opcion.fin),
            opcion.aula, tarea.tipo_sesion,
        )
        asignacion.agregar_horario(horario)
        self._ocupacion.setdefault(opcion.aula.codigo_aula, []).append(horario)
        return _Aplicada(clave, asignacion, horario, creo)

    def _deshacer(self, aplicada: _Aplicada) -> None:
        self._ocupacion[aplicada.horario.aula.codigo_aula].remove(aplicada.horario)
        aplicada.asignacion.quitar_horario(aplicada.horario)
        if aplicada.creo_asignacion:
            del self._asignaciones[aplicada.clave]
            self._carga_extra[aplicada.asignacion.docente.id] -= aplicada.asignacion.horas_semanales

    # ---- opciones de una tarea -------------------------------------------
    def _docentes_para(self, tarea: TareaBloque, rechazos: Counter) -> list:
        clave = (tarea.paralelo.codigo, tarea.asignatura.codigo)
        existente = self._asignaciones.get(clave)
        if existente is not None:
            return [existente.docente]
        horas = tarea.asignatura.horas_teoricas + tarea.asignatura.horas_practicas
        docentes = []
        for docente in self._candidatos[tarea.asignatura.codigo]:
            carga = docente.horas_asignadas(self._periodo) + self._carga_extra.get(docente.id, 0)
            if carga + horas > docente.max_horas_semanales:
                rechazos[f"El docente {docente.nombre} superaría su máximo semanal "
                         f"({carga + horas} > {docente.max_horas_semanales} horas)."] += 1
            else:
                docentes.append(docente)
        return docentes

    def _intervalos_del_paralelo(self, paralelo) -> dict[str, list[tuple[int, int]]]:
        """Bloques ya ubicados del paralelo en esta búsqueda, por día."""
        por_dia: dict[str, list[tuple[int, int]]] = {}
        for (codigo, _), asignacion in self._asignaciones.items():
            if codigo == paralelo.codigo:
                for h in asignacion.horarios:
                    por_dia.setdefault(h.dia, []).append((_minutos(h.hora_inicio), _minutos(h.hora_fin)))
        return por_dia

    def _ordenar_por_huecos(self, tarea: TareaBloque, opciones: list[_Opcion]) -> None:
        """Heurística voraz: primero lo que menos huecos añade al paralelo.

        Criterio (de mayor a menor prioridad): minutos de hueco que añade la
        opción en su día, preferir un día ya usado por el paralelo, luego el
        orden de la semana y la hora de inicio. A igualdad, se conserva el
        orden de docentes y aulas. Solo ordena la búsqueda: no descarta nada.
        """
        por_dia = self._intervalos_del_paralelo(tarea.paralelo)

        def costo(opcion: _Opcion):
            previos = por_dia.get(opcion.dia, [])
            adicional = (_minutos_de_huecos(previos + [(opcion.inicio, opcion.fin)])
                         - _minutos_de_huecos(previos))
            return (adicional, 0 if previos else 1, DIAS.index(opcion.dia), opcion.inicio)

        opciones.sort(key=costo)

    def _dias_de(self, paralelo) -> set[str]:
        """Días en los que el paralelo ya tiene alguna clase en esta búsqueda."""
        return set(self._intervalos_del_paralelo(paralelo))

    def _dias_de_asignatura(self, tarea: TareaBloque) -> set[str]:
        """Días en los que la asignatura de la tarea ya tiene clase en el paralelo."""
        asignacion = self._asignaciones.get((tarea.paralelo.codigo, tarea.asignatura.codigo))
        return {h.dia for h in asignacion.horarios} if asignacion else set()

    def _tareas_restantes_tras(self, posicion: int, paralelo) -> int:
        """Tareas del paralelo que quedan por ubicar después de la posición dada."""
        posiciones = self._posiciones[paralelo.codigo]
        return len(posiciones) - bisect_right(posiciones, posicion)

    def _opciones(self, tarea: TareaBloque, posicion: int) -> tuple[list[_Opcion], Counter]:
        """Ubicaciones válidas de una tarea.

        Además de las reglas del verificador, aquí se aplican las reglas diarias:
        la asignatura no puede repetirse en un día del paralelo y, tras ubicar el
        bloque, los días aún vacíos deben poder cubrirse con los bloques que
        faltan (si no, esa rama nunca llevaría a un horario válido).
        """
        dias_asignatura = self._dias_de_asignatura(tarea)
        dias_con_clase = self._dias_de(tarea.paralelo)
        dias_vacios = len([d for d in DIAS if d not in dias_con_clase])
        restantes = self._tareas_restantes_tras(posicion, tarea.paralelo)
        rechazos: Counter = Counter()
        clave = (tarea.paralelo.codigo, tarea.asignatura.codigo)
        base = self._vigentes + list(self._asignaciones.values())
        inicio_j, fin_j = (_minutos(h) for h in JORNADAS[tarea.paralelo.jornada])
        opciones = []
        for docente in self._docentes_para(tarea, rechazos):
            asignacion = self._asignaciones.get(clave)
            asignaciones = base
            if asignacion is None:
                asignacion = AsignacionAcademica(1, docente, tarea.asignatura, tarea.paralelo)
                asignaciones = base + [asignacion]
            for dia in DIAS:
                if dia in dias_asignatura:
                    rechazos[f"La asignatura {tarea.asignatura.codigo} ya tiene clase el {dia} "
                             f"en el paralelo {tarea.paralelo.codigo}."] += 1
                    continue
                vacios_tras = dias_vacios - (0 if dia in dias_con_clase else 1)
                if vacios_tras > restantes:
                    rechazos[f"Ubicar el bloque el {dia} dejaría días sin clases en el "
                             f"paralelo {tarea.paralelo.codigo}."] += 1
                    continue
                for inicio in range(inicio_j, fin_j - tarea.minutos + 1, self._config.paso_min):
                    fin = inicio + tarea.minutos
                    for aula in self._aulas:
                        candidato = Horario(
                            1, dia, _hora(inicio), _hora(fin), aula, tarea.tipo_sesion
                        )
                        try:
                            self._verificador.validar(asignacion, candidato, asignaciones)
                        except ValueError as error:
                            rechazos[str(error)] += 1
                            continue
                        if any(h.detectar_conflicto(candidato)
                               for h in self._ocupacion.get(aula.codigo_aula, ())):
                            rechazos[f"El aula {aula.codigo_aula} ya está ocupada en la propuesta."] += 1
                            continue
                        opciones.append(_Opcion(docente, dia, inicio, fin, aula))
                        if self._config.minimizar_huecos:
                            self._ordenar_por_huecos(tarea, opciones)
        return opciones, rechazos

    # ---- diagnóstico -----------------------------------------------------
    def _registrar_bloqueo(self, profundidad: int, rechazos: Counter) -> None:
        if profundidad > self._bloqueo[0]:
            self._bloqueo = (profundidad, self._tareas[profundidad], rechazos)

    def descripcion_bloqueo(self) -> str:
        profundidad, tarea, rechazos = self._bloqueo
        if tarea is None:
            return ""
        # La carga máxima del docente es una causa estructural aunque se cuente una
        # sola vez, así que se muestra primero; después, los motivos más frecuentes.
        ordenados = sorted(rechazos.items(), key=lambda par: ("máximo semanal" not in par[0], -par[1]))
        motivos = "; ".join(f"{texto} (x{veces})" for texto, veces in ordenados[:3])
        return (
            f" Bloqueo más profundo: no hubo ubicación posible para {tarea.asignatura.codigo} "
            f"({tarea.tipo_sesion}, {tarea.minutos} min) del paralelo {tarea.paralelo.codigo}, "
            f"tras ubicar {profundidad} de {len(self._tareas)} bloques. "
            f"Motivos más frecuentes: {motivos}."
        )

    # ---- búsqueda --------------------------------------------------------
    def _limite_superado(self, inicio: float) -> bool:
        return (self.nodos >= self._config.limite_nodos
                or reloj.monotonic() - inicio > self._config.limite_segundos)

    def ejecutar(self) -> PropuestaHorario | None:
        """Devuelve la primera propuesta completa o None (agotada o con tope)."""
        total = len(self._tareas)
        opciones: list = [None] * total
        aplicadas: list = [None] * total
        inicio_reloj = reloj.monotonic()
        i = 0
        while True:
            if i == total:
                propuesta = self._construir_propuesta()
                if self._cumple_reglas_diarias(propuesta):
                    return propuesta
                # Validación antes de aceptar: si incumple, se sigue buscando.
                i -= 1
                continue
            if opciones[i] is None:
                lista, rechazos = self._opciones(self._tareas[i], i)
                if not lista:
                    self._registrar_bloqueo(i, rechazos)
                opciones[i] = iter(lista)
            else:
                self._deshacer(aplicadas[i])
                aplicadas[i] = None
            if self._limite_superado(inicio_reloj):
                self.limite_alcanzado = True
                return None
            opcion = next(opciones[i], None)
            if opcion is None:
                opciones[i] = None
                i -= 1
                if i < 0:
                    return None
                continue
            aplicadas[i] = self._aplicar(self._tareas[i], opcion)
            self.nodos += 1
            i += 1

    def _cumple_reglas_diarias(self, propuesta: PropuestaHorario) -> bool:
        codigos = {t.paralelo.codigo for t in self._tareas}
        return not problemas_de_reglas_diarias(propuesta.bloques, codigos, DIAS)

    def _construir_propuesta(self) -> PropuestaHorario:
        bloques = [
            BloquePropuesto(
                asignacion.paralelo.codigo, asignacion.asignatura.codigo, asignacion.docente.id,
                h.dia, h.hora_inicio, h.hora_fin, h.aula.codigo_aula, h.tipo_sesion,
            )
            for asignacion in self._asignaciones.values()
            for h in asignacion.horarios
        ]
        bloques.sort(key=lambda b: (b.codigo_paralelo, DIAS.index(b.dia), b.hora_inicio, b.codigo_aula))
        return PropuestaHorario(tuple(bloques))


class GeneradorHorarios:
    """Genera una propuesta de horario completa sin modificar el sistema.

    candidatos_docente: {código de asignatura: docentes habilitados}. La
    habilitación es explícita (matriz acordada con el catálogo); no se deduce
    de la especialidad de texto libre del docente.

    Solo planifica los paralelos que aún no tienen asignaciones; los demás se
    respetan como horario vigente y se informan en `paralelos_omitidos`.
    """

    def __init__(self, periodo, aulas, candidatos_docente,
                 verificador: VerificadorBloques | None = None,
                 configuracion: ConfiguracionGenerador | None = None):
        if periodo is None:
            raise ValueError("El generador necesita un periodo académico.")
        if isinstance(aulas, dict):
            aulas = aulas.values()
        self._periodo = periodo
        # Aula más pequeña primero: se usa la que apenas cubre el cupo y se
        # reservan las grandes para quien las necesite.
        self._aulas = sorted(aulas, key=lambda a: (a.capacidad, a.codigo_aula))
        self._verificador = verificador or ValidadorBloques(reglas_estandar(self._aulas))
        self._config = configuracion or ConfiguracionGenerador()
        self._candidatos = {
            str(codigo).strip().upper(): tuple(docentes)
            for codigo, docentes in dict(candidatos_docente).items()
        }

    def _fallo(self, motivo: str, omitidos=(), nodos=0, limite=False) -> ResultadoGeneracion:
        return ResultadoGeneracion(None, motivo, nodos, limite, tuple(omitidos))

    def _tareas_ordenadas(self, paralelos) -> list[TareaBloque]:
        tareas = [t for p in paralelos for t in tareas_de_paralelo(p, self._config.duracion_bloque_min)]
        # Lo más escaso primero: prácticas (pocos laboratorios), bloques largos
        # y asignaturas con menos docentes candidatos.
        tareas.sort(key=lambda t: (
            t.tipo_sesion != "PRACTICA",
            -t.minutos,
            len(self._candidatos[t.asignatura.codigo]),
            t.paralelo.codigo,
            t.asignatura.codigo,
        ))
        return tareas

    def _imposibilidad_estructural(self, paralelos) -> str:
        """Detecta, sin buscar, demandas que no pueden cumplir las reglas diarias.

        Devuelve el motivo o una cadena vacía si la demanda es compatible.
        """
        dias = len(DIAS)
        for paralelo in paralelos:
            tareas = tareas_de_paralelo(paralelo, self._config.duracion_bloque_min)
            if len(tareas) < dias:
                return (
                    f"No fue posible generar un horario válido: el paralelo {paralelo.codigo} "
                    f"solo tiene {len(tareas)} bloque(s) por ubicar y necesita al menos {dias} "
                    f"para tener clases todos los días ({', '.join(DIAS)})."
                )
            por_asignatura = Counter(t.asignatura.codigo for t in tareas)
            for codigo, bloques in por_asignatura.items():
                if bloques > dias:
                    return (
                        f"No fue posible generar un horario válido: {codigo} necesita {bloques} "
                        f"bloques en el paralelo {paralelo.codigo}, pero solo hay {dias} días y "
                        "una asignatura no puede repetirse en el mismo día."
                    )
        return ""

    def generar(self) -> ResultadoGeneracion:
        periodo = self._periodo
        if periodo.estado != "ABIERTO":
            return self._fallo("El periodo no está ABIERTO: no se puede generar un horario.")
        paralelos = list(periodo.paralelos)
        if not paralelos:
            return self._fallo("El periodo no tiene paralelos que planificar.")
        pendientes = [p for p in paralelos if not p.asignaciones]
        omitidos = [p.codigo for p in paralelos if p.asignaciones]
        if not pendientes:
            return self._fallo(
                "Todos los paralelos ya tienen asignaciones; no hay nada que generar.", omitidos
            )

        for paralelo in pendientes:
            asignaturas = paralelo.nivel.obtener_asignaturas()
            if not asignaturas:
                return self._fallo(
                    f"El nivel {paralelo.nivel.numero} del paralelo {paralelo.codigo} "
                    "no tiene asignaturas.", omitidos)
            sin_docente = [a.codigo for a in asignaturas if not self._candidatos.get(a.codigo)]
            if sin_docente:
                return self._fallo(
                    "Faltan docentes candidatos (matriz materia-docente) para: "
                    f"{', '.join(sin_docente)}.", omitidos)

        tareas = self._tareas_ordenadas(pendientes)
        if not tareas:
            return self._fallo("Las asignaturas no tienen horas por planificar.", omitidos)

        imposible = self._imposibilidad_estructural(pendientes)
        if imposible:
            return self._fallo(imposible, omitidos)

        busqueda = _Busqueda(periodo, self._aulas, self._verificador, self._config,
                             tareas, self._candidatos)
        propuesta = busqueda.ejecutar()
        if propuesta is None:
            if busqueda.limite_alcanzado:
                motivo = (
                    f"No fue posible generar un horario válido: se alcanzó el límite de búsqueda ({self._config.limite_nodos} pasos o "
                    f"{self._config.limite_segundos} s) sin una propuesta completa."
                )
            else:
                motivo = (
                    "No fue posible generar un horario válido: no existe una propuesta completa "
                    "(todos los días con clases, sin repetir asignatura en un día) con los datos y reglas actuales "
                    f"(búsqueda agotada en {busqueda.nodos} pasos)."
                )
            return self._fallo(motivo + busqueda.descripcion_bloqueo(), omitidos,
                               busqueda.nodos, busqueda.limite_alcanzado)

        problemas = problemas_de_reglas_diarias(
            propuesta.bloques, {p.codigo for p in pendientes}, DIAS)
        if problemas:
            return self._fallo(
                "No fue posible generar un horario válido: " + " ".join(problemas),
                omitidos, busqueda.nodos)

        motivo = (
            f"Propuesta completa: {len(propuesta)} bloques para {len(pendientes)} paralelo(s), "
            f"con {propuesta.huecos_minutos} min de huecos ({busqueda.nodos} pasos de búsqueda). "
            + ("Se probaron primero las ubicaciones que dejan menos huecos; es una heurística, "
               "no una prueba de que sea el mejor horario posible."
               if self._config.minimizar_huecos else
               "Es la primera solución válida encontrada, sin buscar reducir huecos.")
        )
        return ResultadoGeneracion(propuesta, motivo, busqueda.nodos, False, tuple(omitidos))
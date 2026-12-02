"""Menú de consola para asignaciones y planificación de horarios."""

from modelos.usuarios.docente import Docente
from servicios.gestor_horarios import GestorHorarios


def _descripcion(elemento):
    if isinstance(elemento, Docente):
        return f"ID {elemento.id} | {elemento.nombre} | {elemento.especialidad}"
    if hasattr(elemento, "id_asignacion"):
        return (
            f"{elemento.asignatura.codigo} - {elemento.asignatura.nombre} | "
            f"{elemento.docente.nombre} | paralelo {elemento.paralelo.codigo}"
        )
    if hasattr(elemento, "codigo_aula"):
        return f"{elemento.codigo_aula} | {elemento.tipo()} | capacidad {elemento.capacidad}"
    if hasattr(elemento, "cupo_maximo"):
        return f"{elemento.codigo} | {elemento.nivel.nombre} | {elemento.jornada}"
    if hasattr(elemento, "codigo") and hasattr(elemento, "nombre"):
        return f"{elemento.codigo} | {elemento.nombre}"
    return str(elemento)


def _seleccionar(opciones, etiqueta, leer_entero):
    if not opciones:
        print(f"No hay {etiqueta} disponibles.")
        return None
    for indice, elemento in enumerate(opciones, start=1):
        print(f"{indice}. {_descripcion(elemento)}")
    seleccion = leer_entero("Selecciona el número correspondiente: ")
    if seleccion > len(opciones):
        print("Selección fuera de rango.")
        return None
    return opciones[seleccion - 1]


def _asignaciones(periodo):
    return [a for paralelo in periodo.paralelos for a in paralelo.asignaciones]


def _crear_asignacion(sistema, gestor, leer_entero):
    docentes = [u for u in sistema.usuarios.values() if isinstance(u, Docente)]
    paralelos = list(sistema.periodo.paralelos)
    docente = _seleccionar(docentes, "docentes", leer_entero)
    if docente is None:
        return
    print("\nParalelos:")
    paralelo = _seleccionar(paralelos, "paralelos", leer_entero)
    if paralelo is None:
        return
    asignaturas = paralelo.nivel.obtener_asignaturas()
    if not asignaturas:
        print("El nivel del paralelo todavía no tiene asignaturas.")
        return
    print("\nAsignaturas del nivel:")
    asignatura = _seleccionar(asignaturas, "asignaturas", leer_entero)
    if asignatura is None:
        return

    asignacion = gestor.crear_asignacion(
        sistema.nuevo_id("asignacion"), docente, asignatura, paralelo
    )
    print(
        f"Asignación {asignacion.id_asignacion} creada: "
        f"{asignatura.codigo} en paralelo {paralelo.codigo}."
    )


def _crear_bloque(sistema, gestor, leer_entero, leer_hora):
    asignaciones = _asignaciones(sistema.periodo)
    if not asignaciones:
        print("Primero crea una asignación académica.")
        return
    print("\nAsignaciones:")
    asignacion = _seleccionar(asignaciones, "asignaciones", leer_entero)
    if asignacion is None:
        return

    aulas = list(sistema.aulas.values())
    if not aulas:
        print("Primero registra un aula.")
        return
    print("\nAulas:")
    aula = _seleccionar(aulas, "aulas", leer_entero)
    if aula is None:
        return

    dia = input("Día (por ejemplo, LUNES): ").strip()
    inicio = leer_hora("Hora inicial (HH:MM): ")
    fin = leer_hora("Hora final (HH:MM): ")
    tipo = input("Tipo de sesión (TEORIA/PRACTICA): ").strip().upper()

    bloque = gestor.crear_horario(
        sistema.nuevo_id("horario"),
        asignacion,
        dia,
        inicio,
        fin,
        aula,
        tipo,
    )
    print(
        f"Bloque {bloque.id_horario} creado: {asignacion.asignatura.nombre}, "
        f"paralelo {asignacion.paralelo.codigo}, {bloque} [{bloque.tipo_sesion}]."
    )


def _mostrar_horarios(periodo):
    asignaciones = _asignaciones(periodo)
    if not asignaciones:
        print("Todavía no hay asignaciones.")
        return
    for asignacion in asignaciones:
        print(
            f"\n{asignacion.asignatura.codigo} - {asignacion.asignatura.nombre} | "
            f"Docente: {asignacion.docente.nombre} | Paralelo: {asignacion.paralelo.codigo}"
        )
        if not asignacion.horarios:
            print("  Sin bloques programados.")
        for bloque in asignacion.horarios:
            print(f"  ID {bloque.id_horario}: {bloque} [{bloque.tipo_sesion}]")


def menu_planificacion(sistema, leer_entero, leer_hora):
    periodo = sistema.periodo
    if periodo is None:
        print("Primero debes crear un periodo académico.")
        return

    gestor = GestorHorarios(periodo, sistema.aulas)
    while True:
        print("\n--- Planificación ---")
        print("1. Crear asignación docente-asignatura-paralelo")
        print("2. Programar bloque")
        print("3. Consultar planificación")
        print("4. Validar planificación")
        print("0. Volver")

        opcion = leer_entero("Selecciona una opción: ", minimo=0)
        try:
            if opcion == 0:
                return
            elif opcion == 1:
                _crear_asignacion(sistema, gestor, leer_entero)
            elif opcion == 2:
                _crear_bloque(sistema, gestor, leer_entero, leer_hora)
            elif opcion == 3:
                _mostrar_horarios(periodo)
            elif opcion == 4:
                problemas = gestor.validar_planificacion()
                if problemas:
                    print("La planificación tiene pendientes:")
                    for problema in problemas:
                        print(f"- {problema}")
                else:
                    print("La planificación cumple las horas requeridas.")
            else:
                print("Opción no válida.")
        except (TypeError, ValueError) as error:
            print(f"No se pudo completar la operación: {error}")

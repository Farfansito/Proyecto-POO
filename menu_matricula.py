"""Menú de consola para matrícula y consulta de horarios."""

from modelos.usuarios.estudiante import Estudiante
from servicios.fachada_matricula import FachadaMatricula


def _seleccionar_estudiante(sistema, leer_entero):
    estudiantes = [u for u in sistema.usuarios.values() if isinstance(u, Estudiante)]
    if not estudiantes:
        print("Todavía no hay estudiantes registrados.")
        return None
    for estudiante in estudiantes:
        print(f"ID {estudiante.id} | {estudiante.nombre} | {estudiante.correo}")
    id_estudiante = leer_entero("ID del estudiante: ")
    estudiante = sistema.usuarios.get(id_estudiante)
    if not isinstance(estudiante, Estudiante):
        print("No existe un estudiante con ese ID.")
        return None
    return estudiante


def menu_matricula(sistema, leer_entero):
    if sistema.periodo is None:
        print("Primero debes crear un periodo académico.")
        return
    fachada = FachadaMatricula(sistema)

    while True:
        print("\n--- Matrícula ---")
        print("1. Matricular estudiante en un paralelo")
        print("2. Consultar horario de estudiante")
        print("0. Volver")

        opcion = leer_entero("Selecciona una opción: ", minimo=0)
        try:
            if opcion == 0:
                return
            elif opcion == 1:
                if not sistema.periodo.paralelos:
                    print("El periodo todavía no tiene paralelos.")
                    continue
                estudiante = _seleccionar_estudiante(sistema, leer_entero)
                if estudiante is None:
                    continue
                print("\nParalelos disponibles:")
                for paralelo in sistema.periodo.paralelos:
                    print(
                        f"{paralelo.codigo} | {paralelo.nivel.nombre} | "
                        f"{paralelo.jornada} | cupos "
                        f"{paralelo.numero_estudiantes}/{paralelo.cupo_maximo}"
                    )
                codigo = input("Código del paralelo: ").strip().upper()
                matricula = fachada.matricular(estudiante.id, codigo)
                print(
                    f"Matrícula {matricula.estado.lower()} para "
                    f"{estudiante.nombre} en el paralelo {codigo}."
                )
            elif opcion == 2:
                estudiante = _seleccionar_estudiante(sistema, leer_entero)
                if estudiante is None:
                    continue
                horarios = fachada.consultar_horario(estudiante.id)
                if not horarios:
                    print("El estudiante todavía no tiene horario confirmado.")
                    continue
                print(f"Horario de {estudiante.nombre}:")
                for bloque in horarios:
                    print(
                        f"- {bloque} [{bloque.tipo_sesion}] "
                        f"@ {bloque.aula.codigo_aula}"
                    )
            else:
                print("Opción no válida.")
        except (TypeError, ValueError) as error:
            print(f"No se pudo completar la operación: {error}")

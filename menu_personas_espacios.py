"""Menú de consola para registrar personas y gestionar aulas."""

from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from menu_aulas import menu_aulas


def _registrar_docente(sistema, leer_entero, leer_hora):
    docente = Docente(
        sistema.nuevo_id("usuario"),
        input("Nombre: ").strip(),
        input("Correo: ").strip(),
        input("Especialidad: ").strip(),
        leer_entero("Máximo de horas semanales: "),
    )

    while not docente.disponibilidades:
        try:
            dia = input("Día disponible (por ejemplo, LUNES): ").strip()
            inicio = leer_hora("Hora inicial (HH:MM): ")
            fin = leer_hora("Hora final (HH:MM): ")
            docente.agregar_disponibilidad(dia, inicio, fin)
        except (TypeError, ValueError) as error:
            print(f"Disponibilidad no válida: {error}")

    while input("¿Agregar otra disponibilidad? (s/n): ").strip().lower() in ("s", "si", "sí"):
        try:
            dia = input("Día disponible: ").strip()
            inicio = leer_hora("Hora inicial (HH:MM): ")
            fin = leer_hora("Hora final (HH:MM): ")
            docente.agregar_disponibilidad(dia, inicio, fin)
        except (TypeError, ValueError) as error:
            print(f"Disponibilidad no válida: {error}")

    sistema.registrar_usuario(docente)
    print(f"Docente registrado con ID {docente.id}.")


def _registrar_estudiante(sistema):
    estudiante = Estudiante(
        sistema.nuevo_id("usuario"),
        input("Nombre: ").strip(),
        input("Correo: ").strip(),
        input("Cédula (10 dígitos): ").strip(),
        input("Carrera: ").strip(),
    )
    sistema.registrar_usuario(estudiante)
    print(f"Estudiante registrado con ID {estudiante.id}.")


def _consultar_personas(sistema):
    if not sistema.usuarios:
        print("Todavía no hay personas registradas.")
        return

    for persona in sistema.usuarios.values():
        tipo = type(persona).__name__
        print(f"ID {persona.id} | {tipo} | {persona.nombre} | {persona.correo}")


def menu_personas_espacios(sistema, servicio_aulas, leer_entero, leer_hora):
    while True:
        print("\n--- Personas y espacios ---")
        print("1. Registrar docente")
        print("2. Registrar estudiante")
        print("3. Gestionar aulas")
        print("4. Consultar personas")
        print("0. Volver")

        opcion = leer_entero("Selecciona una opción: ", minimo=0)
        try:
            if opcion == 0:
                return
            elif opcion == 1:
                _registrar_docente(sistema, leer_entero, leer_hora)
            elif opcion == 2:
                _registrar_estudiante(sistema)
            elif opcion == 3:
                menu_aulas(servicio_aulas, leer_entero)
            elif opcion == 4:
                _consultar_personas(sistema)
            else:
                print("Opción no válida.")
        except (TypeError, ValueError) as error:
            print(f"No se pudo completar la operación: {error}")

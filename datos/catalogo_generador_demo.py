"""Catálogo académico mínimo para la demostración del generador.

La compatibilidad materia-docente se declara por IDs explícitos; no se deduce
del texto libre de Docente.especialidad.
"""

from collections.abc import Mapping

from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.usuarios.docente import Docente


_CANDIDATOS_DOCENTE_POR_CODIGO = (
    ("POO-101", (1, 3)),
    ("BD-101", (2,)),
)


def crear_catalogo_generador_demo(docentes_por_id):
    """Crea el catálogo de Primero y su matriz explícita de candidatos.

    `docentes_por_id` debe ser un mapeo de ID a instancias Docente ya
    registradas. El resultado contiene `niveles` (por número), `asignaturas`
    (por código) y `candidatos_docente` (por código de asignatura). La función
    no modifica el sistema recibido.
    """
    if not isinstance(docentes_por_id, Mapping):
        raise ValueError("Los docentes deben proporcionarse como un mapeo por ID")

    candidatos_docente = {}
    for codigo, ids_docentes in _CANDIDATOS_DOCENTE_POR_CODIGO:
        candidatos = []
        for id_docente in ids_docentes:
            docente = docentes_por_id.get(id_docente)
            if not isinstance(docente, Docente) or docente.id != id_docente:
                raise ValueError(
                    f"Falta el docente candidato con ID {id_docente} para {codigo}"
                )
            candidatos.append(docente)
        candidatos_docente[codigo] = tuple(candidatos)

    nivel = Nivel(1, "Primer nivel")
    asignaturas = (
        Asignatura(
            "POO-101",
            "Programación Orientada a Objetos",
            4,
            2,
            2,
            equipos_requeridos={"TEORIA": ["Proyector"], "PRACTICA": ["PC"]},
        ),
        Asignatura("BD-101", "Bases de Datos", 3, 2, 0),
    )
    for asignatura in asignaturas:
        nivel.agregar_asignatura(asignatura)

    return {
        "niveles": {nivel.numero: nivel},
        "asignaturas": {asignatura.codigo: asignatura for asignatura in asignaturas},
        "candidatos_docente": candidatos_docente,
    }

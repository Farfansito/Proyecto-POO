"""Catálogo académico mínimo para la demostración del generador.

La compatibilidad materia-docente se declara por IDs explícitos; no se deduce
del texto libre de Docente.especialidad.
"""

from collections.abc import Mapping, Sequence

from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.usuarios.docente import Docente


_CANDIDATOS_DOCENTE_POR_CODIGO = (
    ("POO-101", (1, 3)),
    ("BD-101", (2,)),
)


def _normalizar_matriz(candidatos_docente_por_codigo, codigos_asignatura):
    if candidatos_docente_por_codigo is None:
        candidatos_docente_por_codigo = dict(_CANDIDATOS_DOCENTE_POR_CODIGO)
    if not isinstance(candidatos_docente_por_codigo, Mapping):
        raise ValueError("La matriz de candidatos debe ser un mapeo por asignatura")

    codigos = {codigo.casefold(): codigo for codigo in codigos_asignatura}
    matriz = {}
    for codigo, ids_docentes in candidatos_docente_por_codigo.items():
        if not isinstance(codigo, str) or not codigo.strip():
            raise ValueError("Cada clave de la matriz debe ser un código de asignatura")
        codigo_normalizado = codigo.strip().casefold()
        if codigo_normalizado not in codigos:
            raise ValueError(f"La matriz contiene una asignatura desconocida: {codigo!r}")
        codigo_canonico = codigos[codigo_normalizado]
        if codigo_canonico in matriz:
            raise ValueError(f"La matriz repite la asignatura {codigo_canonico}")
        if isinstance(ids_docentes, (str, bytes)) or not isinstance(ids_docentes, Sequence):
            raise ValueError(
                f"Los candidatos de {codigo_canonico} deben ser una lista o tupla de IDs"
            )

        ids_normalizados = []
        for id_docente in ids_docentes:
            if (
                isinstance(id_docente, bool)
                or not isinstance(id_docente, int)
                or id_docente <= 0
            ):
                raise ValueError(f"El ID de candidato para {codigo_canonico} debe ser positivo")
            if id_docente in ids_normalizados:
                raise ValueError(
                    f"El ID {id_docente} está repetido entre los candidatos de {codigo_canonico}"
                )
            ids_normalizados.append(id_docente)
        matriz[codigo_canonico] = tuple(ids_normalizados)

    faltantes = [codigo for codigo in codigos_asignatura if codigo not in matriz]
    if faltantes:
        raise ValueError(
            "La matriz debe incluir todas las asignaturas: " + ", ".join(faltantes)
        )
    return matriz


def crear_catalogo_generador_demo(
    docentes_por_id, candidatos_docente_por_codigo=None
):
    """Crea el catálogo de Primero y su matriz explícita de candidatos.

    `docentes_por_id` debe ser un mapeo de ID a instancias Docente ya
    registradas. El resultado contiene `niveles` (por número), `asignaturas`
    (por código) y `candidatos_docente` (por código de asignatura). La función
    no modifica los docentes recibidos. Se puede pasar una matriz propia, con
    una secuencia ordenada de IDs por cada asignatura; una secuencia vacía
    representa que esa asignatura no tiene candidatos compatibles.
    """
    if not isinstance(docentes_por_id, Mapping):
        raise ValueError("Los docentes deben proporcionarse como un mapeo por ID")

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

    matriz_ids = _normalizar_matriz(
        candidatos_docente_por_codigo,
        tuple(asignatura.codigo for asignatura in asignaturas),
    )
    candidatos_docente = {}
    for codigo, ids_docentes in matriz_ids.items():
        candidatos = []
        for id_docente in ids_docentes:
            docente = docentes_por_id.get(id_docente)
            if not isinstance(docente, Docente) or docente.id != id_docente:
                raise ValueError(
                    f"Falta el docente candidato con ID {id_docente} para {codigo}"
                )
            candidatos.append(docente)
        candidatos_docente[codigo] = tuple(candidatos)

    return {
        "niveles": {nivel.numero: nivel},
        "asignaturas": {asignatura.codigo: asignatura for asignatura in asignaturas},
        "candidatos_docente": candidatos_docente,
    }

"""Persistencia de SCHOS: datos administrativos comunes y un JSON por periodo.

    datos/
        administrativo.json   docentes, estudiantes, administradores y contadores de IDs
        inhabilitados.json    periodos académicos inhabilitados (código, motivo, fechas)
        periodos/
            2027-1.json       niveles, paralelos, asignaturas, recursos (aulas),
            2027-2.json       asignaciones docentes, horarios y matrículas
            ...               de ese periodo, y nada más

AlmacenJSON (persistencia.py) convierte el estado del sistema a un diccionario
interno; este módulo lo reparte (`dividir_datos`) o lo vuelve a unir
(`unir_datos`) y escribe los archivos de forma segura.

Los docentes y estudiantes tienen su ficha solo en administrativo.json; los
periodos los referencian por ID. Los periodos inhabilitados conservan todo su
contenido en su propio archivo de periodos/.

Mientras no hay periodo activo, el catálogo (niveles, asignaturas, aulas) vive
en la clave `plantilla` de administrativo.json y sirve de base al próximo periodo.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

VERSION = 2
VERSION_HEREDADA = 1
ADMINISTRATIVO = "administrativo.json"
INHABILITADOS = "inhabilitados.json"
CARPETA_PERIODOS = "periodos"
ARCHIVO_HEREDADO = "schos.json"
RESPALDO_MIGRACION = "respaldo_migracion"
# Los cuatro archivos de la versión anterior (un solo periodo activo).
RECURSOS_HEREDADO = "recursos.json"
ASIGNACIONES_HEREDADO = "asignaciones_horario.json"
HEREDADOS = (ADMINISTRATIVO, RECURSOS_HEREDADO, ASIGNACIONES_HEREDADO, INHABILITADOS)

_CONTADORES = ("usuario", "asignacion", "horario", "matricula")
_CATALOGO = ("niveles", "asignaturas", "recursos")


class ErrorDatos(ValueError):
    """Los archivos de datos están dañados, incompletos o son inconsistentes."""


def _clave(codigo) -> str:
    return str(codigo).strip().upper()


def _es_periodo(nombre: str) -> bool:
    return nombre.startswith(CARPETA_PERIODOS + "/")


# --------------------------------------------------------------------------- reparto
def _separar_candidatos(asignaturas: list) -> tuple[list, dict]:
    limpias, candidatos = [], {}
    for registro in asignaturas:
        registro = dict(registro)
        ids = registro.pop("docentes_candidatos", [])
        if ids:
            candidatos[_clave(registro["codigo"])] = list(ids)
        limpias.append(registro)
    return limpias, candidatos


def _catalogo(datos: dict) -> dict:
    candidatos = {_clave(c): list(ids) for c, ids in datos.get("candidatos_docente", {}).items()}
    return {
        "niveles": datos["niveles"],
        "asignaturas": [
            {**a, "docentes_candidatos": candidatos.get(_clave(a["codigo"]), [])}
            for a in datos["asignaturas"]
        ],
        "recursos": datos["aulas"],
    }


def _archivo_periodo(cabecera: dict, paralelos: list, matriculas: list, catalogo: dict) -> dict:
    """Contenido del JSON de un periodo (paralelos y asignaciones en listas planas)."""
    planos, asignaciones = [], []
    for paralelo in paralelos:
        planos.append({
            "codigo": paralelo["codigo"],
            "jornada": paralelo["jornada"],
            "cupo_maximo": paralelo["cupo_maximo"],
            "nivel": paralelo["nivel"],
        })
        for asignacion in paralelo["asignaciones"]:
            asignaciones.append({
                "id": asignacion["id"],
                "paralelo": paralelo["codigo"],
                "asignatura": asignacion["asignatura"],
                "docente": asignacion["docente"],
                "horarios": asignacion["horarios"],
            })
    return {
        "version": VERSION,
        "periodo": cabecera,
        "niveles": catalogo["niveles"],
        "paralelos": planos,
        "asignaturas": catalogo["asignaturas"],
        "recursos": catalogo["recursos"],
        "asignaciones": asignaciones,
        "matriculas": matriculas,
    }


def _paralelos_anidados(archivo: dict) -> list:
    por_paralelo = {_clave(p["codigo"]): [] for p in archivo["paralelos"]}
    for asignacion in archivo["asignaciones"]:
        por_paralelo[_clave(asignacion["paralelo"])].append({
            "id": asignacion["id"],
            "docente": asignacion["docente"],
            "asignatura": asignacion["asignatura"],
            "horarios": asignacion["horarios"],
        })
    return [
        {
            "codigo": p["codigo"],
            "jornada": p["jornada"],
            "cupo_maximo": p["cupo_maximo"],
            "nivel": p["nivel"],
            "asignaciones": por_paralelo[_clave(p["codigo"])],
        }
        for p in archivo["paralelos"]
    ]


def _ruta_nueva(periodo: dict, ocupados: set[str]) -> str:
    """periodos/<nombre>.json; si el nombre no sirve o ya existe, usa el código."""
    for base in (periodo["nombre"], periodo["codigo"], f"{periodo['nombre']}-{periodo['codigo']}"):
        seguro = re.sub(r"[^A-Za-z0-9._-]+", "-", str(base).strip()).strip("-.")
        ruta = f"{CARPETA_PERIODOS}/{seguro}.json"
        if seguro and ruta.lower() not in ocupados:
            return ruta
    raise ErrorDatos(f"No se pudo asignar un nombre de archivo al periodo {periodo['codigo']!r}.")


def archivo_periodo_activo(datos: dict, rutas: dict[str, str] | None = None) -> tuple[str, dict]:
    """(ruta, contenido) del archivo del periodo activo; reutiliza su ruta si ya existe."""
    periodo = datos["periodo"]
    rutas = rutas or {}
    ruta = rutas.get(_clave(periodo["codigo"]))
    if ruta is None:
        ruta = _ruta_nueva(periodo, {r.lower() for r in rutas.values()})
    cabecera = {k: v for k, v in periodo.items() if k != "paralelos"}
    return ruta, _archivo_periodo(cabecera, periodo["paralelos"], datos["matriculas"], _catalogo(datos))


def dividir_datos(datos: dict, rutas: dict[str, str] | None = None,
                  existentes: dict[str, dict] | None = None) -> dict[str, dict]:
    """Reparte el diccionario interno de SCHOS entre los archivos de datos.

    `rutas`: archivos de periodo que ya existen (clave de código -> ruta).
    `existentes`: contenido actual de los archivos de periodos inhabilitados, para
    conservar su propio catálogo en lugar de sobrescribirlo con el del sistema.
    """
    rutas = dict(rutas or {})
    existentes = existentes or {}
    usuarios = datos["usuarios"]
    docentes = [u for u in usuarios if u["tipo"] == "DOCENTE"]
    estudiantes = [u for u in usuarios if u["tipo"] == "ESTUDIANTE"]
    administradores = [u for u in usuarios if u["tipo"] == "ADMINISTRADOR"]
    if len(docentes) + len(estudiantes) + len(administradores) != len(usuarios):
        raise ErrorDatos("Hay usuarios de un tipo desconocido.")

    periodo = datos["periodo"]
    if periodo is None and datos["matriculas"]:
        raise ErrorDatos("Hay matrículas sin periodo académico activo.")

    administrativo = {
        "version": VERSION,
        "docentes": docentes,
        "estudiantes": estudiantes,
        "administradores": administradores,
        "siguientes_ids": {k: datos["siguientes_ids"][k] for k in _CONTADORES},
    }
    catalogo = _catalogo(datos)
    if periodo is None:
        administrativo["plantilla"] = catalogo
    archivos: dict[str, dict] = {ADMINISTRATIVO: administrativo}

    if periodo is not None:
        ruta, contenido = archivo_periodo_activo(datos, rutas)
        archivos[ruta] = contenido
        rutas[_clave(periodo["codigo"])] = ruta

    inhabilitados = []
    for inhabilitado in datos.get("inhabilitados", []):
        inhabilitados.append({k: v for k, v in inhabilitado.items() if k not in ("paralelos", "matriculas")})
        clave = _clave(inhabilitado["codigo"])
        ruta = rutas.get(clave) or _ruta_nueva(inhabilitado, {r.lower() for r in rutas.values()})
        if ruta in archivos:
            raise ErrorDatos(f"El periodo {inhabilitado['codigo']} figura a la vez como activo e inhabilitado.")
        rutas[clave] = ruta
        previo = existentes.get(ruta)
        base = {k: previo[k] for k in _CATALOGO} if previo else catalogo
        cabecera = {
            "codigo": inhabilitado["codigo"],
            "nombre": inhabilitado["nombre"],
            "fecha_inicio": inhabilitado["fecha_inicio"],
            "fecha_fin": inhabilitado["fecha_fin"],
            "estado": inhabilitado["estado_previo"],
        }
        archivos[ruta] = _archivo_periodo(cabecera, inhabilitado["paralelos"], inhabilitado["matriculas"], base)
    archivos[INHABILITADOS] = {"version": VERSION, "periodos": inhabilitados}
    return archivos


def unir_datos(archivos: dict[str, dict], activo=None) -> dict:
    """Operación inversa: reconstruye el diccionario interno de SCHOS.

    `activo` es el código del periodo cuyo archivo se carga como periodo activo;
    sin él no hay periodo activo y el catálogo sale de la plantilla.
    """
    admin = archivos[ADMINISTRATIVO]
    por_codigo = {_clave(c["periodo"]["codigo"]): c for n, c in archivos.items() if _es_periodo(n)}

    usuarios = sorted(
        admin["docentes"] + admin["estudiantes"] + admin["administradores"], key=lambda u: u["id"]
    )

    periodo, matriculas = None, []
    if activo is not None:
        archivo = por_codigo[_clave(activo)]
        origen = archivo
        periodo = dict(archivo["periodo"])
        periodo["paralelos"] = _paralelos_anidados(archivo)
        matriculas = archivo["matriculas"]
    else:
        origen = admin.get("plantilla") or {"niveles": [], "asignaturas": [], "recursos": []}
    asignaturas, candidatos = _separar_candidatos(origen["asignaturas"])

    inhabilitados = []
    for meta in archivos[INHABILITADOS]["periodos"]:
        archivo = por_codigo[_clave(meta["codigo"])]
        inhabilitados.append({**meta, "paralelos": _paralelos_anidados(archivo), "matriculas": archivo["matriculas"]})

    return {
        "version": VERSION_HEREDADA,
        "usuarios": usuarios,
        "aulas": origen["recursos"],
        "asignaturas": asignaturas,
        "niveles": origen["niveles"],
        "periodo": periodo,
        "matriculas": matriculas,
        "candidatos_docente": candidatos,
        "siguientes_ids": dict(admin["siguientes_ids"]),
        "inhabilitados": inhabilitados,
    }


def unir_heredado(archivos: dict[str, dict]) -> dict:
    """Une los cuatro archivos de la versión anterior (migración)."""
    admin = archivos[ADMINISTRATIVO]
    recursos = archivos[RECURSOS_HEREDADO]
    asignaciones = archivos[ASIGNACIONES_HEREDADO]
    usuarios = sorted(
        admin["docentes"] + admin["estudiantes"] + admin["administradores"], key=lambda u: u["id"]
    )
    asignaturas, candidatos = _separar_candidatos(recursos["asignaturas"])

    periodo = None
    if recursos["periodo"] is not None:
        por_paralelo = {_clave(p["codigo"]): [] for p in recursos["paralelos"]}
        for asignacion in asignaciones["asignaciones"]:
            por_paralelo[_clave(asignacion["paralelo"])].append({
                "id": asignacion["id"],
                "docente": asignacion["docente"],
                "asignatura": asignacion["asignatura"],
                "horarios": asignacion["horarios"],
            })
        periodo = dict(recursos["periodo"])
        periodo["paralelos"] = [
            {
                "codigo": p["codigo"],
                "jornada": p["jornada"],
                "cupo_maximo": p["cupo_maximo"],
                "nivel": p["nivel"],
                "asignaciones": por_paralelo[_clave(p["codigo"])],
            }
            for p in recursos["paralelos"]
        ]
    return {
        "version": VERSION_HEREDADA,
        "usuarios": usuarios,
        "aulas": recursos["aulas"],
        "asignaturas": asignaturas,
        "niveles": recursos["niveles"],
        "periodo": periodo,
        "matriculas": admin["matriculas"],
        "candidatos_docente": candidatos,
        "siguientes_ids": {**admin["siguientes_ids"], **asignaciones["siguientes_ids"]},
        "inhabilitados": archivos[INHABILITADOS]["periodos"],
    }


# --------------------------------------------------------------------------- integridad
def _duplicados(valores) -> list:
    vistos, repetidos = set(), []
    for valor in valores:
        if valor in vistos and valor not in repetidos:
            repetidos.append(valor)
        vistos.add(valor)
    return repetidos


def validar_integridad(archivos: dict[str, dict]) -> None:
    """Comprueba formato y referencias entre los archivos recibidos.

    Lanza ErrorDatos con un mensaje claro si falta algún campo, hay IDs repetidos
    o alguna referencia apunta a un registro que no existe.
    """
    try:
        _validar(archivos)
    except (KeyError, TypeError, AttributeError) as error:
        raise ErrorDatos(f"Estructura de datos incompleta o inválida: {error!r}.") from error


def _listas(nombre: str, contenido: dict, campos) -> None:
    for campo in campos:
        if not isinstance(contenido.get(campo), list):
            raise ErrorDatos(f"{nombre}: el campo {campo!r} debe ser una lista.")


def _validar_catalogo(nombre: str, contenido: dict, ids_docentes: set) -> tuple[set, set, set]:
    _listas(nombre, contenido, _CATALOGO)
    codigos_asignatura = {_clave(a["codigo"]) for a in contenido["asignaturas"]}
    if len(codigos_asignatura) != len(contenido["asignaturas"]):
        raise ErrorDatos(f"{nombre}: hay asignaturas con código repetido.")
    for asignatura in contenido["asignaturas"]:
        for id_docente in asignatura.get("docentes_candidatos", []):
            if id_docente not in ids_docentes:
                raise ErrorDatos(
                    f"{nombre}: la asignatura {asignatura['codigo']} referencia al docente {id_docente!r}, que no existe."
                )
    numeros_nivel = {n["numero"] for n in contenido["niveles"]}
    if len(numeros_nivel) != len(contenido["niveles"]):
        raise ErrorDatos(f"{nombre}: hay niveles con número repetido.")
    for nivel in contenido["niveles"]:
        for codigo in nivel["asignaturas"]:
            if _clave(codigo) not in codigos_asignatura:
                raise ErrorDatos(f"{nombre}: el nivel {nivel['numero']} referencia la asignatura {codigo!r}, que no existe.")
    codigos_aula = {_clave(a["codigo"]) for a in contenido["recursos"]}
    if len(codigos_aula) != len(contenido["recursos"]):
        raise ErrorDatos(f"{nombre}: hay aulas con código repetido.")
    return codigos_asignatura, numeros_nivel, codigos_aula


def _validar(archivos: dict[str, dict]) -> None:
    periodos = {n: c for n, c in archivos.items() if _es_periodo(n)}
    for nombre in (ADMINISTRATIVO, INHABILITADOS, *periodos):
        contenido = archivos.get(nombre)
        if not isinstance(contenido, dict):
            raise ErrorDatos(f"{nombre}: la raíz debe ser un objeto JSON.")
        if type(contenido.get("version")) is not int or contenido["version"] != VERSION:
            raise ErrorDatos(f"{nombre}: versión de datos no compatible ({contenido.get('version')!r}).")

    admin, inhabilitados = archivos[ADMINISTRATIVO], archivos[INHABILITADOS]
    _listas(ADMINISTRATIVO, admin, ("docentes", "estudiantes", "administradores"))
    _listas(INHABILITADOS, inhabilitados, ("periodos",))
    if not isinstance(admin.get("siguientes_ids"), dict) or set(admin["siguientes_ids"]) != set(_CONTADORES):
        raise ErrorDatos("administrativo.json: siguientes_ids requiere usuario, asignacion, horario y matricula.")

    ids_docentes = [d["id"] for d in admin["docentes"]]
    ids_estudiantes = {e["id"] for e in admin["estudiantes"]}
    ids_usuarios = ids_docentes + list(ids_estudiantes) + [a["id"] for a in admin["administradores"]]
    if _duplicados(ids_usuarios):
        raise ErrorDatos(f"administrativo.json: ID de usuario repetido: {_duplicados(ids_usuarios)[0]!r}.")
    ids_docentes = set(ids_docentes)

    if admin.get("plantilla") is not None:
        if not isinstance(admin["plantilla"], dict):
            raise ErrorDatos("administrativo.json: 'plantilla' debe ser un objeto.")
        _validar_catalogo("administrativo.json (plantilla)", admin["plantilla"], ids_docentes)

    codigos_periodo = [_clave(c["periodo"]["codigo"]) for c in periodos.values()]
    if _duplicados(codigos_periodo):
        raise ErrorDatos(f"Hay dos archivos para el periodo {_duplicados(codigos_periodo)[0]!r}.")
    claves_inhabilitados = [_clave(p["codigo"]) for p in inhabilitados["periodos"]]
    if _duplicados(claves_inhabilitados):
        raise ErrorDatos(f"inhabilitados.json: periodo repetido: {_duplicados(claves_inhabilitados)[0]!r}.")
    for clave in claves_inhabilitados:
        if clave not in codigos_periodo:
            raise ErrorDatos(f"El periodo inhabilitado {clave} no tiene archivo en {CARPETA_PERIODOS}/.")

    globales = {"asignacion": set(), "horario": set(), "matricula": set()}
    for nombre, contenido in periodos.items():
        _validar_periodo(nombre, contenido, ids_docentes, ids_estudiantes, globales)


def _unico(nombre: str, etiqueta: str, ids: list, globales: set) -> None:
    if _duplicados(ids):
        raise ErrorDatos(f"{nombre}: ID de {etiqueta} repetido: {_duplicados(ids)[0]!r}.")
    repetido = globales.intersection(ids)
    if repetido:
        raise ErrorDatos(f"{nombre}: el ID de {etiqueta} {sorted(repetido)[0]!r} ya se usa en otro periodo.")
    globales.update(ids)


def _validar_periodo(nombre: str, c: dict, ids_docentes: set, ids_estudiantes: set, globales: dict) -> None:
    _listas(nombre, c, ("paralelos", "asignaciones", "matriculas"))
    codigos_asignatura, numeros_nivel, codigos_aula = _validar_catalogo(nombre, c, ids_docentes)

    codigos_paralelo = [_clave(p["codigo"]) for p in c["paralelos"]]
    if _duplicados(codigos_paralelo):
        raise ErrorDatos(f"{nombre}: paralelo repetido: {_duplicados(codigos_paralelo)[0]!r}.")
    for paralelo in c["paralelos"]:
        if paralelo["nivel"] not in numeros_nivel:
            raise ErrorDatos(f"{nombre}: el paralelo {paralelo['codigo']} referencia el nivel {paralelo['nivel']!r}, que no existe.")

    _unico(nombre, "asignación", [a["id"] for a in c["asignaciones"]], globales["asignacion"])
    ids_horario = []
    for asignacion in c["asignaciones"]:
        if _clave(asignacion["paralelo"]) not in codigos_paralelo:
            raise ErrorDatos(f"{nombre}: la asignación {asignacion['id']} referencia el paralelo {asignacion['paralelo']!r}, que no existe.")
        if _clave(asignacion["asignatura"]) not in codigos_asignatura:
            raise ErrorDatos(f"{nombre}: la asignación {asignacion['id']} referencia la asignatura {asignacion['asignatura']!r}, que no existe.")
        if asignacion["docente"] not in ids_docentes:
            raise ErrorDatos(f"{nombre}: la asignación {asignacion['id']} referencia al docente {asignacion['docente']!r}, que no existe.")
        for horario in asignacion["horarios"]:
            ids_horario.append(horario["id"])
            if _clave(horario["aula"]) not in codigos_aula:
                raise ErrorDatos(f"{nombre}: el horario {horario['id']} referencia el aula {horario['aula']!r}, que no existe.")
    _unico(nombre, "horario", ids_horario, globales["horario"])

    _unico(nombre, "matrícula", [m["id"] for m in c["matriculas"]], globales["matricula"])
    for matricula in c["matriculas"]:
        if matricula["estudiante"] not in ids_estudiantes:
            raise ErrorDatos(f"{nombre}: la matrícula {matricula['id']} referencia un estudiante que no existe.")
        if matricula["paralelo"] is not None and _clave(matricula["paralelo"]) not in codigos_paralelo:
            raise ErrorDatos(f"{nombre}: la matrícula {matricula['id']} referencia un paralelo que no existe.")


# --------------------------------------------------------------------------- archivos
class ArchivosSCHOS:
    """Lee y escribe los archivos de una carpeta de datos de forma segura.

    Los nombres son rutas relativas a la carpeta ("administrativo.json",
    "periodos/2027-1.json").

    Escritura (todo o nada): cada archivo nuevo se prepara completo en un
    temporal con fsync; se conserva una copia .bak del anterior; y los
    reemplazos se hacen al final (administrativo.json el último). Si falla
    cualquiera, los archivos ya reemplazados vuelven a su contenido anterior.
    Los archivos sin cambios no se reescriben.
    """

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)

    def ruta(self, nombre: str) -> Path:
        return self.carpeta / nombre

    def existe(self, nombre: str) -> bool:
        return self.ruta(nombre).exists()

    def leer(self, nombre: str) -> dict:
        try:
            with self.ruta(nombre).open("r", encoding="utf-8") as archivo:
                return json.load(archivo)
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ErrorDatos(f"{nombre} no contiene JSON válido: {error}") from error

    def resumen_periodos(self) -> dict[str, dict]:
        """Periodos con archivo en periodos/: clave de código -> datos básicos y ruta."""
        resumen: dict[str, dict] = {}
        carpeta = self.ruta(CARPETA_PERIODOS)
        if not carpeta.is_dir():
            return resumen
        for archivo in sorted(carpeta.glob("*.json")):
            nombre = f"{CARPETA_PERIODOS}/{archivo.name}"
            contenido = self.leer(nombre)
            try:
                periodo = contenido["periodo"]
                clave = _clave(periodo["codigo"])
            except (KeyError, TypeError) as error:
                raise ErrorDatos(f"{nombre} no es un archivo de periodo válido.") from error
            if clave in resumen:
                raise ErrorDatos(f"{resumen[clave]['ruta']} y {nombre} corresponden al mismo periodo ({periodo['codigo']}).")
            resumen[clave] = {
                "ruta": nombre,
                "codigo": periodo["codigo"],
                "nombre": periodo.get("nombre", ""),
                "estado": periodo.get("estado"),
                "fecha_inicio": periodo.get("fecha_inicio", ""),
            }
        return resumen

    @staticmethod
    def _texto(datos: dict) -> bytes:
        return (json.dumps(datos, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    def _temporal(self, nombre: str, contenido: bytes) -> Path:
        destino = self.ruta(nombre)
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=destino.parent, prefix=f".{destino.name}.", suffix=".tmp", delete=False
        ) as archivo:
            temporal = Path(archivo.name)
            try:
                archivo.write(contenido)
                archivo.flush()
                os.fsync(archivo.fileno())
            except OSError:
                archivo.close()
                temporal.unlink(missing_ok=True)
                raise
        return temporal

    def escribir(self, archivos: dict[str, dict], respaldo: bool = True) -> list[str]:
        """Escribe los archivos recibidos que cambiaron. Devuelve los nombres reescritos."""
        nuevos = {nombre: self._texto(contenido) for nombre, contenido in archivos.items()}
        previos: dict[str, bytes | None] = {}
        for nombre in nuevos:
            ruta = self.ruta(nombre)
            previos[nombre] = ruta.read_bytes() if ruta.exists() else None
        # administrativo.json se reemplaza el último.
        cambiados = sorted((n for n in nuevos if previos[n] != nuevos[n]), key=lambda n: n == ADMINISTRATIVO)

        temporales: dict[str, Path] = {}
        respaldos: list[Path] = []
        reemplazados: list[str] = []
        try:
            for nombre in cambiados:
                self.ruta(nombre).parent.mkdir(parents=True, exist_ok=True)
                temporales[nombre] = self._temporal(nombre, nuevos[nombre])
            if respaldo:
                for nombre in cambiados:
                    if previos[nombre] is not None:
                        copia = self._temporal(nombre + ".bak", previos[nombre])
                        respaldos.append(copia)
                        os.replace(copia, self.ruta(nombre + ".bak"))
                        respaldos.remove(copia)
            for nombre in cambiados:
                os.replace(temporales[nombre], self.ruta(nombre))
                temporales.pop(nombre)
                reemplazados.append(nombre)
        except OSError:
            self._revertir(reemplazados, previos)
            raise
        finally:
            for temporal in list(temporales.values()) + respaldos:
                temporal.unlink(missing_ok=True)
        return cambiados

    def _revertir(self, reemplazados: list[str], previos: dict[str, bytes | None]) -> None:
        for nombre in reversed(reemplazados):
            ruta = self.ruta(nombre)
            try:
                if previos[nombre] is None:
                    ruta.unlink(missing_ok=True)
                else:
                    temporal = self._temporal(nombre, previos[nombre])
                    os.replace(temporal, ruta)
            except OSError:
                pass  # mejor esfuerzo: el original sigue en el respaldo .bak

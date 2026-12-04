"""Guardado y recuperación íntegra del estado de SCHOS en formato JSON."""

from __future__ import annotations

import json
import shutil
from datetime import date, datetime, time
from pathlib import Path

from aplicacion import SistemaSCHOS
from modelos.academico.asignatura import Asignatura
from modelos.academico.matricula import Matricula
from modelos.academico.nivel import Nivel
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.academico.periodo_inhabilitado import PeriodoInhabilitado
from modelos.aulas.auditorio import Auditorio
from modelos.aulas.aula_teorica import AulaTeorica
from modelos.aulas.laboratorio import Laboratorio
from modelos.aulas.sala_sustentacion import SalaSustentacion
from modelos.usuarios.administrador import Administrador
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from persistencia_dividida import (
    ADMINISTRATIVO,
    ARCHIVO_HEREDADO,
    ASIGNACIONES_HEREDADO,
    CARPETA_PERIODOS,
    HEREDADOS,
    INHABILITADOS,
    RECURSOS_HEREDADO,
    RESPALDO_MIGRACION,
    VERSION as _VERSION_ARCHIVOS,
    ArchivosSCHOS,
    ErrorDatos,
    archivo_periodo_activo,
    dividir_datos,
    unir_datos,
    unir_heredado,
    validar_integridad,
)
from servicios.gestor_horarios import GestorHorarios


_VERSION = 1  # versión del diccionario interno (formato de schos.json y de _serializar)
_ENTIDADES_ID = ("usuario", "asignacion", "horario", "matricula")
_CAMPOS_CONTADOR = frozenset(_ENTIDADES_ID)


def _clave(codigo) -> str:
    return str(codigo).strip().upper()


class AlmacenJSON:
    """Persiste el sistema y sus relaciones usando identificadores estables.

    Estructura dentro de la carpeta de `ruta` (ver persistencia_dividida):
    administrativo.json (docentes y estudiantes), inhabilitados.json y
    periodos/<periodo>.json (un archivo por periodo académico con sus niveles,
    paralelos, asignaturas, recursos, asignaciones, horarios y matrículas).

    `cargar(periodo)` carga los datos administrativos y únicamente el periodo
    seleccionado; `guardar` solo reescribe el archivo de ese periodo, por lo que
    los demás no se ven afectados. Al crear un periodo en un sistema cargado con
    este almacén, su archivo se genera automáticamente.

    `ruta` conserva el significado histórico: el archivo único `schos.json`.
    Los datos de versiones anteriores (schos.json o los cuatro archivos sin
    carpeta periodos/) se migran automáticamente al primer arranque.
    """

    def __init__(self, ruta="datos/schos.json"):
        ruta = Path(ruta)
        if ruta.is_dir():
            ruta = ruta / ARCHIVO_HEREDADO
        self.ruta = ruta                      # archivo heredado (origen de la migración)
        self.archivos = ArchivosSCHOS(ruta.parent)

    @property
    def carpeta(self) -> Path:
        return self.archivos.carpeta

    # ---- consulta de periodos --------------------------------------------
    def periodos_disponibles(self) -> list[dict]:
        """Periodos con archivo propio, del más antiguo al más reciente."""
        inhabilitados = self._claves_inhabilitados()
        resumen = sorted(self.archivos.resumen_periodos().items(), key=lambda par: (par[1]["fecha_inicio"], par[0]))
        return [
            {
                "codigo": datos["codigo"],
                "nombre": datos["nombre"],
                "estado": datos["estado"],
                "inhabilitado": clave in inhabilitados,
            }
            for clave, datos in resumen
        ]

    def _claves_inhabilitados(self) -> set[str]:
        if not self.archivos.existe(INHABILITADOS):
            return set()
        try:
            return {_clave(p["codigo"]) for p in self.archivos.leer(INHABILITADOS)["periodos"]}
        except (KeyError, TypeError) as error:
            raise ValueError(f"{INHABILITADOS} tiene un formato inválido: {error!r}.") from error

    # ---- inhabilitar / habilitar periodos ---------------------------------
    def inhabilitar_periodo(self, codigo, motivo: str = "") -> None:
        """Registra un periodo con archivo propio como inhabilitado.

        Solo modifica inhabilitados.json: el archivo del periodo no se toca, de
        modo que conserva paralelos, asignaciones, horarios y matrículas. Los
        datos del periodo activo deben haberse guardado antes.
        """
        clave = _clave(codigo)
        resumen = self.archivos.resumen_periodos()
        if clave not in resumen:
            raise ValueError(f"No existe el periodo {codigo!r}.")
        if clave in self._claves_inhabilitados():
            raise ValueError(f"El periodo {codigo!r} ya está inhabilitado.")
        periodo = self.archivos.leer(resumen[clave]["ruta"])["periodo"]
        contenido = self.archivos.leer(INHABILITADOS)
        contenido["periodos"].append({
            "codigo": periodo["codigo"],
            "nombre": periodo["nombre"],
            "fecha_inicio": periodo["fecha_inicio"],
            "fecha_fin": periodo["fecha_fin"],
            "estado_previo": periodo["estado"],
            "motivo": (motivo or "").strip(),
        })
        self.archivos.escribir({INHABILITADOS: contenido})

    def habilitar_periodo(self, codigo) -> None:
        """Quita un periodo de inhabilitados.json para que vuelva a poder seleccionarse.

        El archivo del periodo no cambia y recupera el estado que tenía antes de
        inhabilitarse.
        """
        clave = _clave(codigo)
        contenido = self.archivos.leer(INHABILITADOS)
        restantes = [p for p in contenido["periodos"] if _clave(p["codigo"]) != clave]
        if len(restantes) == len(contenido["periodos"]):
            raise ValueError(f"El periodo {codigo!r} no está inhabilitado.")
        contenido["periodos"] = restantes
        self.archivos.escribir({INHABILITADOS: contenido})

    # ---- guardar ---------------------------------------------------------
    def guardar(self, sistema: SistemaSCHOS) -> None:
        """Guarda administrativo, inhabilitados y el archivo del periodo activo, todo o nada."""
        if not isinstance(sistema, SistemaSCHOS):
            raise ValueError("Solo se puede guardar un SistemaSCHOS.")

        datos = self._serializar(sistema)
        rutas = {clave: v["ruta"] for clave, v in self.archivos.resumen_periodos().items()}
        existentes = {}
        for inhabilitado in datos["inhabilitados"]:
            ruta = rutas.get(_clave(inhabilitado["codigo"]))
            if ruta is not None:
                existentes[ruta] = self.archivos.leer(ruta)

        archivos = dividir_datos(datos, rutas, existentes)
        validar_integridad(archivos)          # nunca se escribe un conjunto con referencias rotas
        self.archivos.escribir(archivos)

    def _al_establecer_periodo(self, sistema: SistemaSCHOS, periodo) -> None:
        """Genera el archivo JSON del periodo recién creado (y guarda lo pendiente)."""
        if _clave(periodo.codigo) in self.archivos.resumen_periodos():
            raise ValueError(f"Ya existe un archivo de datos para el periodo {periodo.codigo}.")
        try:
            self.guardar(sistema)
        except OSError as error:
            raise ValueError(f"No se pudo crear el archivo del periodo {periodo.codigo}: {error}") from error

    # ---- cargar ----------------------------------------------------------
    def cargar(self, periodo=None) -> SistemaSCHOS:
        """Carga los datos administrativos y únicamente el periodo seleccionado.

        `periodo` es el código (o nombre) de un periodo no inhabilitado. Sin
        indicarlo se carga el más reciente que no esté inhabilitado. Si hay
        datos de una versión anterior se migran antes. Sin ningún dato inicia
        un sistema vacío.
        """
        formato = self._formato()
        if formato == "heredado":
            self._migrar(heredado=True)
        elif formato == "unico":
            self._migrar(heredado=False)
        elif formato == "vacio":
            return self._enlazar(SistemaSCHOS())
        return self._enlazar(self._cargar_periodos(periodo))

    def _enlazar(self, sistema: SistemaSCHOS) -> SistemaSCHOS:
        sistema.al_establecer_periodo = self._al_establecer_periodo
        return sistema

    def _formato(self) -> str:
        """nuevo | heredado | unico | vacio; falla si los datos están incompletos."""
        archivos = self.archivos
        if archivos.existe(ADMINISTRATIVO):
            try:
                version = archivos.leer(ADMINISTRATIVO).get("version")
            except (ErrorDatos, AttributeError) as error:
                raise ValueError(f"No se pudieron recuperar los datos de SCHOS: {error}") from error
            if version == _VERSION_ARCHIVOS:
                if not archivos.existe(INHABILITADOS):
                    raise ValueError(f"Los datos de SCHOS están incompletos: falta {INHABILITADOS} en {self.carpeta}.")
                return "nuevo"
            faltan = [n for n in HEREDADOS if not archivos.existe(n)]
            if faltan:
                raise ValueError(
                    f"Los datos de SCHOS están incompletos: faltan {', '.join(faltan)} en {self.carpeta}. "
                    "Restaura los archivos antes de iniciar."
                )
            return "heredado"
        if any(archivos.existe(n) for n in HEREDADOS) or archivos.resumen_periodos():
            raise ValueError(
                f"Los datos de SCHOS están incompletos: falta {ADMINISTRATIVO} en {self.carpeta}. "
                "Restaura los archivos antes de iniciar."
            )
        return "unico" if self.ruta.exists() else "vacio"

    def _elegir_periodo(self, solicitado, resumen: dict, inhabilitados: set):
        """Clave del periodo a cargar, o None si no hay ninguno disponible."""
        if solicitado is not None:
            clave = _clave(solicitado)
            if clave not in resumen:
                por_nombre = [k for k, v in resumen.items() if _clave(v["nombre"]) == clave]
                if len(por_nombre) != 1:
                    raise ValueError(f"No existe el periodo {solicitado!r}.")
                clave = por_nombre[0]
            if clave in inhabilitados:
                raise ValueError(f"El periodo {solicitado!r} está inhabilitado y no puede seleccionarse.")
            return clave
        disponibles = [k for k in resumen if k not in inhabilitados]
        if not disponibles:
            return None
        return max(disponibles, key=lambda k: (resumen[k]["fecha_inicio"], k))

    def _cargar_periodos(self, solicitado=None) -> SistemaSCHOS:
        archivos = self.archivos
        try:
            contenido = {ADMINISTRATIVO: archivos.leer(ADMINISTRATIVO), INHABILITADOS: archivos.leer(INHABILITADOS)}
            resumen = archivos.resumen_periodos()
            inhabilitados = {_clave(p["codigo"]) for p in contenido[INHABILITADOS]["periodos"]}
            activo = self._elegir_periodo(solicitado, resumen, inhabilitados)
            for clave in inhabilitados | ({activo} if activo else set()):
                if clave in resumen:
                    contenido[resumen[clave]["ruta"]] = archivos.leer(resumen[clave]["ruta"])
            validar_integridad(contenido)
            datos = unir_datos(contenido, resumen[activo]["codigo"] if activo else None)
            self._validar_formato(datos)
            return self._reconstruir(datos)
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"No se pudieron recuperar los datos de SCHOS: {error}") from error

    # ---- migración -------------------------------------------------------
    def _migrar(self, heredado: bool) -> None:
        """Reparte los datos anteriores en la estructura por periodos.

        Antes de escribir se valida todo: los datos deben cargar completos, el
        reparto debe pasar la validación de integridad y volver a unirlo debe
        reproducir exactamente el mismo sistema. Los archivos que se van a
        reemplazar se copian a respaldo_migracion/ (y se comprueba la copia).
        Tras escribir se vuelven a leer los archivos nuevos y solo si coinciden
        con el original se retiran los archivos de la versión anterior que ya
        no se usan; si algo falla se restaura el estado inicial.
        """
        try:
            if heredado:
                datos = unir_heredado({n: self.archivos.leer(n) for n in HEREDADOS})
            else:
                with self.ruta.open("r", encoding="utf-8") as archivo:
                    datos = json.load(archivo)
        except (ErrorDatos, json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError) as error:
            raise ValueError(f"Migración cancelada: los datos originales no son válidos: {error}") from error

        try:
            self._validar_formato(datos)
            sistema = self._reconstruir(datos)
            archivos = dividir_datos(datos)
            validar_integridad(archivos)
            codigo = datos["periodo"]["codigo"] if datos["periodo"] else None
            comprobado = self._reconstruir(unir_datos(archivos, codigo))
            if self._canonico(self._serializar(comprobado)) != self._canonico(self._serializar(sistema)):
                raise ValueError("el reparto no reproduce los datos originales")
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise ValueError(f"Migración cancelada, no se modificó ningún archivo: {error}") from error

        originales = [n for n in HEREDADOS if self.archivos.existe(n)] if heredado else []
        respaldos = self._respaldar(originales)
        try:
            self.archivos.escribir(archivos, respaldo=False)
        except OSError as error:
            raise ValueError(f"Migración cancelada, no se pudieron escribir los archivos nuevos: {error}") from error

        try:
            releido = self._cargar_periodos(None)
            if self._canonico(self._serializar(releido)) != self._canonico(self._serializar(sistema)):
                raise ValueError("los archivos nuevos no reproducen los datos originales")
        except ValueError as error:
            self._deshacer_migracion(originales, respaldos, [n for n in archivos if n.startswith(CARPETA_PERIODOS + "/")])
            raise ValueError(f"Migración cancelada, se restauraron los datos originales: {error}") from error

        # Migración confirmada: los archivos de la versión anterior que ya no se usan
        # quedan solo en respaldo_migracion/.
        for nombre in (RECURSOS_HEREDADO, ASIGNACIONES_HEREDADO):
            if nombre in originales:
                self.archivos.ruta(nombre).unlink(missing_ok=True)

    def _respaldar(self, nombres: list[str]) -> dict[str, Path]:
        carpeta = self.archivos.ruta(RESPALDO_MIGRACION)
        copias: dict[str, Path] = {}
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            for nombre in nombres:
                origen = self.archivos.ruta(nombre)
                destino = carpeta / nombre
                if destino.exists() and destino.read_bytes() != origen.read_bytes():
                    destino = carpeta / f"{Path(nombre).stem}.{datetime.now():%Y%m%d%H%M%S}{Path(nombre).suffix}"
                if not destino.exists():
                    shutil.copy2(origen, destino)
                if destino.read_bytes() != origen.read_bytes():
                    raise OSError(f"la copia de {nombre} no coincide con el original")
                copias[nombre] = destino
        except OSError as error:
            raise ValueError(f"Migración cancelada, no se pudo respaldar {RESPALDO_MIGRACION}: {error}") from error
        return copias

    def _deshacer_migracion(self, originales: list[str], respaldos: dict[str, Path], nuevos: list[str]) -> None:
        for nombre in nuevos:
            self.archivos.ruta(nombre).unlink(missing_ok=True)
        carpeta = self.archivos.ruta(CARPETA_PERIODOS)
        if carpeta.is_dir() and not any(carpeta.iterdir()):
            carpeta.rmdir()
        for nombre in originales:
            shutil.copy2(respaldos[nombre], self.archivos.ruta(nombre))

    @staticmethod
    def _canonico(datos: dict) -> dict:
        """Forma comparable: el orden de usuarios entre archivos no es significativo."""
        copia = dict(datos)
        copia["usuarios"] = sorted(datos["usuarios"], key=lambda u: u["id"])
        return copia

    @staticmethod
    def instantanea_periodo(sistema: SistemaSCHOS) -> tuple[dict, list]:
        """Datos serializados del periodo activo y sus matrículas (para inhabilitarlo)."""
        datos = AlmacenJSON._serializar(sistema)
        return datos["periodo"], datos["matriculas"]

    @staticmethod
    def _serializar(sistema: SistemaSCHOS) -> dict:
        aulas = []

        for aula in sistema.aulas.values():
            registro = {
                "tipo": aula.tipo(),
                "codigo": aula.codigo_aula,
                "capacidad": aula.capacidad,
                "piso": aula.piso,
                "tiene_proyector": aula.tiene_proyector,
            }

            if isinstance(aula, Laboratorio):
                registro["equipamiento"] = aula.equipamiento
            elif isinstance(aula, Auditorio):
                registro["tiene_sonido"] = aula.tiene_sonido
            elif isinstance(aula, SalaSustentacion):
                registro["tiene_grabacion"] = aula.tiene_grabacion

            aulas.append(registro)

        usuarios = []

        for usuario in sistema.usuarios.values():
            registro = {
                "id": usuario.id,
                "nombre": usuario.nombre,
                "correo": usuario.correo,
            }

            if isinstance(usuario, Docente):
                registro.update(
                    tipo="DOCENTE",
                    especialidad=usuario.especialidad,
                    max_horas_semanales=usuario.max_horas_semanales,
                    disponibilidades=[
                        {
                            "dia": disponibilidad.dia,
                            "hora_inicio": disponibilidad.hora_inicio.strftime(
                                "%H:%M"
                            ),
                            "hora_fin": disponibilidad.hora_fin.strftime(
                                "%H:%M"
                            ),
                        }
                        for disponibilidad in usuario.disponibilidades
                    ],
                )
            elif isinstance(usuario, Estudiante):
                registro.update(
                    tipo="ESTUDIANTE",
                    cedula=usuario.cedula,
                    carrera=usuario.carrera,
                )
            elif isinstance(usuario, Administrador):
                registro.update(
                    tipo="ADMINISTRADOR",
                    rol=usuario.rol,
                )
            else:
                raise ValueError(
                    f"Tipo de usuario no compatible: "
                    f"{type(usuario).__name__}."
                )

            usuarios.append(registro)

        asignaturas = [
            {
                "codigo": asignatura.codigo,
                "nombre": asignatura.nombre,
                "creditos": asignatura.creditos,
                "horas_teoricas": asignatura.horas_teoricas,
                "horas_practicas": asignatura.horas_practicas,
                "descripcion": asignatura.descripcion,
            }
            for asignatura in sistema.asignaturas.values()
        ]

        niveles = [
            {
                "numero": nivel.numero,
                "nombre": nivel.nombre,
                "asignaturas": [
                    asignatura.codigo
                    for asignatura in nivel.obtener_asignaturas()
                ],
            }
            for nivel in sistema.niveles.values()
        ]

        periodo = None

        if sistema.periodo is not None:
            periodo = {
                "codigo": sistema.periodo.codigo,
                "nombre": sistema.periodo.nombre,
                "fecha_inicio": sistema.periodo.fecha_inicio.isoformat(),
                "fecha_fin": sistema.periodo.fecha_fin.isoformat(),
                "estado": sistema.periodo.estado,
                "paralelos": [],
            }

            for paralelo in sistema.periodo.paralelos:
                paralelo_datos = {
                    "codigo": paralelo.codigo,
                    "jornada": paralelo.jornada,
                    "cupo_maximo": paralelo.cupo_maximo,
                    "nivel": paralelo.nivel.numero,
                    "asignaciones": [],
                }

                for asignacion in paralelo.asignaciones:
                    asignacion_datos = {
                        "id": asignacion.id_asignacion,
                        "docente": asignacion.docente.id,
                        "asignatura": asignacion.asignatura.codigo,
                        "horarios": [],
                    }

                    for horario in asignacion.horarios:
                        asignacion_datos["horarios"].append(
                            {
                                "id": horario.id_horario,
                                "dia": horario.dia,
                                "hora_inicio": horario.hora_inicio.strftime(
                                    "%H:%M"
                                ),
                                "hora_fin": horario.hora_fin.strftime(
                                    "%H:%M"
                                ),
                                "aula": horario.aula.codigo_aula.strip().upper(),
                                "tipo_sesion": horario.tipo_sesion,
                            }
                        )

                    paralelo_datos["asignaciones"].append(asignacion_datos)

                periodo["paralelos"].append(paralelo_datos)

        matriculas = []

        for usuario in sistema.usuarios.values():
            if not isinstance(usuario, Estudiante):
                continue

            for matricula in usuario.matriculas:
                matriculas.append(
                    {
                        "id": matricula.id_matricula,
                        "estudiante": usuario.id,
                        "fecha": matricula.fecha.isoformat(),
                        "estado": matricula.estado,
                        "paralelo": (
                            matricula.paralelo.codigo
                            if matricula.paralelo is not None
                            else None
                        ),
                    }
                )

        return {
            "version": _VERSION,
            "usuarios": usuarios,
            "aulas": aulas,
            "asignaturas": asignaturas,
            "niveles": niveles,
            "periodo": periodo,
            "matriculas": matriculas,
            "candidatos_docente": {
                codigo: list(ids)
                for codigo, ids in sistema.candidatos_docente.items()
            },
            "siguientes_ids": dict(sistema.siguientes_ids),
            "inhabilitados": [
                inhabilitado.a_diccionario()
                for inhabilitado in sistema.periodos_inhabilitados.values()
            ],
        }

    @staticmethod
    def _validar_formato(datos) -> None:
        if not isinstance(datos, dict):
            raise ValueError("La raíz del archivo debe ser un objeto JSON.")

        if type(datos.get("version")) is not int or datos["version"] != _VERSION:
            raise ValueError(
                f"Versión de datos no compatible: {datos.get('version')!r}."
            )

        for clave in (
            "usuarios",
            "aulas",
            "asignaturas",
            "niveles",
            "matriculas",
        ):
            if not isinstance(datos.get(clave), list):
                raise ValueError(f"El campo {clave!r} debe ser una lista.")

        if datos.get("periodo") is not None and not isinstance(
            datos["periodo"], dict
        ):
            raise ValueError("El campo 'periodo' debe ser un objeto o null.")

        matriz = datos.get("candidatos_docente", {})
        if not isinstance(matriz, dict):
            raise ValueError("El campo candidatos_docente debe ser un objeto JSON.")
        for codigo, ids in matriz.items():
            if not isinstance(codigo, str) or not codigo.strip():
                raise ValueError("Cada clave de candidatos_docente debe ser un código válido.")
            if not isinstance(ids, list) or any(type(identificador) is not int or identificador <= 0 for identificador in ids):
                raise ValueError(f"La lista de candidatos de {codigo!r} debe contener IDs positivos.")
            if len(ids) != len(set(ids)):
                raise ValueError(f"La lista de candidatos de {codigo!r} repite docentes.")

        contadores = datos.get("siguientes_ids")

        if (
            not isinstance(contadores, dict)
            or set(contadores) != _CAMPOS_CONTADOR
        ):
            raise ValueError(
                "Los contadores siguientes_ids no tienen las claves requeridas."
            )

        if any(
            type(valor) is not int or valor < 1
            for valor in contadores.values()
        ):
            raise ValueError("Los siguientes IDs deben ser enteros positivos.")

    @staticmethod
    def _reconstruir(datos) -> SistemaSCHOS:
        sistema = SistemaSCHOS()

        for registro in datos["aulas"]:
            tipo = registro["tipo"]
            comunes = (
                registro["codigo"],
                registro["capacidad"],
                registro["piso"],
                registro["tiene_proyector"],
            )

            if tipo == "TEORICA":
                aula = AulaTeorica(*comunes)
            elif tipo == "LABORATORIO":
                aula = Laboratorio(*comunes, registro["equipamiento"])
            elif tipo == "AUDITORIO":
                aula = Auditorio(*comunes, registro["tiene_sonido"])
            elif tipo == "SUSTENTACION":
                aula = SalaSustentacion(
                    *comunes,
                    registro["tiene_grabacion"],
                )
            else:
                raise ValueError(f"Tipo de aula desconocido: {tipo!r}.")

            sistema.registrar_aula(aula)

        for registro in datos["usuarios"]:
            tipo = registro["tipo"]
            comunes = (
                registro["id"],
                registro["nombre"],
                registro["correo"],
            )

            if tipo == "DOCENTE":
                usuario = Docente(
                    *comunes,
                    registro["especialidad"],
                    registro["max_horas_semanales"],
                )

                for disponibilidad in registro["disponibilidades"]:
                    usuario.agregar_disponibilidad(
                        disponibilidad["dia"],
                        time.fromisoformat(disponibilidad["hora_inicio"]),
                        time.fromisoformat(disponibilidad["hora_fin"]),
                    )

            elif tipo == "ESTUDIANTE":
                usuario = Estudiante(
                    *comunes,
                    registro["cedula"],
                    registro["carrera"],
                )

            elif tipo == "ADMINISTRADOR":
                usuario = Administrador(
                    *comunes,
                    registro["rol"],
                )

            else:
                raise ValueError(f"Tipo de usuario desconocido: {tipo!r}.")

            sistema.registrar_usuario(usuario)

        for registro in datos["asignaturas"]:
            sistema.registrar_asignatura(
                Asignatura(
                    registro["codigo"],
                    registro["nombre"],
                    registro["creditos"],
                    registro["horas_teoricas"],
                    registro["horas_practicas"],
                    registro["descripcion"],
                )
            )

        for registro in datos["niveles"]:
            nivel = Nivel(registro["numero"], registro["nombre"])
            sistema.registrar_nivel(nivel)

            for codigo in registro["asignaturas"]:
                try:
                    nivel.agregar_asignatura(sistema.asignaturas[codigo])
                except KeyError as error:
                    raise ValueError(
                        f"Asignatura referenciada no existe: {codigo!r}."
                    ) from error

        for codigo, ids in datos.get("candidatos_docente", {}).items():
            sistema.establecer_candidatos_docente(codigo, ids)

        matriculas = datos["matriculas"]
        periodo_datos = datos["periodo"]

        if periodo_datos is None:
            if matriculas:
                raise ValueError(
                    "Hay matrículas guardadas sin periodo académico."
                )

        else:
            periodo = PeriodoAcademico(
                periodo_datos["codigo"],
                periodo_datos["nombre"],
                date.fromisoformat(periodo_datos["fecha_inicio"]),
                date.fromisoformat(periodo_datos["fecha_fin"]),
            )
            sistema.establecer_periodo(periodo)

            estado_guardado = periodo_datos["estado"]

            if estado_guardado not in (
                PeriodoAcademico.PLANIFICADO,
                PeriodoAcademico.ABIERTO,
                PeriodoAcademico.CERRADO,
            ):
                raise ValueError(
                    f"Estado de periodo desconocido: {estado_guardado!r}."
                )

            if estado_guardado in (
                PeriodoAcademico.ABIERTO,
                PeriodoAcademico.CERRADO,
            ):
                periodo.abrir_periodo()

            niveles_por_numero = sistema.niveles

            for registro in periodo_datos["paralelos"]:
                try:
                    nivel = niveles_por_numero[registro["nivel"]]
                except KeyError as error:
                    raise ValueError(
                        f"Nivel referenciado no existe: "
                        f"{registro['nivel']!r}."
                    ) from error

                paralelo = Paralelo(
                    registro["codigo"],
                    registro["jornada"],
                    registro["cupo_maximo"],
                    nivel,
                    periodo,
                )
                periodo.agregar_paralelo(paralelo)

            gestores = GestorHorarios(periodo, sistema.aulas)
            paralelos = {
                paralelo.codigo: paralelo
                for paralelo in periodo.paralelos
            }

            for registro_paralelo in periodo_datos["paralelos"]:
                paralelo = paralelos[
                    registro_paralelo["codigo"].strip().upper()
                ]

                for registro_asignacion in registro_paralelo["asignaciones"]:
                    try:
                        docente = sistema.usuarios[
                            registro_asignacion["docente"]
                        ]
                        asignatura = sistema.asignaturas[
                            registro_asignacion["asignatura"]
                        ]
                    except KeyError as error:
                        raise ValueError(
                            f"Referencia de asignación inexistente: {error}."
                        ) from error

                    if not isinstance(docente, Docente):
                        raise ValueError(
                            "Una asignación debe referenciar un docente."
                        )

                    asignacion = gestores.crear_asignacion(
                        registro_asignacion["id"],
                        docente,
                        asignatura,
                        paralelo,
                    )

                    for registro_horario in registro_asignacion["horarios"]:
                        try:
                            aula = sistema.aulas[
                                registro_horario["aula"].strip().upper()
                            ]
                        except KeyError as error:
                            raise ValueError(
                                "Aula referenciada no existe: "
                                f"{registro_horario['aula']!r}."
                            ) from error

                        gestores.crear_horario(
                            registro_horario["id"],
                            asignacion,
                            registro_horario["dia"],
                            time.fromisoformat(
                                registro_horario["hora_inicio"]
                            ),
                            time.fromisoformat(
                                registro_horario["hora_fin"]
                            ),
                            aula,
                            registro_horario["tipo_sesion"],
                        )

            estudiantes = {
                usuario.id: usuario
                for usuario in sistema.usuarios.values()
                if isinstance(usuario, Estudiante)
            }
            ids_matriculas = set()

            for registro in sorted(
                matriculas,
                key=lambda item: item["id"],
            ):
                id_matricula = registro["id"]

                if id_matricula in ids_matriculas:
                    raise ValueError(
                        f"ID de matrícula duplicado: {id_matricula!r}."
                    )
                ids_matriculas.add(id_matricula)

                try:
                    estudiante = estudiantes[registro["estudiante"]]
                except KeyError as error:
                    raise ValueError(
                        "El estudiante de la matrícula no existe: "
                        f"{registro['estudiante']!r}."
                    ) from error

                estado = registro["estado"]
                codigo_paralelo = registro["paralelo"]
                paralelo = None

                if codigo_paralelo is not None:
                    try:
                        paralelo = paralelos[codigo_paralelo.strip().upper()]
                    except KeyError as error:
                        raise ValueError(
                            "El paralelo de la matrícula no existe: "
                            f"{codigo_paralelo!r}."
                        ) from error

                if estado == "CANCELADA":
                    matricula = Matricula(
                        id_matricula,
                        estudiante,
                        periodo,
                    )
                    matricula.paralelo = paralelo
                    matricula.estado = estado
                    estudiante._matriculas.append(matricula)

                elif estado in ("PENDIENTE", "CONFIRMADA"):
                    matricula = estudiante.solicitar_matricula(
                        periodo,
                        id_matricula,
                    )

                    if paralelo is not None:
                        matricula.agregar_paralelo(paralelo)
                    elif estado == "CONFIRMADA":
                        raise ValueError(
                            "Una matrícula confirmada debe tener un paralelo."
                        )

                    if estado == "CONFIRMADA":
                        matricula.confirmar()

                else:
                    raise ValueError(
                        f"Estado de matrícula desconocido: {estado!r}."
                    )

                matricula.fecha = date.fromisoformat(registro["fecha"])

            periodo.estado = estado_guardado

        for registro in datos.get("inhabilitados", []):
            sistema.registrar_periodo_inhabilitado(
                PeriodoInhabilitado.desde_diccionario(registro)
            )

        sistema.siguientes_ids = AlmacenJSON._contadores_seguros(
            datos["siguientes_ids"],
            sistema,
        )
        return sistema

    @staticmethod
    def _contadores_seguros(guardados: dict, sistema: SistemaSCHOS) -> dict:
        maximos = {clave: 0 for clave in _ENTIDADES_ID}

        if sistema.usuarios:
            maximos["usuario"] = max(sistema.usuarios)

        if sistema.periodo is not None:
            for paralelo in sistema.periodo.paralelos:
                for asignacion in paralelo.asignaciones:
                    maximos["asignacion"] = max(
                        maximos["asignacion"],
                        asignacion.id_asignacion,
                    )

                    for horario in asignacion.horarios:
                        maximos["horario"] = max(
                            maximos["horario"],
                            horario.id_horario,
                        )

        # Los IDs de periodos inhabilitados siguen reservados: no se reutilizan.
        for inhabilitado in sistema.periodos_inhabilitados.values():
            for paralelo in inhabilitado.paralelos:
                for asignacion in paralelo.get("asignaciones", []):
                    maximos["asignacion"] = max(maximos["asignacion"], asignacion["id"])
                    for horario in asignacion.get("horarios", []):
                        maximos["horario"] = max(maximos["horario"], horario["id"])
            for matricula in inhabilitado.matriculas:
                maximos["matricula"] = max(maximos["matricula"], matricula["id"])

        for usuario in sistema.usuarios.values():
            if isinstance(usuario, Estudiante):
                for matricula in usuario.matriculas:
                    maximos["matricula"] = max(
                        maximos["matricula"],
                        matricula.id_matricula,
                    )

        return {
            clave: max(guardados[clave], maximos[clave] + 1)
            for clave in _ENTIDADES_ID
        }
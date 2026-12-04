"""Registro de un periodo académico inhabilitado.

Un periodo inhabilitado deja de ser el activo, pero conserva sus paralelos,
asignaciones, horarios y matrículas (con los mismos IDs) tal como estaban
serializados, para que nada se pierda ni se reutilicen sus identificadores.
"""

from datetime import date, datetime

from .validaciones import texto_no_vacio


class PeriodoInhabilitado:
    def __init__(self, codigo, nombre, fecha_inicio, fecha_fin, estado_previo,
                 motivo="", paralelos=None, matriculas=None):
        texto_no_vacio(codigo, "El código")
        texto_no_vacio(nombre, "El nombre")
        texto_no_vacio(estado_previo, "El estado previo")
        for fecha in (fecha_inicio, fecha_fin):
            if not isinstance(fecha, date) or isinstance(fecha, datetime):
                raise ValueError("Las fechas deben ser objetos date")
        if fecha_inicio > fecha_fin:
            raise ValueError("La fecha de inicio no puede ser posterior a la fecha fin")
        self.codigo = codigo.strip()
        self.nombre = nombre.strip()
        self.fecha_inicio = fecha_inicio
        self.fecha_fin = fecha_fin
        self.estado_previo = estado_previo.strip()
        self.motivo = (motivo or "").strip()
        # Datos ya serializados (diccionarios); se conservan sin interpretarlos.
        self.paralelos = list(paralelos or [])
        self.matriculas = list(matriculas or [])

    @property
    def clave(self):
        return self.codigo.strip().upper()

    @classmethod
    def desde_periodo(cls, periodo, motivo="", paralelos=None, matriculas=None):
        """Crea el registro a partir de un PeriodoAcademico."""
        return cls(
            periodo.codigo, periodo.nombre, periodo.fecha_inicio, periodo.fecha_fin,
            periodo.estado, motivo, paralelos, matriculas,
        )

    def a_diccionario(self):
        return {
            "codigo": self.codigo,
            "nombre": self.nombre,
            "fecha_inicio": self.fecha_inicio.isoformat(),
            "fecha_fin": self.fecha_fin.isoformat(),
            "estado_previo": self.estado_previo,
            "motivo": self.motivo,
            "paralelos": list(self.paralelos),
            "matriculas": list(self.matriculas),
        }

    @classmethod
    def desde_diccionario(cls, datos):
        if not isinstance(datos, dict):
            raise ValueError("El periodo inhabilitado debe ser un objeto JSON.")
        return cls(
            datos["codigo"],
            datos["nombre"],
            date.fromisoformat(datos["fecha_inicio"]),
            date.fromisoformat(datos["fecha_fin"]),
            datos["estado_previo"],
            datos.get("motivo", ""),
            datos.get("paralelos", []),
            datos.get("matriculas", []),
        )
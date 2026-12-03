"""Modelo de una asignatura."""

from configuracion import TIPOS_SESION
from modelos.aulas.equipos import normalizar_equipos
from .validaciones import entero, texto_no_vacio


class Asignatura:
    def __init__(self, codigo, nombre, creditos, horas_teoricas,
                 horas_practicas, descripcion="", equipos_requeridos=None):
        self._validar(codigo, nombre, creditos, horas_teoricas,
                      horas_practicas, descripcion)
        self._equipos_requeridos = self._normalizar_equipos(equipos_requeridos)
        self.codigo = codigo.strip().upper()
        self.nombre = nombre.strip()
        self.creditos = creditos
        self.horas_teoricas = horas_teoricas
        self.horas_practicas = horas_practicas
        self.descripcion = descripcion

    @staticmethod
    def _validar(codigo, nombre, creditos, horas_teoricas,
                 horas_practicas, descripcion):
        texto_no_vacio(codigo, "El código")
        texto_no_vacio(nombre, "El nombre")
        entero(creditos, "Los créditos", 1)
        entero(horas_teoricas, "Las horas teóricas", 0)
        entero(horas_practicas, "Las horas prácticas", 0)
        if horas_teoricas + horas_practicas <= 0:
            raise ValueError("La suma de horas debe ser mayor que cero")
        if not isinstance(descripcion, str):
            raise ValueError("La descripción debe ser texto")

    @staticmethod
    def _normalizar_equipos(equipos_requeridos):
        """{'TEORIA': ['Proyector'], 'PRACTICA': ['PC']} -> dict normalizado."""
        if equipos_requeridos is None:
            return {}
        if not isinstance(equipos_requeridos, dict):
            raise ValueError("Los equipos requeridos deben indicarse por tipo de sesión")
        normalizado = {}
        for tipo, equipos in equipos_requeridos.items():
            tipo_normal = str(tipo).strip().upper()
            if tipo_normal not in TIPOS_SESION:
                raise ValueError(f"Tipo de sesión inválido '{tipo}' en los equipos requeridos")
            normalizado[tipo_normal] = normalizar_equipos(equipos)
        return normalizado

    def equipos_para(self, tipo_sesion):
        """Equipos que exige este tipo de sesión (tupla vacía si no exige ninguno)."""
        return self._equipos_requeridos.get(str(tipo_sesion).strip().upper(), ())

    def obtener_creditos(self):
        return self.creditos

    @property
    def demanda_semanal(self):
        """Horas semanales requeridas, separadas por tipo de sesión."""
        return {
            "TEORIA": self.horas_teoricas,
            "PRACTICA": self.horas_practicas,
        }

    def horas_requeridas(self, tipo_sesion):
        """Devuelve las horas semanales requeridas para un tipo de sesión."""
        if not isinstance(tipo_sesion, str):
            raise ValueError("El tipo de sesión debe ser texto")

        tipo_normalizado = tipo_sesion.strip().upper()
        if tipo_normalizado not in TIPOS_SESION:
            opciones = ", ".join(TIPOS_SESION)
            raise ValueError(f"El tipo de sesión debe ser uno de: {opciones}")
        return self.demanda_semanal[tipo_normalizado]

    def actualizar_datos(self, nombre, creditos, horas_teoricas,
                         horas_practicas, descripcion):
        self._validar(self.codigo, nombre, creditos, horas_teoricas,
                      horas_practicas, descripcion)
        self.nombre = nombre.strip()
        self.creditos = creditos
        self.horas_teoricas = horas_teoricas
        self.horas_practicas = horas_practicas
        self.descripcion = descripcion

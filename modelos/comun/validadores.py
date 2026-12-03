"""
Validadores reutilizables.

- Polimorfismo con clase abstracta: `Validador` define el contrato; cada subclase decide QUÉ es válido.
- Template Method: `validar()` fija los pasos (comprobar -> limpiar) y las subclases rellenan los huecos.
- SRP / DRY: antes cada clase repetía sus `isinstance(...)`; ahora la regla vive en un solo lugar.
- OCP: una regla nueva es una subclase nueva; las clases de usuarios no se tocan.
"""
from abc import ABC, abstractmethod


class Validador(ABC):
    def __init__(self, mensaje: str):
        self._mensaje = mensaje

    def validar(self, valor):  # método plantilla
        if not self._es_valido(valor):
            raise ValueError(self._mensaje)
        return self._limpiar(valor)

    @abstractmethod
    def _es_valido(self, valor) -> bool: ...

    def _limpiar(self, valor):
        return valor


class EnteroPositivo(Validador):
    def _es_valido(self, valor):
        return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


class TextoNoVacio(Validador):
    def _es_valido(self, valor):
        return isinstance(valor, str) and valor.strip() != ""

    def _limpiar(self, valor):
        return valor.strip()


class CorreoBasico(TextoNoVacio):
    def _es_valido(self, valor):
        # SUPUESTO: la 3.ª condición de la captura estaba cortada; aquí se rechazan los espacios.
        return super()._es_valido(valor) and "@" in valor and " " not in valor.strip()


class CedulaDiezDigitos(TextoNoVacio):
    def _es_valido(self, valor):
        # Solo formato (como indica el comentario del código original). SUPUESTO: `.isdigit()`.
        return super()._es_valido(valor) and len(valor.strip()) == 10 and valor.strip().isdigit()
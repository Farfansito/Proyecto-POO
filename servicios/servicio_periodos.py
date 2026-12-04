"""Gestión de periodos académicos desde la interfaz: cambiar, inhabilitar y habilitar.

Cada operación guarda primero el sistema en memoria (todo o nada) y devuelve un
``SistemaSCHOS`` recargado desde disco, de modo que la interfaz solo tiene que
sustituir el sistema que usa:

    servicio = ServicioPeriodos(almacen)
    sistema = servicio.cambiar(sistema, "2027-2")
    sistema = servicio.inhabilitar(sistema, motivo="Duplicado")
    sistema = servicio.habilitar(sistema, "2027-2", activar=True)

Solo el archivo del periodo activo se reescribe; los demás periodos no se tocan.
"""
from __future__ import annotations


def _clave(codigo) -> str:
    return str(codigo).strip().upper()


class ServicioPeriodos:
    def __init__(self, almacen):
        self._almacen = almacen

    # ---- consulta --------------------------------------------------------
    def listar(self) -> list[dict]:
        """Todos los periodos con archivo, del más antiguo al más reciente."""
        return self._almacen.periodos_disponibles()

    def disponibles(self) -> list[dict]:
        """Periodos que se pueden seleccionar (no inhabilitados)."""
        return [p for p in self.listar() if not p["inhabilitado"]]

    def inhabilitados(self) -> list[dict]:
        return [p for p in self.listar() if p["inhabilitado"]]

    def mas_reciente(self) -> dict | None:
        """Periodo no inhabilitado más reciente (el que se carga al iniciar)."""
        disponibles = self.disponibles()
        return disponibles[-1] if disponibles else None

    # ---- operaciones -----------------------------------------------------
    def cambiar(self, sistema, codigo):
        """Guarda el periodo actual y carga el indicado."""
        destino = self._buscar(codigo)
        if destino["inhabilitado"]:
            raise ValueError(f"El periodo {destino['codigo']} está inhabilitado: habilítalo antes de seleccionarlo.")
        if sistema.periodo is not None and _clave(sistema.periodo.codigo) == _clave(destino["codigo"]):
            return sistema
        self._almacen.guardar(sistema)
        return self._almacen.cargar(destino["codigo"])

    def inhabilitar(self, sistema, motivo: str = ""):
        """Inhabilita el periodo activo y carga el más reciente que quede disponible."""
        if sistema.periodo is None:
            raise ValueError("No hay un periodo activo que inhabilitar.")
        codigo = sistema.periodo.codigo
        self._almacen.guardar(sistema)
        self._almacen.inhabilitar_periodo(codigo, motivo)
        return self._almacen.cargar()

    def habilitar(self, sistema, codigo, activar: bool = False):
        """Vuelve a habilitar un periodo inhabilitado.

        Con ``activar=True`` el periodo habilitado pasa a ser el activo; si no,
        se conserva el periodo que estaba activo.
        """
        destino = self._buscar(codigo)
        if not destino["inhabilitado"]:
            raise ValueError(f"El periodo {destino['codigo']} no está inhabilitado.")
        self._almacen.guardar(sistema)
        self._almacen.habilitar_periodo(destino["codigo"])
        if activar:
            return self._almacen.cargar(destino["codigo"])
        if sistema.periodo is None:
            return self._almacen.cargar()  # sin periodo activo: el más reciente disponible
        return self._almacen.cargar(sistema.periodo.codigo)

    def _buscar(self, codigo) -> dict:
        clave = _clave(codigo)
        for periodo in self.listar():
            if _clave(periodo["codigo"]) == clave:
                return periodo
        raise ValueError(f"No existe el periodo {codigo!r}.")

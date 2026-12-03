"""
Contratos (interfaces) del dominio.

- Polimorfismo con interfaces: `Protocol` describe QUÉ se necesita, no QUIÉN lo implementa.
- ISP: contratos pequeños, uno por rol.
- DIP: `Matricula` y `Administrador` dependen de estos contratos, no de las clases concretas
  `Paralelo` / `GeneradorHorarios`.
"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class ParaleloMatriculable(Protocol):
    periodo: object
    estudiantes: list

    def verificar_cupo(self) -> bool: ...
    def agregar_estudiante(self, estudiante) -> None: ...
    def quitar_estudiante(self, estudiante) -> None: ...


@runtime_checkable
class Generador(Protocol):
    def generar(self, periodo) -> object: ...
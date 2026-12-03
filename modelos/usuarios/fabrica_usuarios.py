"""
Patrón CREACIONAL Factory Method (con registro).

`crear("estudiante", id=1, ...)` devuelve el usuario del rol pedido (útil al cargar datos o desde la
interfaz). OCP: un rol nuevo se registra con `registrar_rol` sin modificar este archivo.
"""
from modelos.usuarios.administrador import Administrador
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from modelos.usuarios.usuario import Usuario

_ROLES: dict = {"ESTUDIANTE": Estudiante, "DOCENTE": Docente, "ADMINISTRADOR": Administrador}


def registrar_rol(nombre: str, clase) -> None:
    if not (isinstance(clase, type) and issubclass(clase, Usuario)):
        raise ValueError("El rol debe ser una subclase de Usuario.")
    _ROLES[nombre.strip().upper()] = clase


def crear_usuario(rol: str, **datos) -> Usuario:
    try:
        clase = _ROLES[str(rol).strip().upper()]
    except KeyError:
        raise ValueError(f"Rol desconocido: {rol!r}. Opciones: {sorted(_ROLES)}") from None
    return clase(**datos)
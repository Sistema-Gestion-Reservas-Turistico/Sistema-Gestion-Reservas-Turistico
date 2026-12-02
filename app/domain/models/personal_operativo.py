from dataclasses import dataclass
from typing import Any


MENSAJE_PERSONAL_REGISTRADO = "Personal operativo registrado exitosamente"
MENSAJE_ESTADO_PERSONAL = "Estado del personal operativo actualizado exitosamente"


@dataclass(frozen=True)
class RegistrarPersonalCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    documento: Any = None
    nombre: Any = None
    correo: Any = None
    telefono: Any = None
    rol: Any = None
    licencia_conduccion: Any = None


@dataclass(frozen=True)
class PersonalOperativoData:
    id_personal: int
    id_usuario: int
    nombre: str
    rol: str
    estado: str


@dataclass(frozen=True)
class PersonalOperativoResponse:
    mensaje: str
    data: PersonalOperativoData
    success: bool = True

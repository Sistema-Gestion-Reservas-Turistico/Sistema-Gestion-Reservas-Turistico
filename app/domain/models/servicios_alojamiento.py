"""Servicios (comodidades) del alojamiento con su ícono (HU-34).

El nombre de cada servicio vive en la categoría de parámetros
SERVICIO_ALOJAMIENTO. El ícono se configura aquí por código, porque los
valores de parámetros no tienen campo de ícono; un código sin ícono usa el
genérico ``check``.
"""

from dataclasses import dataclass, field


SERVICIO_ALOJAMIENTO = "SERVICIO_ALOJAMIENTO"
ICONO_GENERICO = "check"

ICONOS_SERVICIO = {
    "WIFI": "wifi",
    "PISCINA": "piscina",
    "DESAYUNO": "cafe",
    "PARQUEADERO": "parqueadero",
    "RESTAURANTE": "restaurante",
    "GIMNASIO": "gimnasio",
    "SPA": "spa",
    "AIRE_ACONDICIONADO": "aire",
}

MENSAJE_SERVICIOS = "Consulta de servicios exitosa"
MENSAJE_SIN_SERVICIOS = "El alojamiento no tiene servicios registrados"


def icono_de_servicio(codigo: str) -> str:
    return ICONOS_SERVICIO.get(codigo.upper(), ICONO_GENERICO)


def nombre_legible(codigo: str) -> str:
    """Nombre de respaldo si el código no está en parámetros: "AGUA_CALIENTE" -> "Agua caliente"."""
    return codigo.replace("_", " ").strip().capitalize()


@dataclass(frozen=True)
class ServicioAlojamientoItem:
    codigo: str
    nombre: str
    icono: str


@dataclass(frozen=True)
class ServiciosAlojamientoData:
    id_alojamiento: int
    total: int
    servicios: list[ServicioAlojamientoItem] = field(default_factory=list)


@dataclass(frozen=True)
class ServiciosAlojamientoResponse:
    mensaje: str
    data: ServiciosAlojamientoData
    success: bool

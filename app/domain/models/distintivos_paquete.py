"""Distintivos (temáticas) del paquete con su ícono (HU-54).

Un distintivo es un código activo de la categoría TIPO_TURISMO: la categoría
del paquete o un tipo de turismo de su destino. El nombre sale de
parámetros; el ícono se configura aquí por código porque los valores de
parámetros no tienen campo de ícono. Un código sin ícono usa ``etiqueta``.
"""

from dataclasses import dataclass, field


ICONO_GENERICO_DISTINTIVO = "etiqueta"

ICONOS_DISTINTIVO = {
    "AVENTURA": "montana",
    "ECOTURISMO": "hoja",
    "CULTURAL": "museo",
    "GASTRONOMICO": "cubiertos",
}

MENSAJE_DISTINTIVOS = "Consulta de distintivos exitosa"
MENSAJE_SIN_DISTINTIVOS = "El paquete no tiene distintivos asignados"


def icono_de_distintivo(codigo: str) -> str:
    return ICONOS_DISTINTIVO.get(codigo.upper(), ICONO_GENERICO_DISTINTIVO)


@dataclass(frozen=True)
class DistintivoItem:
    codigo: str
    nombre: str
    icono: str


@dataclass(frozen=True)
class DistintivosPaqueteData:
    id_paquete: int
    total: int
    distintivos: list[DistintivoItem] = field(default_factory=list)


@dataclass(frozen=True)
class DistintivosPaqueteResponse:
    mensaje: str
    data: DistintivosPaqueteData
    success: bool

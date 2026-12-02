"""Leyenda de tipos de parada con su ícono (HU-29).

El nombre de cada tipo sale de la categoría de parámetros TIPO_PARADA
(HU-02). El ícono se configura aquí por código porque los valores de
parámetros no tienen campo de ícono; un tipo sin ícono usa ``punto``.
"""

from dataclasses import dataclass, field


ICONO_GENERICO_PARADA = "punto"

ICONOS_TIPO_PARADA = {
    "ORIGEN": "bus",
    "INTERMEDIA": "parada",
    "ATRACTIVO": "camara",
    "DESTINO": "bandera",
}

MENSAJE_LEYENDA = "Consulta de leyenda de paradas exitosa"
MENSAJE_SIN_PARADAS = "La ruta no tiene paradas registradas"


def icono_de_tipo_parada(tipo_parada: str) -> str:
    return ICONOS_TIPO_PARADA.get(tipo_parada.upper(), ICONO_GENERICO_PARADA)


@dataclass(frozen=True)
class TipoParadaLeyenda:
    tipo_parada: str
    nombre: str
    icono: str


@dataclass(frozen=True)
class ParadaLeyenda:
    orden: int
    nombre: str
    tipo_parada: str
    icono: str


@dataclass(frozen=True)
class LeyendaRutaData:
    id_ruta: int
    leyenda: list[TipoParadaLeyenda] = field(default_factory=list)
    paradas: list[ParadaLeyenda] = field(default_factory=list)


@dataclass(frozen=True)
class LeyendaRutaResponse:
    mensaje: str
    data: LeyendaRutaData
    success: bool

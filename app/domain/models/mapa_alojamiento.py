from dataclasses import dataclass


MENSAJE_MAPA_ALOJAMIENTO = "Consulta de mapa del alojamiento exitosa"
MENSAJE_ALOJAMIENTO_SIN_COORDENADAS = "El alojamiento no tiene coordenadas registradas"


@dataclass(frozen=True)
class CoordenadasAlojamiento:
    latitud: float
    longitud: float


@dataclass(frozen=True)
class MapaAlojamientoData:
    id_alojamiento: int
    nombre: str
    coordenadas: CoordenadasAlojamiento | None
    url_mapa: str | None


@dataclass(frozen=True)
class MapaAlojamientoResponse:
    mensaje: str
    data: MapaAlojamientoData
    success: bool = True

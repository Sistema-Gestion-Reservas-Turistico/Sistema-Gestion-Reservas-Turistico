from dataclasses import dataclass

from app.domain.models.ficha_destino import CoordenadasDestinoItem


MENSAJE_MAPA_DESTINO = "Consulta de mapa del destino exitosa"
MENSAJE_SIN_COORDENADAS = "El destino no tiene coordenadas registradas"


@dataclass(frozen=True)
class MapaDestinoData:
    id_destino: int
    nombre: str
    coordenadas: CoordenadasDestinoItem | None
    url_mapa: str | None


@dataclass(frozen=True)
class MapaDestinoResponse:
    mensaje: str
    data: MapaDestinoData
    success: bool

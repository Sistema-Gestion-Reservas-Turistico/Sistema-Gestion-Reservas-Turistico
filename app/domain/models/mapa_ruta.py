from dataclasses import dataclass

from app.domain.entities.ruta_transporte import ParadaRuta


MENSAJE_CONSULTA_EXITOSA = "Consulta del mapa de la ruta exitosa"


@dataclass(frozen=True)
class TrazadoRuta:
    """Lo que devuelve el proveedor de mapas para una secuencia de puntos."""

    distancia_km: float
    duracion_estimada_min: int
    url_mapa: str


@dataclass(frozen=True)
class PuntoMapaRuta:
    orden: int
    nombre: str
    latitud: float
    longitud: float

    @classmethod
    def desde_parada(cls, parada: ParadaRuta) -> "PuntoMapaRuta":
        return cls(
            orden=parada.orden,
            nombre=parada.nombre,
            latitud=parada.latitud,
            longitud=parada.longitud,
        )


@dataclass(frozen=True)
class MapaRutaData:
    id_ruta: int
    nombre: str
    distancia_km: float
    duracion_estimada_min: int
    puntos: list[PuntoMapaRuta]
    url_mapa: str


@dataclass(frozen=True)
class MapaRutaResponse:
    mensaje: str
    data: MapaRutaData
    success: bool = True

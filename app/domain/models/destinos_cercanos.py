from dataclasses import dataclass, field


MENSAJE_DESTINOS_CERCANOS = "Consulta de destinos cercanos exitosa"
MENSAJE_SIN_DESTINOS_CERCANOS = "No existen destinos dentro del radio indicado"
RADIO_KM_POR_DEFECTO = 50.0
LIMITE_POR_DEFECTO = 10


@dataclass(frozen=True)
class ReferenciaData:
    latitud: float
    longitud: float


@dataclass(frozen=True)
class DestinoCercanoItem:
    id_destino: int
    nombre: str
    municipio: str
    distancia_km: float


@dataclass(frozen=True)
class DestinosCercanosData:
    referencia: ReferenciaData
    radio_km: float
    total: int
    destinos: list[DestinoCercanoItem] = field(default_factory=list)


@dataclass(frozen=True)
class DestinosCercanosResponse:
    mensaje: str
    data: DestinosCercanosData
    success: bool

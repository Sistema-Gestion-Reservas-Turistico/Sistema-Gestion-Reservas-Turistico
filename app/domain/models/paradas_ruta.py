from dataclasses import dataclass, field


MENSAJE_PARADAS = "Consulta de paradas exitosa"
MENSAJE_SIN_PARADAS = "La ruta no tiene paradas programadas"


@dataclass(frozen=True)
class ParadaItem:
    orden: int
    nombre: str
    tipo_parada: str  # el que definió NEW-03 (ORIGEN, ATRACTIVO, DESTINO...)
    hora_programada: str | None  # HH:MM; None si la parada no tiene hora


@dataclass(frozen=True)
class ParadasRutaData:
    id_ruta: int
    total: int
    paradas: list[ParadaItem] = field(default_factory=list)


@dataclass(frozen=True)
class ParadasRutaResponse:
    mensaje: str
    data: ParadasRutaData
    success: bool

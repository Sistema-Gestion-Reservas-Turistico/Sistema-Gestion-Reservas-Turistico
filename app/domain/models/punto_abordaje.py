from dataclasses import dataclass


MENSAJE_PUNTO_ABORDAJE = "Consulta del punto de abordaje exitosa"


@dataclass(frozen=True)
class PuntoAbordajeData:
    id_reserva: int
    nombre_punto: str
    latitud: float
    longitud: float
    fecha_abordaje: str  # YYYY-MM-DD: inicio del transporte del paquete
    hora_abordaje: str | None  # hora_programada de la parada
    url_mapa: str


@dataclass(frozen=True)
class PuntoAbordajeResponse:
    mensaje: str
    data: PuntoAbordajeData
    success: bool = True

from dataclasses import dataclass


MENSAJE_DISPONIBILIDAD_ACTUALIZADA = "Disponibilidad del ítem actualizada exitosamente"
MENSAJE_DISPONIBILIDAD_SIN_CAMBIOS = "El ítem ya tenía la disponibilidad solicitada; no se realizaron cambios"


@dataclass(frozen=True)
class DisponibilidadItemData:
    id_item: int
    nombre: str
    disponible: bool
    estado: str  # DISPONIBLE | PAUSADO
    motivo: str | None
    fecha_actualizacion: str  # ISO 8601 con zona de Colombia


@dataclass(frozen=True)
class DisponibilidadItemResponse:
    mensaje: str
    data: DisponibilidadItemData
    success: bool = True

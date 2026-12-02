from dataclasses import dataclass


MENSAJE_ESTADO_ACTUALIZADO = "Estado de la habitación actualizado exitosamente"
MENSAJE_ESTADO_SIN_CAMBIOS = "La habitación ya tenía el estado solicitado; no se realizaron cambios"


@dataclass(frozen=True)
class EstadoHabitacionData:
    id_habitacion: int
    numero: str
    estado_limpieza: str
    disponible_para_huespedes: bool
    fecha_actualizacion: str  # ISO 8601 con zona de Colombia


@dataclass(frozen=True)
class EstadoHabitacionResponse:
    mensaje: str
    data: EstadoHabitacionData
    success: bool = True

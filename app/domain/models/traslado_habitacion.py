from dataclasses import dataclass
from typing import Any


MENSAJE_HUESPED_TRASLADADO = "Huésped trasladado exitosamente"
MOTIVO_POR_DEFECTO = "Sin motivo indicado"


@dataclass(frozen=True)
class TrasladarHuespedCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_habitacion_destino: Any = None
    motivo: Any = None


@dataclass(frozen=True)
class TrasladoHabitacionData:
    id_huesped: int
    habitacion_anterior: str  # número de la habitación ("101")
    habitacion_nueva: str
    tipo_habitacion: str
    motivo: str
    fecha_traslado: str  # ISO 8601 con zona de Colombia


@dataclass(frozen=True)
class TrasladoHabitacionResponse:
    mensaje: str
    data: TrasladoHabitacionData
    success: bool = True

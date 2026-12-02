from dataclasses import dataclass
from typing import Any


MENSAJE_RESERVA_CREADA = "Reserva creada exitosamente. Cupo retenido mientras se completa el pago"


@dataclass(frozen=True)
class CrearReservaCreate:
    """Datos tal como llegan; el caso de uso los valida.

    ``pasajeros`` es una lista de dicts con documento, nombre y fecha_nacimiento.
    """

    id_paquete: Any = None
    num_viajeros: Any = None
    pasajeros: Any = None


@dataclass(frozen=True)
class ReservaCreadaData:
    id_reserva: int
    id_paquete: int
    nombre_paquete: str
    num_viajeros: int
    fecha_inicio: str  # YYYY-MM-DD
    fecha_fin: str
    estado: str
    cupo_retenido_hasta: str  # ISO 8601 con zona de Colombia


@dataclass(frozen=True)
class ReservaCreadaResponse:
    mensaje: str
    data: ReservaCreadaData
    success: bool = True

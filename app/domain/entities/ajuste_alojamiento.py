from dataclasses import dataclass
from datetime import datetime


TIPO_CAMBIO = "CAMBIO"
TIPO_TRASLADO = "TRASLADO"
TIPO_CANCELACION = "CANCELACION"
TIPOS_AJUSTE = (TIPO_CAMBIO, TIPO_TRASLADO, TIPO_CANCELACION)


@dataclass(frozen=True)
class AjusteAlojamiento:
    """Traza de un cambio, traslado o cancelación del hospedaje (HU-40)."""

    id_ajuste: int
    id_paquete: int
    tipo_ajuste: str
    id_alojamiento_anterior: int
    id_alojamiento_nuevo: int | None  # None en una cancelación
    motivo: str
    fecha: datetime
    estado_asignacion: str  # AJUSTADA o CANCELADA

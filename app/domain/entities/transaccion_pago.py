"""Transacción de pago de una reserva en la pasarela (HU-58).

Se crea PENDIENTE al enviar el pago y el webhook de la pasarela la deja
APROBADA o RECHAZADA. Los estados finales no cambian más (idempotencia).
"""

from dataclasses import dataclass
from datetime import datetime


ESTADO_TX_PENDIENTE = "PENDIENTE"
ESTADO_TX_APROBADA = "APROBADA"
ESTADO_TX_RECHAZADA = "RECHAZADA"
ESTADOS_TX_FINALES = (ESTADO_TX_APROBADA, ESTADO_TX_RECHAZADA)
MONEDA_PAGOS = "COP"


@dataclass(frozen=True)
class TransaccionPago:
    id_transaccion: str  # el id que asigna la pasarela
    id_reserva: int
    referencia: str  # RES-{id_reserva}-{intento}
    monto: int  # pesos colombianos
    metodo_pago: str
    estado: str = ESTADO_TX_PENDIENTE
    moneda: str = MONEDA_PAGOS
    creada_en: datetime | None = None
    actualizada_en: datetime | None = None
    numero_recibo: str | None = None  # HU-60: se asigna al aprobarse
    # HU-56: alerta de pago rechazado.
    motivo_rechazo: str | None = None  # el que informa la pasarela
    cupo_liberado: bool = False
    notificacion_enviada: bool = False

    @property
    def rechazada(self) -> bool:
        return self.estado == ESTADO_TX_RECHAZADA

    @property
    def aprobada(self) -> bool:
        return self.estado == ESTADO_TX_APROBADA

    @property
    def fecha_pago(self) -> datetime | None:
        """HU-60: cuándo la pasarela confirmó el pago (o se creó, si no hay más)."""
        return self.actualizada_en or self.creada_en

    @property
    def final(self) -> bool:
        return self.estado in ESTADOS_TX_FINALES

    @property
    def monto_en_centavos(self) -> int:
        return self.monto * 100


def referencia_pago(id_reserva: int, intento: int) -> str:
    return f"RES-{id_reserva}-{intento}"


def numero_recibo(anio: int, consecutivo: int) -> str:
    """HU-60: REC-2026-0001. El consecutivo se reinicia cada año."""
    return f"REC-{anio}-{consecutivo:04d}"

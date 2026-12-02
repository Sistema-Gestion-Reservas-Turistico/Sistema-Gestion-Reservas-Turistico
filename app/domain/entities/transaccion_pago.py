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

    @property
    def final(self) -> bool:
        return self.estado in ESTADOS_TX_FINALES

    @property
    def monto_en_centavos(self) -> int:
        return self.monto * 100


def referencia_pago(id_reserva: int, intento: int) -> str:
    return f"RES-{id_reserva}-{intento}"

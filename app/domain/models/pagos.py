from dataclasses import dataclass
from typing import Any


MENSAJE_PAGO_ENVIADO = "Pago enviado a la pasarela. Estamos esperando la confirmación"
MENSAJE_EVENTO_PROCESADO = "Evento de la pasarela procesado"
MENSAJE_EVENTO_REPETIDO = "Evento de la pasarela ya procesado; no se realizaron cambios"


@dataclass(frozen=True)
class ProcesarPagoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_reserva: Any = None
    token_pago: Any = None


@dataclass(frozen=True)
class TransaccionPagoData:
    id_transaccion: str
    id_reserva: int
    monto: int
    moneda: str
    metodo_pago: str
    estado: str
    referencia: str


@dataclass(frozen=True)
class TransaccionPagoResponse:
    mensaje: str
    data: TransaccionPagoData
    success: bool = True


@dataclass(frozen=True)
class ResultadoWebhook:
    mensaje: str
    id_transaccion: str
    estado: str
    estado_reserva: str
    codigo_qr: str | None = None

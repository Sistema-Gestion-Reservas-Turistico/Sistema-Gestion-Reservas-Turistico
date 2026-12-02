"""API_INT_NotificaReserva interno: emite el QR de una reserva pagada y deja
registrada la alerta de pago rechazado (HU-56, pendiente)."""

import hashlib
import logging

from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import TransaccionPago
from app.domain.interfaces.pagos import NotificacionReservaService


class NotificacionReservaInterna(NotificacionReservaService):
    def __init__(self) -> None:
        self.codigos_qr: dict[int, str] = {}
        self.alertas_rechazo: list[tuple[int, str]] = []

    def pago_aprobado(self, reserva: Reserva, transaccion: TransaccionPago) -> str:
        huella = hashlib.sha256(f"{reserva.id_reserva}:{transaccion.id_transaccion}".encode()).hexdigest()[:12]
        codigo = f"QR-RES-{reserva.id_reserva}-{huella.upper()}"
        self.codigos_qr[reserva.id_reserva] = codigo
        logging.getLogger(__name__).info("[RESERVA PAGADA] %s con QR %s", reserva.id_reserva, codigo)
        return codigo

    def pago_rechazado(self, reserva: Reserva, transaccion: TransaccionPago) -> None:
        self.alertas_rechazo.append((reserva.id_reserva, transaccion.id_transaccion))
        logging.getLogger(__name__).info(
            "[PAGO RECHAZADO] reserva %s, transacción %s", reserva.id_reserva, transaccion.id_transaccion
        )

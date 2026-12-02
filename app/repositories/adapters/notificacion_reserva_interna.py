"""API_INT_NotificaReserva interno: emite el QR de una reserva pagada (HU-58)
y avisa al cliente cuando su pago es rechazado (HU-56).

La alerta de rechazo sale por correo y por SMS (API_Twilio_SMS, TEC-07). El
canal definitivo está pendiente en la historia; mientras tanto se intentan
los dos y basta con que uno llegue para darla por enviada. El correo queda
registrado (no hay servidor de correo en el proyecto) y el SMS usa el
proveedor configurado.
"""

import hashlib
import logging

from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import TransaccionPago
from app.domain.interfaces.pagos import NotificacionReservaService
from app.domain.interfaces.sms import ProveedorSms
from app.domain.interfaces.usuarios import UsuarioRepository


def mensaje_pago_rechazado(transaccion: TransaccionPago) -> str:
    motivo = transaccion.motivo_rechazo or "la pasarela no aprobó el pago"
    return (
        f"Tu pago de la reserva {transaccion.id_reserva} no se completó ({motivo}). "
        "Puedes reintentarlo desde la plataforma."
    )


class NotificacionReservaInterna(NotificacionReservaService):
    def __init__(self, usuarios: UsuarioRepository | None = None, sms: ProveedorSms | None = None) -> None:
        self._usuarios = usuarios
        self._sms = sms
        self.codigos_qr: dict[int, str] = {}
        self.alertas_rechazo: list[tuple[int, str]] = []
        self.correos_rechazo: list[tuple[str, str]] = []

    def pago_aprobado(self, reserva: Reserva, transaccion: TransaccionPago) -> str:
        huella = hashlib.sha256(f"{reserva.id_reserva}:{transaccion.id_transaccion}".encode()).hexdigest()[:12]
        codigo = f"QR-RES-{reserva.id_reserva}-{huella.upper()}"
        self.codigos_qr[reserva.id_reserva] = codigo
        logging.getLogger(__name__).info("[RESERVA PAGADA] %s con QR %s", reserva.id_reserva, codigo)
        return codigo

    def pago_rechazado(self, reserva: Reserva, transaccion: TransaccionPago) -> bool:
        """Avisa por correo y SMS; True si al menos un canal llegó."""
        self.alertas_rechazo.append((reserva.id_reserva, transaccion.id_transaccion))
        log = logging.getLogger(__name__)
        log.info("[PAGO RECHAZADO] reserva %s, transacción %s", reserva.id_reserva, transaccion.id_transaccion)
        if self._usuarios is None:
            return True  # sin datos de contacto: la alerta queda en la plataforma

        cliente = self._usuarios.buscar_por_id(reserva.id_cliente)
        if cliente is None:
            return False
        mensaje = mensaje_pago_rechazado(transaccion)
        enviada = False
        if cliente.correo:
            self.correos_rechazo.append((cliente.correo, mensaje))
            log.info("[CORREO] %s: %s", cliente.correo, mensaje)
            enviada = True
        if cliente.telefono and self._sms is not None:
            try:
                self._sms.enviar(cliente.telefono, mensaje)
                enviada = True
            except Exception:  # noqa: BLE001 - un SMS fallido no debe tumbar el webhook
                log.warning("No fue posible enviar el SMS de pago rechazado a %s", reserva.id_cliente, exc_info=True)
        return enviada

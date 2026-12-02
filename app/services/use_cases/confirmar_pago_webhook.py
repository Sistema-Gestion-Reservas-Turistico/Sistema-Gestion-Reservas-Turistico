"""HU-58 (b): la pasarela notifica el resultado del pago por webhook.

Se valida la firma con el esquema de eventos de Wompi: SHA-256 de los
valores de ``signature.properties`` + ``timestamp`` + secreto de eventos. Es
idempotente: un evento repetido (o tardío sobre un estado final) no cambia
nada. Si se aprueba, la reserva pasa a PAGADA y se emite el QR
(API_INT_NotificaReserva); si se rechaza (HU-56), se guarda el motivo de la
pasarela, se libera el cupo retenido y se avisa al cliente una sola vez.
"""

import hashlib
import hmac
from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.domain.entities.transaccion_pago import (
    ESTADO_TX_APROBADA,
    ESTADO_TX_PENDIENTE,
    ESTADO_TX_RECHAZADA,
)
from app.domain.exceptions.pagos import (
    EventoPagoInvalidoError,
    FirmaEventoInvalidaError,
    PersistenciaPagoError,
    TransaccionNoEncontradaError,
)
from app.domain.interfaces.pagos import NotificacionReservaService, TransaccionPagoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.pagos import MENSAJE_EVENTO_PROCESADO, MENSAJE_EVENTO_REPETIDO, ResultadoWebhook
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


EVENTO_TRANSACCION = "transaction.updated"
# Estados de Wompi -> estados de la transacción.
ESTADOS_PASARELA = {
    "APPROVED": ESTADO_TX_APROBADA,
    "DECLINED": ESTADO_TX_RECHAZADA,
    "VOIDED": ESTADO_TX_RECHAZADA,
    "ERROR": ESTADO_TX_RECHAZADA,
    "PENDING": ESTADO_TX_PENDIENTE,
}
# HU-56: motivo cuando la pasarela no envía ``status_message``.
MOTIVOS_POR_DEFECTO = {
    "DECLINED": "Transacción rechazada por la entidad financiera",
    "VOIDED": "Transacción anulada",
    "ERROR": "Error al procesar el pago en la pasarela",
}
MAX_MOTIVO = 200


def firmar_evento(evento: dict, secreto: str) -> str:
    """Checksum esperado de un evento (también sirve para armar eventos de prueba)."""
    valores = "".join(str(_valor(evento.get("data", {}), ruta)) for ruta in evento["signature"]["properties"])
    return hashlib.sha256(f"{valores}{evento['timestamp']}{secreto}".encode()).hexdigest()


class ConfirmarPagoWebhookUseCase:
    def __init__(
        self,
        transacciones: TransaccionPagoRepository,
        reservas: ReservaRepository,
        notificador: NotificacionReservaService,
        secreto_eventos: str,
        ahora: Callable[[], datetime] = ahora_en_colombia,
    ) -> None:
        self._transacciones = transacciones
        self._reservas = reservas
        self._notificador = notificador
        self._secreto = secreto_eventos
        self._ahora = ahora

    def ejecutar(self, evento: Any) -> ResultadoWebhook:
        # 1. Estructura (400) y firma de la pasarela (401).
        tx_evento = _validar_estructura(evento)
        if not hmac.compare_digest(firmar_evento(evento, self._secreto), str(evento["signature"]["checksum"]).lower()):
            raise FirmaEventoInvalidaError()
        estado = ESTADOS_PASARELA.get(str(tx_evento["status"]).upper())
        if estado is None:
            raise EventoPagoInvalidoError(f"Estado de transacción no soportado: {tx_evento['status']}")

        ahora = self._ahora()
        try:
            # 2. Transacción conocida (404) y con los mismos datos (400).
            transaccion = self._transacciones.obtener(str(tx_evento["id"]))
            if transaccion is None:
                raise TransaccionNoEncontradaError()
            if tx_evento["amount_in_cents"] != transaccion.monto_en_centavos:
                raise EventoPagoInvalidoError("El monto del evento no coincide con el de la transacción")
            if str(tx_evento["reference"]) != transaccion.referencia:
                raise EventoPagoInvalidoError("La referencia del evento no coincide con la de la transacción")

            # 3. Transición única PENDIENTE -> APROBADA | RECHAZADA.
            if estado == ESTADO_TX_PENDIENTE:
                actualizada, cambio = transaccion, False
            else:
                motivo = _motivo_rechazo(tx_evento) if estado == ESTADO_TX_RECHAZADA else None
                actualizada, cambio = self._transacciones.aplicar_resultado(
                    transaccion.id_transaccion, estado, ahora, motivo
                )
            reserva = self._reservas.obtener_por_id(actualizada.id_reserva)
            codigo_qr = None
            if cambio and actualizada.estado == ESTADO_TX_APROBADA:
                reserva = self._reservas.marcar_pagada(actualizada.id_reserva)
                codigo_qr = self._notificador.pago_aprobado(reserva, actualizada)
            elif cambio and actualizada.estado == ESTADO_TX_RECHAZADA:
                # HU-56: solo en la transición (una vez por transacción): se
                # libera el cupo, se avisa al cliente y se deja constancia.
                reserva = self._reservas.liberar_cupo(actualizada.id_reserva, ahora)
                enviada = self._avisar_rechazo(reserva, actualizada)
                actualizada = self._transacciones.registrar_alerta_rechazo(
                    actualizada.id_transaccion, not reserva.ocupa_cupo_en(ahora), enviada
                )
        except (TransaccionNoEncontradaError, EventoPagoInvalidoError):
            raise
        except Exception as error:
            raise PersistenciaPagoError() from error

        return ResultadoWebhook(
            mensaje=MENSAJE_EVENTO_PROCESADO if cambio else MENSAJE_EVENTO_REPETIDO,
            id_transaccion=actualizada.id_transaccion,
            estado=actualizada.estado,
            estado_reserva=reserva.estado_reserva if reserva else "",
            codigo_qr=codigo_qr,
        )


    def _avisar_rechazo(self, reserva, transaccion) -> bool:
        """Un aviso que falla no debe hacer fallar el webhook: queda como no enviado."""
        try:
            return bool(self._notificador.pago_rechazado(reserva, transaccion))
        except Exception:  # noqa: BLE001
            return False


def _motivo_rechazo(tx_evento: dict) -> str:
    """El motivo que informa la pasarela (``status_message`` en Wompi)."""
    mensaje = tx_evento.get("status_message")
    if isinstance(mensaje, str) and mensaje.strip():
        return " ".join(mensaje.split())[:MAX_MOTIVO]
    return MOTIVOS_POR_DEFECTO.get(str(tx_evento["status"]).upper(), "Pago rechazado por la pasarela")


def _valor(datos: dict, ruta: str) -> Any:
    actual: Any = datos
    for parte in ruta.split("."):
        if not isinstance(actual, dict) or parte not in actual:
            raise EventoPagoInvalidoError(f"El evento no trae la propiedad firmada {ruta}")
        actual = actual[parte]
    return actual


def _validar_estructura(evento: Any) -> dict:
    if not isinstance(evento, dict):
        raise EventoPagoInvalidoError("El cuerpo del evento debe ser un objeto JSON")
    if evento.get("event") != EVENTO_TRANSACCION:
        raise EventoPagoInvalidoError(f"Solo se procesan eventos {EVENTO_TRANSACCION}")
    transaccion = evento.get("data", {}).get("transaction") if isinstance(evento.get("data"), dict) else None
    firma = evento.get("signature")
    if (
        not isinstance(transaccion, dict)
        or not all(k in transaccion for k in ("id", "status", "amount_in_cents", "reference"))
        or not isinstance(transaccion["amount_in_cents"], int)
        or not isinstance(firma, dict)
        or not isinstance(firma.get("properties"), list)
        or not firma.get("properties")
        or not isinstance(firma.get("checksum"), str)
        or not isinstance(evento.get("timestamp"), int)
    ):
        raise EventoPagoInvalidoError(
            "El evento debe traer data.transaction (id, status, amount_in_cents, reference), "
            "signature (properties, checksum) y timestamp"
        )
    return transaccion

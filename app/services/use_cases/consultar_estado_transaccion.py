"""HU-56: el cliente consulta el estado de su transacción y, si fue rechazada,
ve la alerta con el motivo de la pasarela y si puede reintentar.

El rechazo lo procesa el webhook de HU-58 (motivo, cupo liberado y aviso por
correo y SMS); aquí solo se informa lo que quedó registrado.
"""

import re

from app.domain.entities.reserva import ESTADO_PENDIENTE_PAGO
from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, ESTADO_TX_PENDIENTE
from app.domain.exceptions.estado_transaccion import (
    IdentificadorTransaccionInvalidoError,
    PersistenciaEstadoTransaccionError,
    TransaccionDelClienteNoEncontradaError,
)
from app.domain.interfaces.pagos import TransaccionPagoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.estado_transaccion import (
    MENSAJE_ESTADO_TRANSACCION,
    EstadoTransaccionData,
    EstadoTransaccionResponse,
)


# Ids de la pasarela: letras, dígitos, guion y guion bajo (TX-880012, 12345-1700000000-678).
_FORMATO_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


class ConsultarEstadoTransaccionUseCase:
    def __init__(self, transacciones: TransaccionPagoRepository, reservas: ReservaRepository) -> None:
        self._transacciones = transacciones
        self._reservas = reservas

    def ejecutar(self, id_transaccion: str, id_cliente: int) -> EstadoTransaccionResponse:
        # 1. Formato (400).
        if not isinstance(id_transaccion, str) or not _FORMATO_ID.fullmatch(id_transaccion.strip()):
            raise IdentificadorTransaccionInvalidoError()

        try:
            # 2. Transacción de una reserva del cliente (404 si no existe o es ajena).
            transaccion = self._transacciones.obtener(id_transaccion.strip())
            reserva = self._reservas.obtener_por_id(transaccion.id_reserva) if transaccion else None
            if reserva is None or not reserva.pertenece_a(id_cliente):
                raise TransaccionDelClienteNoEncontradaError()
            de_la_reserva = self._transacciones.listar_por_reserva(reserva.id_reserva)
        except TransaccionDelClienteNoEncontradaError:
            raise
        except Exception as error:
            raise PersistenciaEstadoTransaccionError() from error

        # 3. Se puede reintentar si la reserva sigue pendiente y ningún otro
        #    intento está en curso o aprobado.
        otro_activo = any(
            t.estado in (ESTADO_TX_PENDIENTE, ESTADO_TX_APROBADA)
            for t in de_la_reserva
            if t.id_transaccion != transaccion.id_transaccion
        )
        puede_reintentar = (
            transaccion.rechazada and reserva.estado_reserva == ESTADO_PENDIENTE_PAGO and not otro_activo
        )
        return EstadoTransaccionResponse(
            mensaje=MENSAJE_ESTADO_TRANSACCION,
            data=EstadoTransaccionData(
                id_transaccion=transaccion.id_transaccion,
                id_reserva=transaccion.id_reserva,
                estado=transaccion.estado,
                motivo_rechazo=transaccion.motivo_rechazo if transaccion.rechazada else None,
                cupo_liberado=transaccion.cupo_liberado,
                notificacion_enviada=transaccion.notificacion_enviada,
                puede_reintentar=puede_reintentar,
            ),
        )

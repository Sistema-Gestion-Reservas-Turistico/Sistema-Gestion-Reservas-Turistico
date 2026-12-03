"""HU-58 (a): el cliente envía el pago de su reserva a la pasarela; la
transacción queda PENDIENTE hasta que llegue el webhook."""

import re
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from app.domain.entities.reserva import ESTADO_PAGADA, ESTADO_PENDIENTE_PAGO
from app.domain.entities.transaccion_pago import (
    ESTADO_TX_APROBADA,
    ESTADO_TX_PENDIENTE,
    MONEDA_PAGOS,
    TransaccionPago,
    referencia_pago,
)
from app.domain.exceptions.pagos import (
    DatosPagoInvalidosError,
    PagoEnProcesoError,
    PagoYaAprobadoError,
    PasarelaNoDisponibleError,
    PersistenciaPagoError,
    PrecioNoDisponibleError,
    ReservaNoPagableError,
)
from app.domain.exceptions.reserva import CuposInsuficientesError, ReservaNoEncontradaError
from app.domain.interfaces.pagos import CosteoTotalService, PasarelaPagos, TransaccionPagoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.pagos import (
    MENSAJE_PAGO_ENVIADO,
    ProcesarPagoCreate,
    TransaccionPagoData,
    TransaccionPagoResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


_FORMATO_TOKEN = re.compile(r"^[A-Za-z0-9_-]{3,100}$")
_ERRORES_NEGOCIO = (
    ReservaNoEncontradaError,
    PagoYaAprobadoError,
    PagoEnProcesoError,
    ReservaNoPagableError,
    PrecioNoDisponibleError,
)


class ProcesarPagoUseCase:
    def __init__(
        self,
        reservas: ReservaRepository,
        transacciones: TransaccionPagoRepository,
        costeo: CosteoTotalService,
        pasarela: PasarelaPagos,
        ahora: Callable[[], datetime] = ahora_en_colombia,
        *,
        paquetes: PaqueteTuristicoRepository | None = None,
        minutos_retencion: int = 30,
    ) -> None:
        self._reservas = reservas
        self._transacciones = transacciones
        self._costeo = costeo
        self._pasarela = pasarela
        self._ahora = ahora
        # HU-56: para volver a retener el cupo que liberó un pago rechazado.
        self._paquetes = paquetes
        self._minutos_retencion = minutos_retencion

    def _retener_cupo_de_nuevo(self, reserva, ahora: datetime):
        paquete = self._paquetes.obtener_por_id(reserva.id_paquete) if self._paquetes else None
        if paquete is None:
            raise ReservaNoPagableError("No fue posible volver a retener el cupo de la reserva")
        try:
            return self._reservas.retener_cupo(
                reserva.id_reserva, paquete.cupo_maximo, ahora + timedelta(minutes=self._minutos_retencion), ahora
            )
        except CuposInsuficientesError as error:
            raise ReservaNoPagableError(
                "Ya no hay cupos disponibles en el paquete para reintentar el pago"
            ) from error

    def ejecutar(self, id_cliente: int, datos: ProcesarPagoCreate) -> TransaccionPagoResponse:
        ahora = self._ahora()
        # 1. Formato (400).
        id_reserva, token = _validar(datos)

        try:
            # 2. Reserva del cliente (404) que se pueda pagar (409).
            reserva = self._reservas.obtener_por_id(id_reserva)
            if reserva is None or not reserva.pertenece_a(id_cliente):
                raise ReservaNoEncontradaError()
            previas = self._transacciones.listar_por_reserva(id_reserva)
            if reserva.estado_reserva == ESTADO_PAGADA or any(t.estado == ESTADO_TX_APROBADA for t in previas):
                raise PagoYaAprobadoError()
            if any(t.estado == ESTADO_TX_PENDIENTE for t in previas):
                raise PagoEnProcesoError()
            if reserva.estado_reserva != ESTADO_PENDIENTE_PAGO:
                raise ReservaNoPagableError("La reserva no está pendiente de pago")
            if reserva.cupo_liberado_en is not None:
                # HU-56: el reintento tras un rechazo vuelve a retener el cupo, si aún hay.
                reserva = self._retener_cupo_de_nuevo(reserva, ahora)
            elif not reserva.ocupa_cupo_en(ahora):
                raise ReservaNoPagableError("El cupo retenido de la reserva venció; debe crear una nueva reserva")
            if not reserva.metodo_pago:
                raise ReservaNoPagableError("La reserva no tiene un método de pago elegido (HU-57)")

            # 3. Monto calculado por el backend (API_INT_CosteoTotal), nunca por el cliente.
            monto = self._costeo.monto_reserva(reserva)
            referencia = referencia_pago(id_reserva, len(previas) + 1)
        except _ERRORES_NEGOCIO:
            raise
        except Exception as error:
            raise PersistenciaPagoError() from error

        # 4. Cobro en la pasarela (API_Payment_Wompi).
        try:
            id_transaccion = self._pasarela.crear_transaccion(
                referencia, monto * 100, MONEDA_PAGOS, reserva.metodo_pago, token
            )
        except Exception as error:
            raise PasarelaNoDisponibleError() from error

        # 5. Transacción PENDIENTE: el repositorio impide dos activas para la reserva.
        try:
            transaccion = self._transacciones.registrar(
                TransaccionPago(
                    id_transaccion=id_transaccion,
                    id_reserva=id_reserva,
                    referencia=referencia,
                    monto=monto,
                    metodo_pago=reserva.metodo_pago,
                    creada_en=ahora,
                )
            )
        except (PagoYaAprobadoError, PagoEnProcesoError):
            raise
        except Exception as error:
            raise PersistenciaPagoError() from error

        return TransaccionPagoResponse(
            mensaje=MENSAJE_PAGO_ENVIADO,
            data=TransaccionPagoData(
                id_transaccion=transaccion.id_transaccion,
                id_reserva=transaccion.id_reserva,
                monto=transaccion.monto,
                moneda=transaccion.moneda,
                metodo_pago=transaccion.metodo_pago,
                estado=transaccion.estado,
                referencia=transaccion.referencia,
            ),
        )


def _validar(datos: ProcesarPagoCreate) -> tuple[int, str]:
    id_reserva: Any = datos.id_reserva
    token: Any = datos.token_pago
    if id_reserva is None or token is None or (isinstance(token, str) and not token.strip()):
        raise DatosPagoInvalidosError()
    if isinstance(id_reserva, bool) or not isinstance(id_reserva, int) or id_reserva <= 0:
        raise DatosPagoInvalidosError("El identificador de la reserva debe ser un entero positivo")
    if not isinstance(token, str) or not _FORMATO_TOKEN.match(token.strip()):
        raise DatosPagoInvalidosError("El token de pago no tiene un formato válido")
    return id_reserva, token.strip()

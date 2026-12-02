"""Pago de demostración para HU-58: la reserva 9002 (PAGADA en HU-57) tiene
la transacción TX-880000 APROBADA, así que pagarla de nuevo responde 409
(Caso 2). La pasarela simulada numera las nuevas desde TX-880001.

Es idempotente.
"""

from app.domain.entities.transaccion_pago import ESTADO_TX_APROBADA, TransaccionPago, referencia_pago
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.interfaces.reserva import ReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository


class CargarPagosDemostracion:
    def __init__(
        self,
        transacciones: InMemoryTransaccionPagoRepository,
        reservas: ReservaRepository,
        costeo: CosteoTotalService,
    ) -> None:
        self._transacciones = transacciones
        self._reservas = reservas
        self._costeo = costeo

    def ejecutar(self) -> None:
        reserva = self._reservas.obtener_por_id(9002)
        if reserva is None:
            return
        self._transacciones.crear_si_no_existe(
            TransaccionPago(
                id_transaccion="TX-880000",
                id_reserva=9002,
                referencia=referencia_pago(9002, 1),
                monto=self._costeo.monto_reserva(reserva),
                metodo_pago=reserva.metodo_pago or "TARJETA_CREDITO",
                estado=ESTADO_TX_APROBADA,
            )
        )

"""Datos de demostración de HU-58 y HU-59.

- Tarifas NEW-07 del paquete 301: transporte 4.500.000, alojamiento
  12.000.000 y alimentación 3.000.000. Con el IVA del 19 % (HU-50) el
  resumen de cobro de la reserva 9001 da subtotal 19.500.000, impuestos
  3.705.000 y total 23.205.000, que es también el monto que cobra HU-58.
- La reserva 9002 (PAGADA en HU-57) tiene la transacción TX-880000
  APROBADA, así que pagarla de nuevo responde 409. La pasarela simulada
  numera las nuevas desde TX-880001.
- Esa transacción es el recibo REC-2026-0001 del cliente de prueba (HU-60),
  pagado el 25 de octubre de 2026 a las 20:40 (hora de Colombia).

Es idempotente.
"""

from datetime import datetime
from decimal import Decimal

from app.domain.entities.tarifas_paquete import TarifasPaquete
from app.domain.entities.transaccion_pago import (
    ESTADO_TX_APROBADA,
    TransaccionPago,
    numero_recibo,
    referencia_pago,
)
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.tarifas_paquete import TarifasPaqueteRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA


FECHA_PAGO_DEMO = datetime(2026, 10, 25, 20, 40, tzinfo=ZONA_HORARIA_COLOMBIA)


class CargarTarifasPaqueteDemostracion:
    def __init__(self, tarifas: TarifasPaqueteRepository) -> None:
        self._tarifas = tarifas

    def ejecutar(self) -> None:
        if self._tarifas.obtener(301) is None:
            self._tarifas.guardar(
                TarifasPaquete(301, Decimal("4500000"), Decimal("12000000"), Decimal("3000000"))
            )


class CargarPagosDemostracion:
    def __init__(
        self,
        transacciones: InMemoryTransaccionPagoRepository,
        reservas: ReservaRepository,
        costeo: CosteoTotalService,
        paquetes: PaqueteTuristicoRepository,
    ) -> None:
        self._transacciones = transacciones
        self._reservas = reservas
        self._costeo = costeo
        self._paquetes = paquetes

    def ejecutar(self) -> None:
        reserva = self._reservas.obtener_por_id(9002)
        if reserva is None:
            return
        try:
            monto = self._costeo.monto_reserva(reserva)
        except PrecioNoDisponibleError:
            # El 302 no tiene componentes para costearlo: se usa su precio publicado.
            paquete = self._paquetes.obtener_por_id(reserva.id_paquete)
            monto = int(paquete.precio or 0) if paquete else 0
        self._transacciones.crear_si_no_existe(
            TransaccionPago(
                id_transaccion="TX-880000",
                id_reserva=9002,
                referencia=referencia_pago(9002, 1),
                monto=monto,
                metodo_pago=reserva.metodo_pago or "TARJETA_CREDITO",
                estado=ESTADO_TX_APROBADA,
                creada_en=FECHA_PAGO_DEMO,
                actualizada_en=FECHA_PAGO_DEMO,
                numero_recibo=numero_recibo(FECHA_PAGO_DEMO.year, 1),
            )
        )

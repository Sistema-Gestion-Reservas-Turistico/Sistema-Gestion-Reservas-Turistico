"""HU-59: detalle financiero final de una reserva antes de pagarla, con el
desglose de API_INT_CosteoTotal (el mismo cálculo de HU-50 y el mismo total
que cobra HU-58)."""

from app.domain.entities.transaccion_pago import MONEDA_PAGOS
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.exceptions.resumen_cobro import (
    IdentificadorReservaCobroInvalidoError,
    PersistenciaResumenCobroError,
)
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.resumen_cobro import (
    MENSAJE_RESERVA_NO_ENCONTRADA,
    MENSAJE_RESUMEN_COBRO,
    DesgloseCobro,
    ResumenCobroData,
    ResumenCobroResponse,
)


class ConsultarResumenCobroUseCase:
    def __init__(
        self,
        reservas: ReservaRepository,
        paquetes: PaqueteTuristicoRepository,
        costeo: CosteoTotalService,
    ) -> None:
        self._reservas = reservas
        self._paquetes = paquetes
        self._costeo = costeo

    def ejecutar(self, id_reserva: int | str, id_cliente: int) -> ResumenCobroResponse:
        # 1. Identificador (400).
        id_validado = _validar_id(id_reserva)

        try:
            # 2. Reserva del cliente (404); una PAGADA también se resume.
            reserva = self._reservas.obtener_por_id(id_validado)
            if reserva is None or not reserva.pertenece_a(id_cliente):
                raise ReservaNoEncontradaError(MENSAJE_RESERVA_NO_ENCONTRADA)
            paquete = self._paquetes.obtener_por_id(reserva.id_paquete)
            # 3. Desglose de API_INT_CosteoTotal (409 si el paquete no tiene costos).
            montos = self._costeo.desglose_reserva(reserva)
        except (ReservaNoEncontradaError, PrecioNoDisponibleError):
            raise
        except Exception as error:
            raise PersistenciaResumenCobroError() from error

        return ResumenCobroResponse(
            mensaje=MENSAJE_RESUMEN_COBRO,
            data=ResumenCobroData(
                id_reserva=reserva.id_reserva,
                id_paquete=reserva.id_paquete,
                nombre_paquete=paquete.nombre if paquete else "",
                estado_reserva=reserva.estado_reserva,
                desglose=DesgloseCobro(
                    costo_transporte=montos.costo_transporte,
                    costo_alojamiento=montos.costo_alojamiento,
                    costo_alimentacion=montos.costo_alimentacion,
                ),
                subtotal=montos.subtotal,
                impuestos=montos.impuestos,
                total=montos.total,
                moneda=MONEDA_PAGOS,
            ),
        )


def _validar_id(id_reserva: int | str) -> int:
    if isinstance(id_reserva, str):
        texto = id_reserva.strip()
        id_reserva = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_reserva, bool) or not isinstance(id_reserva, int) or id_reserva <= 0:
        raise IdentificadorReservaCobroInvalidoError()
    return id_reserva

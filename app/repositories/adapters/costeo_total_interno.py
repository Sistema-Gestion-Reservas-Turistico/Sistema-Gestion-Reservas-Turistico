"""API_INT_CosteoTotal interno: monto de una reserva a partir del precio
publicado del paquete (HU-50).

Se toma el precio publicado como precio **por persona** y se multiplica por
los viajeros de la reserva (pendiente de HU-50 confirmar si es por persona o
total del paquete). El monto se redondea a pesos enteros.
"""

from decimal import ROUND_HALF_UP, Decimal

from app.domain.entities.reserva import Reserva
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository


class CosteoTotalInterno(CosteoTotalService):
    def __init__(self, paquetes: PaqueteTuristicoRepository) -> None:
        self._paquetes = paquetes

    def monto_reserva(self, reserva: Reserva) -> int:
        paquete = self._paquetes.obtener_por_id(reserva.id_paquete)
        if paquete is None or paquete.precio is None:
            raise PrecioNoDisponibleError()
        total = Decimal(str(paquete.precio)) * reserva.cantidad_personas
        return int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

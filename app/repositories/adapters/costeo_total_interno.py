"""API_INT_CosteoTotal interno: desglose y monto de una reserva con el mismo
cálculo de HU-50 (tarifas NEW-07 o de referencia) sobre su paquete.

El costeo es del paquete; queda pendiente de negocio definir si cada reserva
paga el paquete completo o una parte por viajero.
"""

from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.entities.reserva import Reserva
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.exceptions.publicacion_paquete import ComponentesFaltantesError, TarifasFaltantesError
from app.domain.interfaces.pagos import CosteoTotalService
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.services.use_cases.calcular_costeo_paquete import CalculadoraCosteoPaquete


class CosteoTotalInterno(CosteoTotalService):
    def __init__(self, paquetes: PaqueteTuristicoRepository, calculadora: CalculadoraCosteoPaquete) -> None:
        self._paquetes = paquetes
        self._calculadora = calculadora

    def desglose_reserva(self, reserva: Reserva) -> MontosEnPesos:
        paquete = self._paquetes.obtener_por_id(reserva.id_paquete)
        if paquete is None:
            raise PrecioNoDisponibleError()
        try:
            return self._calculadora.costear(paquete).en_pesos()
        except (ComponentesFaltantesError, TarifasFaltantesError) as error:
            raise PrecioNoDisponibleError() from error

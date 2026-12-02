from dataclasses import dataclass
from decimal import Decimal


MONEDA_COP = "COP"
ESTADO_TARIFAS_COMPLETAS = "COMPLETAS"
ESTADO_TARIFAS_INCOMPLETAS = "INCOMPLETAS"


@dataclass(frozen=True)
class TarifasPaquete:
    """Costo de cada componente vinculado al paquete (NEW-07).

    HU-50 lo usa para consolidar el precio. ``costo_alimentacion`` es 0 si
    el paquete no tiene plan de alimentación.
    """

    id_paquete: int
    costo_transporte: Decimal
    costo_alojamiento: Decimal
    costo_alimentacion: Decimal = Decimal("0")
    moneda: str = MONEDA_COP

    @property
    def subtotal_parcial(self) -> Decimal:
        return self.costo_transporte + self.costo_alojamiento + self.costo_alimentacion

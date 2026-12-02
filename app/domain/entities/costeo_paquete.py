"""Cálculo del precio de un paquete (HU-50).

Es la misma lógica que expone API_INT_CosteoTotal para el módulo de Pagos:
subtotal = suma de los componentes; impuestos = subtotal x tasa,
redondeados al centavo; total = subtotal + impuestos. Se usa ``Decimal``
para que los montos sean exactos (sin errores de punto flotante).
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple


COMPONENTE_TRANSPORTE = "TRANSPORTE"
COMPONENTE_ALOJAMIENTO = "ALOJAMIENTO"
COMPONENTE_ALIMENTACION = "ALIMENTACION"

_CENTAVO = Decimal("0.01")


def redondear_monto(valor: Decimal) -> Decimal:
    return valor.quantize(_CENTAVO, rounding=ROUND_HALF_UP)


class MontosEnPesos(NamedTuple):
    """Desglose en pesos enteros (HU-58 y HU-59): subtotal = suma de costos y
    total = subtotal + impuestos, exactos también después de redondear."""

    costo_transporte: int
    costo_alojamiento: int
    costo_alimentacion: int
    subtotal: int
    impuestos: int
    total: int


def _a_pesos(valor: Decimal) -> int:
    return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class CosteoPaquete:
    costo_transporte: Decimal
    costo_alojamiento: Decimal
    costo_alimentacion: Decimal
    tasa_impuestos: Decimal

    @property
    def subtotal(self) -> Decimal:
        return redondear_monto(
            self.costo_transporte + self.costo_alojamiento + self.costo_alimentacion
        )

    @property
    def impuestos(self) -> Decimal:
        return redondear_monto(self.subtotal * self.tasa_impuestos)

    @property
    def total(self) -> Decimal:
        return self.subtotal + self.impuestos

    def en_pesos(self) -> MontosEnPesos:
        transporte = _a_pesos(self.costo_transporte)
        alojamiento = _a_pesos(self.costo_alojamiento)
        alimentacion = _a_pesos(self.costo_alimentacion)
        subtotal = transporte + alojamiento + alimentacion
        impuestos = _a_pesos(self.impuestos)
        return MontosEnPesos(transporte, alojamiento, alimentacion, subtotal, impuestos, subtotal + impuestos)

"""Reserva de un cliente sobre un paquete turístico.

Versión mínima para HU-57 mientras no exista la historia que crea reservas:
solo tiene lo que necesitan la selección del método de pago (HU-57) y el
cobro en la pasarela (HU-58).
"""

from dataclasses import dataclass


ESTADO_PENDIENTE_PAGO = "PENDIENTE_PAGO"
ESTADO_PAGADA = "PAGADA"
ESTADO_CANCELADA = "CANCELADA"


@dataclass(frozen=True)
class Reserva:
    id_reserva: int
    id_cliente: int
    id_paquete: int
    cantidad_personas: int = 1
    estado_reserva: str = ESTADO_PENDIENTE_PAGO
    metodo_pago: str | None = None  # código de METODO_PAGO (HU-57)

    @property
    def admite_cambio_de_metodo_pago(self) -> bool:
        return self.estado_reserva == ESTADO_PENDIENTE_PAGO

    def pertenece_a(self, id_cliente: int) -> bool:
        return self.id_cliente == id_cliente

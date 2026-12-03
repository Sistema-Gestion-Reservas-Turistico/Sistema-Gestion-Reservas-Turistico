"""Reserva de un cliente sobre un paquete turístico.

NEW-05 la crea en PENDIENTE_PAGO con sus pasajeros y retiene los cupos hasta
``cupo_retenido_hasta``; si no se paga a tiempo, sus cupos se liberan. Las
reservas de demostración de HU-57 no tienen plazo (retienen sin vencer).
"""

from dataclasses import dataclass
from datetime import date, datetime


ESTADO_PENDIENTE_PAGO = "PENDIENTE_PAGO"
ESTADO_PAGADA = "PAGADA"
ESTADO_CANCELADA = "CANCELADA"


@dataclass(frozen=True)
class Pasajero:
    documento: str
    nombre: str
    fecha_nacimiento: date

    def edad_en(self, dia: date) -> int:
        """Años cumplidos en ``dia``."""
        cumplio = (dia.month, dia.day) >= (self.fecha_nacimiento.month, self.fecha_nacimiento.day)
        return dia.year - self.fecha_nacimiento.year - (0 if cumplio else 1)


@dataclass(frozen=True)
class Reserva:
    id_reserva: int
    id_cliente: int
    id_paquete: int
    cantidad_personas: int = 1
    estado_reserva: str = ESTADO_PENDIENTE_PAGO
    metodo_pago: str | None = None  # código de METODO_PAGO (HU-57)
    pasajeros: tuple[Pasajero, ...] = ()  # NEW-05
    cupo_retenido_hasta: datetime | None = None  # NEW-05; None = sin plazo
    # HU-56: un pago rechazado libera el cupo; el reintento lo vuelve a retener.
    cupo_liberado_en: datetime | None = None

    def ocupa_cupo_en(self, ahora: datetime) -> bool:
        """PAGADA siempre; PENDIENTE_PAGO mientras no venza ni se libere la retención."""
        if self.estado_reserva == ESTADO_PAGADA:
            return True
        if self.estado_reserva != ESTADO_PENDIENTE_PAGO or self.cupo_liberado_en is not None:
            return False
        return self.cupo_retenido_hasta is None or ahora <= self.cupo_retenido_hasta

    @property
    def admite_cambio_de_metodo_pago(self) -> bool:
        return self.estado_reserva == ESTADO_PENDIENTE_PAGO

    def pertenece_a(self, id_cliente: int) -> bool:
        return self.id_cliente == id_cliente

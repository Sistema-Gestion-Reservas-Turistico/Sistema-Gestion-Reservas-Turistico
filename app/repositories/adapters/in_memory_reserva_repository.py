from dataclasses import replace
from threading import Lock

from app.domain.entities.reserva import Reserva
from app.domain.exceptions.reserva import (
    ReservaNoEditableError,
    ReservaNoEncontradaError,
)
from app.domain.interfaces.reserva import ReservaRepository


class InMemoryReservaRepository(ReservaRepository):
    def __init__(self) -> None:
        self._reservas: dict[int, Reserva] = {}
        self._lock = Lock()

    def obtener_por_id(self, id_reserva: int) -> Reserva | None:
        with self._lock:
            return self._reservas.get(id_reserva)

    def crear_si_no_existe(self, reserva: Reserva) -> Reserva:
        with self._lock:
            return self._reservas.setdefault(reserva.id_reserva, reserva)

    def actualizar_metodo_pago(self, id_reserva: int, metodo_pago: str) -> Reserva:
        with self._lock:
            reserva = self._reservas.get(id_reserva)
            if reserva is None:
                raise ReservaNoEncontradaError()
            if not reserva.admite_cambio_de_metodo_pago:
                raise ReservaNoEditableError()
            actualizada = replace(reserva, metodo_pago=metodo_pago)
            self._reservas[id_reserva] = actualizada
            return actualizada

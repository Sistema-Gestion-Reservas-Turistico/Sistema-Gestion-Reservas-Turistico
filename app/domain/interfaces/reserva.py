from abc import ABC, abstractmethod

from app.domain.entities.reserva import Reserva


class ReservaRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_reserva: int) -> Reserva | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, reserva: Reserva) -> Reserva:
        raise NotImplementedError

    @abstractmethod
    def actualizar_metodo_pago(self, id_reserva: int, metodo_pago: str) -> Reserva:
        """Guarda el método solo si la reserva sigue PENDIENTE_PAGO.

        Revisar el estado y guardar en la misma operación evita cambiar el
        método de una reserva que se pagó entre la consulta y el guardado.
        Lanza ``ReservaNoEncontradaError`` o ``ReservaNoEditableError``.
        """
        raise NotImplementedError

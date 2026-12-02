from abc import ABC, abstractmethod
from datetime import datetime

from app.domain.entities.reserva import Reserva


class ReservaRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_reserva: int) -> Reserva | None:
        raise NotImplementedError

    def listar_por_cliente(self, id_cliente: int) -> list[Reserva]:
        """HU-60: reservas del cliente, para cruzar sus pagos."""
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, reserva: Reserva) -> Reserva:
        raise NotImplementedError

    def crear_con_cupo(self, reserva: Reserva, cupo_maximo: int, ahora: datetime) -> Reserva:
        """Asigna el id y guarda si el paquete aún tiene cupo (NEW-05).

        Cuenta y guarda en la misma operación: dos reservas simultáneas no
        pueden pasarse del cupo. Lanza ``CuposInsuficientesError``.
        """
        raise NotImplementedError

    @abstractmethod
    def actualizar_metodo_pago(self, id_reserva: int, metodo_pago: str) -> Reserva:
        """Guarda el método solo si la reserva sigue PENDIENTE_PAGO.

        Revisar el estado y guardar en la misma operación evita cambiar el
        método de una reserva que se pagó entre la consulta y el guardado.
        Lanza ``ReservaNoEncontradaError`` o ``ReservaNoEditableError``.
        """
        raise NotImplementedError

    def marcar_pagada(self, id_reserva: int) -> Reserva:
        """HU-58: PENDIENTE_PAGO -> PAGADA cuando la pasarela aprueba el pago."""
        raise NotImplementedError

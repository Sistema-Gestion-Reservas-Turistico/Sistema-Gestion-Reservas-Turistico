from dataclasses import replace
from datetime import datetime
from threading import Lock

from app.domain.entities.reserva import ESTADO_PAGADA, Reserva
from app.domain.exceptions.reserva import (
    CuposInsuficientesError,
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

    def listar_por_cliente(self, id_cliente: int) -> list[Reserva]:
        with self._lock:
            return [r for r in self._reservas.values() if r.pertenece_a(id_cliente)]

    def crear_si_no_existe(self, reserva: Reserva) -> Reserva:
        with self._lock:
            return self._reservas.setdefault(reserva.id_reserva, reserva)

    def crear_con_cupo(self, reserva: Reserva, cupo_maximo: int, ahora: datetime) -> Reserva:
        with self._lock:
            ocupados = sum(
                r.cantidad_personas
                for r in self._reservas.values()
                if r.id_paquete == reserva.id_paquete and r.ocupa_cupo_en(ahora)
            )
            if ocupados + reserva.cantidad_personas > cupo_maximo:
                raise CuposInsuficientesError()
            creada = replace(reserva, id_reserva=max(self._reservas, default=9000) + 1)
            self._reservas[creada.id_reserva] = creada
            return creada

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

    def marcar_pagada(self, id_reserva: int) -> Reserva:
        with self._lock:
            reserva = self._reservas.get(id_reserva)
            if reserva is None:
                raise ReservaNoEncontradaError()
            pagada = replace(reserva, estado_reserva=ESTADO_PAGADA)
            self._reservas[id_reserva] = pagada
            return pagada

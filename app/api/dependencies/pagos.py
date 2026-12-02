"""Dependencias de HU-58: transacciones, API_INT_CosteoTotal,
API_Payment_Wompi (simulada) y API_INT_NotificaReserva."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.config import WOMPI_EVENTS_SECRET
from app.domain.interfaces.pagos import (
    CosteoTotalService,
    NotificacionReservaService,
    PasarelaPagos,
    TransaccionPagoRepository,
)
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.repositories.adapters.costeo_total_interno import CosteoTotalInterno
from app.repositories.adapters.in_memory_transaccion_pago_repository import (
    InMemoryTransaccionPagoRepository,
)
from app.repositories.adapters.notificacion_reserva_interna import NotificacionReservaInterna
from app.repositories.adapters.pasarela_wompi_simulada import PasarelaWompiSimulada
from app.services.use_cases.cargar_pagos_demostracion import CargarPagosDemostracion
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase
from app.services.use_cases.procesar_pago import ProcesarPagoUseCase


@lru_cache
def obtener_repositorio_transacciones() -> InMemoryTransaccionPagoRepository:
    return InMemoryTransaccionPagoRepository()


@lru_cache
def obtener_pasarela_pagos() -> PasarelaWompiSimulada:
    """API_Payment_Wompi: sandbox local hasta configurar TEC-06."""
    return PasarelaWompiSimulada()


@lru_cache
def obtener_notificacion_reserva() -> NotificacionReservaInterna:
    return NotificacionReservaInterna()


def obtener_costeo_total(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
) -> CosteoTotalService:
    """API_INT_CosteoTotal."""
    return CosteoTotalInterno(paquetes)


def obtener_caso_procesar_pago(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
    costeo: CosteoTotalService = Depends(obtener_costeo_total),
    pasarela: PasarelaPagos = Depends(obtener_pasarela_pagos),
) -> ProcesarPagoUseCase:
    return ProcesarPagoUseCase(reservas, transacciones, costeo, pasarela)


def obtener_caso_confirmar_pago(
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    notificador: NotificacionReservaService = Depends(obtener_notificacion_reserva),
) -> ConfirmarPagoWebhookUseCase:
    return ConfirmarPagoWebhookUseCase(transacciones, reservas, notificador, WOMPI_EVENTS_SECRET)


def obtener_caso_cargar_pagos_demostracion() -> CargarPagosDemostracion:
    return CargarPagosDemostracion(
        obtener_repositorio_transacciones(),
        obtener_repositorio_reservas(),
        CosteoTotalInterno(obtener_repositorio_paquetes()),
    )

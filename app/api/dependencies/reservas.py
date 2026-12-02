from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.repositories.adapters.in_memory_reserva_repository import (
    InMemoryReservaRepository,
)
from app.services.use_cases.cargar_reservas_demostracion import (
    CargarReservasDemostracion,
)
from app.services.use_cases.seleccionar_metodo_pago import SeleccionarMetodoPagoUseCase
from app.config import MINUTOS_RETENCION_CUPO
from app.api.dependencies.paquetes import obtener_repositorio_paquetes, obtener_repositorio_restricciones
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository
from app.services.use_cases.crear_reserva import CrearReservaUseCase


@lru_cache
def obtener_repositorio_reservas() -> InMemoryReservaRepository:
    return InMemoryReservaRepository()


def obtener_caso_cargar_reservas_demostracion() -> CargarReservasDemostracion:
    return CargarReservasDemostracion(
        obtener_repositorio_reservas(), obtener_repositorio_usuarios()
    )


def obtener_caso_seleccionar_metodo_pago(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> SeleccionarMetodoPagoUseCase:
    return SeleccionarMetodoPagoUseCase(reservas, valores)


def obtener_caso_crear_reserva(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    restricciones: RestriccionesCategoriaRepository = Depends(obtener_repositorio_restricciones),
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
) -> CrearReservaUseCase:
    return CrearReservaUseCase(paquetes, restricciones, reservas, MINUTOS_RETENCION_CUPO)

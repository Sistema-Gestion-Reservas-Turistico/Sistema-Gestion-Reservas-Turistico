"""Dependencias de HU-40. Archivo aparte: usa las asignaciones y
API_INT_DispoHotel de ``paquetes.py``, que ya importa de ``alojamientos.py``."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import (
    obtener_disponibilidad_hotel,
    obtener_repositorio_asignaciones_alojamiento,
    obtener_repositorio_paquetes,
)
from app.domain.interfaces.ajuste_alojamiento import AjusteAlojamientoRepository
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import (
    AsignacionAlojamientoRepository,
    DisponibilidadHotelService,
)
from app.repositories.adapters.in_memory_ajuste_alojamiento_repository import (
    InMemoryAjusteAlojamientoRepository,
)
from app.services.use_cases.cargar_asignaciones_alojamiento_demostracion import (
    CargarAsignacionesAlojamientoDemostracion,
)
from app.services.use_cases.registrar_ajuste_alojamiento import RegistrarAjusteAlojamientoUseCase


@lru_cache
def obtener_repositorio_ajustes_alojamiento() -> InMemoryAjusteAlojamientoRepository:
    return InMemoryAjusteAlojamientoRepository()


def obtener_caso_registrar_ajuste(
    asignaciones: AsignacionAlojamientoRepository = Depends(obtener_repositorio_asignaciones_alojamiento),
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    disponibilidad: DisponibilidadHotelService = Depends(obtener_disponibilidad_hotel),
    ajustes: AjusteAlojamientoRepository = Depends(obtener_repositorio_ajustes_alojamiento),
) -> RegistrarAjusteAlojamientoUseCase:
    return RegistrarAjusteAlojamientoUseCase(asignaciones, alojamientos, disponibilidad, ajustes)


def obtener_caso_cargar_asignaciones_demostracion() -> CargarAsignacionesAlojamientoDemostracion:
    return CargarAsignacionesAlojamientoDemostracion(
        obtener_repositorio_paquetes(), obtener_repositorio_asignaciones_alojamiento()
    )

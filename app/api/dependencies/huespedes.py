"""Dependencias de HU-37, HU-38, HU-39 y HU-36: huéspedes, sus cargos, su
habitación y las habitaciones del tour."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.interfaces.tour import TourRepository
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.repositories.adapters.in_memory_tour_repository import InMemoryTourRepository
from app.services.use_cases.actualizar_estado_habitacion import ActualizarEstadoHabitacionUseCase
from app.services.use_cases.cargar_huespedes_demostracion import CargarHuespedesDemostracion
from app.services.use_cases.cargar_tours_demostracion import CargarToursDemostracion
from app.services.use_cases.consultar_habitaciones_tour import ConsultarHabitacionesTourUseCase
from app.services.use_cases.registrar_cargo_huesped import RegistrarCargoHuespedUseCase
from app.services.use_cases.trasladar_huesped_habitacion import TrasladarHuespedHabitacionUseCase


@lru_cache
def obtener_repositorio_huespedes() -> InMemoryHuespedRepository:
    return InMemoryHuespedRepository()


def obtener_caso_registrar_cargo(
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
) -> RegistrarCargoHuespedUseCase:
    return RegistrarCargoHuespedUseCase(huespedes)


def obtener_caso_trasladar_huesped(
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
) -> TrasladarHuespedHabitacionUseCase:
    return TrasladarHuespedHabitacionUseCase(huespedes)


def obtener_caso_actualizar_estado_habitacion(
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
) -> ActualizarEstadoHabitacionUseCase:
    """HU-39: las habitaciones físicas viven en el repositorio de huéspedes (HU-38)."""
    return ActualizarEstadoHabitacionUseCase(huespedes)


def obtener_caso_cargar_huespedes_demostracion() -> CargarHuespedesDemostracion:
    return CargarHuespedesDemostracion(obtener_repositorio_huespedes(), obtener_repositorio_usuarios())


@lru_cache
def obtener_repositorio_tours() -> InMemoryTourRepository:
    return InMemoryTourRepository()


def obtener_caso_consultar_habitaciones_tour(
    tours: TourRepository = Depends(obtener_repositorio_tours),
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
) -> ConsultarHabitacionesTourUseCase:
    return ConsultarHabitacionesTourUseCase(tours, huespedes)


def obtener_caso_cargar_tours_demostracion() -> CargarToursDemostracion:
    return CargarToursDemostracion(obtener_repositorio_tours(), obtener_repositorio_usuarios())

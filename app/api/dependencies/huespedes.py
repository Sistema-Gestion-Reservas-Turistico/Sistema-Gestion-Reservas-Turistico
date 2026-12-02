"""Dependencias de HU-37: huéspedes y cargos de su estado de cuenta."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.interfaces.huesped import HuespedRepository
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.use_cases.cargar_huespedes_demostracion import CargarHuespedesDemostracion
from app.services.use_cases.registrar_cargo_huesped import RegistrarCargoHuespedUseCase


@lru_cache
def obtener_repositorio_huespedes() -> InMemoryHuespedRepository:
    return InMemoryHuespedRepository()


def obtener_caso_registrar_cargo(
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
) -> RegistrarCargoHuespedUseCase:
    return RegistrarCargoHuespedUseCase(huespedes)


def obtener_caso_cargar_huespedes_demostracion() -> CargarHuespedesDemostracion:
    return CargarHuespedesDemostracion(obtener_repositorio_huespedes(), obtener_repositorio_usuarios())

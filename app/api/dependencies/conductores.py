from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.interfaces.asignacion_conductor import AsignacionConductorRepository
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.repositories.adapters.in_memory_asignacion_conductor_repository import (
    InMemoryAsignacionConductorRepository,
)
from app.services.use_cases.asignar_conductor_vehiculo import (
    AsignarConductorVehiculoUseCase,
)


@lru_cache
def obtener_repositorio_asignaciones_conductor() -> InMemoryAsignacionConductorRepository:
    return InMemoryAsignacionConductorRepository()


def obtener_caso_asignar_conductor(
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    usuarios: UsuarioRepository = Depends(obtener_repositorio_usuarios),
    asignaciones: AsignacionConductorRepository = Depends(
        obtener_repositorio_asignaciones_conductor
    ),
) -> AsignarConductorVehiculoUseCase:
    return AsignarConductorVehiculoUseCase(vehiculos, usuarios, asignaciones)

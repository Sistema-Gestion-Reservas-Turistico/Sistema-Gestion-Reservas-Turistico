"""Dependencias de NEW-04: personal operativo (conductores y guías)."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.conductores import obtener_repositorio_asignaciones_conductor
from app.api.dependencies.huespedes import obtener_repositorio_huespedes
from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.interfaces.asignacion_conductor import AsignacionConductorRepository
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.personal_operativo import PersonalOperativoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.repositories.adapters.in_memory_personal_operativo_repository import (
    InMemoryPersonalOperativoRepository,
)
from app.services.use_cases.cargar_personal_demostracion import CargarPersonalDemostracion
from app.services.use_cases.gestionar_personal_operativo import (
    CambiarEstadoPersonalUseCase,
    RegistrarPersonalOperativoUseCase,
)


@lru_cache
def obtener_repositorio_personal() -> InMemoryPersonalOperativoRepository:
    return InMemoryPersonalOperativoRepository()


def obtener_caso_registrar_personal(
    usuarios: UsuarioRepository = Depends(obtener_repositorio_usuarios),
    personal: PersonalOperativoRepository = Depends(obtener_repositorio_personal),
) -> RegistrarPersonalOperativoUseCase:
    return RegistrarPersonalOperativoUseCase(usuarios, personal)


def obtener_caso_cambiar_estado_personal(
    personal: PersonalOperativoRepository = Depends(obtener_repositorio_personal),
    usuarios: UsuarioRepository = Depends(obtener_repositorio_usuarios),
    asignaciones: AsignacionConductorRepository = Depends(obtener_repositorio_asignaciones_conductor),
    huespedes: HuespedRepository = Depends(obtener_repositorio_huespedes),
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
) -> CambiarEstadoPersonalUseCase:
    return CambiarEstadoPersonalUseCase(personal, usuarios, asignaciones, huespedes, paquetes)


def obtener_caso_cargar_personal_demostracion() -> CargarPersonalDemostracion:
    return CargarPersonalDemostracion(obtener_repositorio_usuarios(), obtener_repositorio_personal())

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.destinos import obtener_repositorio_territorios
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.services.use_cases.gestionar_alojamiento import (
    ActualizarAlojamientoUseCase,
    RegistrarAlojamientoUseCase,
)


@lru_cache
def obtener_repositorio_alojamientos() -> InMemoryAlojamientoRepository:
    return InMemoryAlojamientoRepository()


def obtener_caso_registrar_alojamiento(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> RegistrarAlojamientoUseCase:
    return RegistrarAlojamientoUseCase(alojamientos, territorios, valores)


def obtener_caso_actualizar_alojamiento(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ActualizarAlojamientoUseCase:
    return ActualizarAlojamientoUseCase(alojamientos, territorios, valores)

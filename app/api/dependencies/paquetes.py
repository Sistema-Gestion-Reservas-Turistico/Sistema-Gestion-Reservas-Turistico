from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.categorias_parametros import (
    obtener_repositorio_categoria_parametro,
)
from app.api.dependencies.destinos import obtener_repositorio_destinos
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.use_cases.cargar_paquetes_demostracion import (
    CargarPaquetesDemostracion,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.consultar_catalogo_paquetes import (
    ConsultarCatalogoPaquetesUseCase,
)
from app.services.use_cases.estructurar_paquete_turistico import (
    EstructurarPaqueteTuristicoUseCase,
)


@lru_cache
def obtener_repositorio_paquetes() -> InMemoryPaqueteTuristicoRepository:
    return InMemoryPaqueteTuristicoRepository()


def obtener_caso_estructurar_paquete(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    valores: ValoresCategoriaRepository = Depends(
        obtener_repositorio_valores_categoria
    ),
) -> EstructurarPaqueteTuristicoUseCase:
    # Los repositorios llegan por Depends para que los tests puedan
    # reemplazarlos con app.dependency_overrides.
    return EstructurarPaqueteTuristicoUseCase(paquetes, destinos, valores)


def obtener_caso_cargar_parametros_paquetes() -> CargarParametrosPaquetes:
    return CargarParametrosPaquetes(
        obtener_repositorio_categoria_parametro(),
        obtener_repositorio_valores_categoria(),
    )


def obtener_caso_consultar_catalogo_paquetes(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    valores: ValoresCategoriaRepository = Depends(
        obtener_repositorio_valores_categoria
    ),
) -> ConsultarCatalogoPaquetesUseCase:
    return ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores)


def obtener_caso_cargar_paquetes_demostracion() -> CargarPaquetesDemostracion:
    return CargarPaquetesDemostracion(obtener_repositorio_paquetes())

"""Dependencias de HU-49: restaurantes, API_INT_ValidaMenu y el plan."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.paquetes import (
    obtener_repositorio_paquetes,
    obtener_repositorio_planes_alimentacion,
)
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.alimentacion import DisponibilidadMenuService, RestauranteRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas_paquete import PlanAlimentacionRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.repositories.adapters.in_memory_restaurante_repository import (
    DisponibilidadMenuInterna,
    InMemoryRestauranteRepository,
)
from app.services.use_cases.asociar_alimentacion_paquete import (
    AsociarAlimentacionPaqueteUseCase,
)
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase
from app.services.use_cases.cargar_planes_alimentacion_demostracion import (
    CargarPlanesAlimentacionDemostracion,
)


@lru_cache
def obtener_repositorio_restaurantes() -> InMemoryRestauranteRepository:
    return InMemoryRestauranteRepository()


def obtener_disponibilidad_menu(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
) -> DisponibilidadMenuService:
    """API_INT_ValidaMenu (se reemplaza en las pruebas)."""
    return DisponibilidadMenuInterna(restaurantes)


def obtener_caso_asociar_alimentacion(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
    menu: DisponibilidadMenuService = Depends(obtener_disponibilidad_menu),
    planes: PlanAlimentacionRepository = Depends(obtener_repositorio_planes_alimentacion),
) -> AsociarAlimentacionPaqueteUseCase:
    return AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, menu, planes)


def obtener_caso_cargar_alimentacion_demostracion() -> CargarPlanesAlimentacionDemostracion:
    return CargarPlanesAlimentacionDemostracion(
        obtener_repositorio_planes_alimentacion(), obtener_repositorio_restaurantes()
    )


def obtener_caso_consultar_menu(
    restaurantes: RestauranteRepository = Depends(obtener_repositorio_restaurantes),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarMenuRestauranteUseCase:
    return ConsultarMenuRestauranteUseCase(restaurantes, valores)

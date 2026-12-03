from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.destinos import obtener_proveedor_mapa_destino
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.services.use_cases.consultar_mapa_alojamiento import ConsultarMapaAlojamientoUseCase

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
from app.api.dependencies.categorias_parametros import (
    obtener_repositorio_categoria_parametro,
)
from app.services.use_cases.consultar_ficha_alojamiento import ConsultarFichaAlojamientoUseCase
from app.services.use_cases.cargar_alojamientos_demostracion import (
    CargarAlojamientosDemostracion,
)
from app.services.use_cases.cargar_parametros_servicios_alojamiento import (
    CargarParametrosServiciosAlojamiento,
)
from app.services.use_cases.consultar_listado_alojamientos import (
    ConsultarListadoAlojamientosUseCase,
)
from app.services.use_cases.consultar_servicios_alojamiento import (
    ConsultarServiciosAlojamientoUseCase,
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


def obtener_caso_consultar_servicios_alojamiento(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarServiciosAlojamientoUseCase:
    return ConsultarServiciosAlojamientoUseCase(alojamientos, valores)


def obtener_caso_cargar_parametros_servicios_alojamiento() -> (
    CargarParametrosServiciosAlojamiento
):
    return CargarParametrosServiciosAlojamiento(
        obtener_repositorio_categoria_parametro(),
        obtener_repositorio_valores_categoria(),
    )


def obtener_caso_cargar_alojamientos_demostracion() -> CargarAlojamientosDemostracion:
    return CargarAlojamientosDemostracion(obtener_repositorio_alojamientos())


def obtener_caso_listar_alojamientos(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
) -> ConsultarListadoAlojamientosUseCase:
    return ConsultarListadoAlojamientosUseCase(alojamientos, territorios)


def obtener_caso_consultar_ficha_alojamiento(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
) -> ConsultarFichaAlojamientoUseCase:
    """HU-33."""
    return ConsultarFichaAlojamientoUseCase(alojamientos, territorios)


def obtener_caso_consultar_mapa_alojamiento(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    mapas: ProveedorMapaDestino = Depends(obtener_proveedor_mapa_destino),
) -> ConsultarMapaAlojamientoUseCase:
    """HU-31: API_GoogleMaps por el mismo puerto del mapa del destino (HU-17)."""
    return ConsultarMapaAlojamientoUseCase(alojamientos, territorios, mapas)

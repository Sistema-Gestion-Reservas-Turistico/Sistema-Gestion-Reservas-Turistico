from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.config import GOOGLE_MAPS_API_KEY, SEGUNDOS_TIMEOUT_GOOGLE_MAPS
from app.domain.interfaces.ruta_transporte import (
    ProveedorMapas,
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.repositories.adapters.estimador_local_proveedor_mapas import (
    EstimadorLocalProveedorMapas,
)
from app.repositories.adapters.google_maps_proveedor_mapas import (
    GoogleMapsProveedorMapas,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
    InMemoryVehiculoRepository,
)
from app.services.use_cases.cargar_rutas_transporte import CargarRutasTransporte
from app.services.use_cases.consultar_mapa_ruta import ConsultarMapaRutaUseCase


@lru_cache
def obtener_repositorio_rutas() -> InMemoryRutaTransporteRepository:
    return InMemoryRutaTransporteRepository()


@lru_cache
def obtener_repositorio_vehiculos() -> InMemoryVehiculoRepository:
    return InMemoryVehiculoRepository()


@lru_cache
def obtener_proveedor_mapas() -> ProveedorMapas:
    if GOOGLE_MAPS_API_KEY:
        return GoogleMapsProveedorMapas(GOOGLE_MAPS_API_KEY, SEGUNDOS_TIMEOUT_GOOGLE_MAPS)
    return EstimadorLocalProveedorMapas()


def obtener_caso_consultar_mapa_ruta(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    mapas: ProveedorMapas = Depends(obtener_proveedor_mapas),
) -> ConsultarMapaRutaUseCase:
    return ConsultarMapaRutaUseCase(rutas, vehiculos, mapas)


def obtener_caso_cargar_rutas_transporte() -> CargarRutasTransporte:
    return CargarRutasTransporte(
        obtener_repositorio_usuarios(),
        obtener_repositorio_vehiculos(),
        obtener_repositorio_rutas(),
    )

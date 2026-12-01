from functools import lru_cache

from fastapi import Depends

from app.config import GOOGLE_MAPS_API_KEY, SEGUNDOS_TIMEOUT_GOOGLE_MAPS
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.repositories.adapters.google_maps_mapa_destino import (
    GoogleMapsMapaDestino,
    MapaDestinoLocal,
)
from app.services.use_cases.consultar_destinos_por_tipo import (
    ConsultarDestinosPorTipoUseCase,
)
from app.services.use_cases.consultar_mapa_destino import ConsultarMapaDestinoUseCase
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.use_cases.cargar_destinos_geograficos import (
    CargarDestinosGeograficosUseCase,
)
from app.services.use_cases.consultar_ubicaciones_dinamicas import (
    ConsultarUbicacionesDinamicasUseCase,
)
from app.services.use_cases.consultar_estructura_territorial import (
    ConsultarEstructuraTerritorialUseCase,
)
from app.services.use_cases.autocompletar_ubicaciones import (
    AutocompletarUbicacionesUseCase,
)
from app.services.use_cases.actualizar_disponibilidad_municipio import (
    ActualizarDisponibilidadMunicipioUseCase,
)
from app.services.use_cases.registrar_coordenadas_destino import (
    RegistrarCoordenadasDestinoUseCase,
)
from app.services.use_cases.consultar_ficha_destino import (
    ConsultarFichaDestinoUseCase,
)
from app.services.use_cases.consultar_avisos_destino import (
    ConsultarAvisosDestinoUseCase,
)
from app.services.use_cases.consultar_destinos_cercanos import (
    ConsultarDestinosCercanosUseCase,
)
from app.services.use_cases.gestionar_destino import (
    ActualizarDestinoUseCase,
    RegistrarDestinoUseCase,
)
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository


@lru_cache
def obtener_repositorio_destinos() -> InMemoryDestinoRepository:
    return InMemoryDestinoRepository()


@lru_cache
def obtener_repositorio_territorios() -> InMemoryTerritorioRepository:
    return InMemoryTerritorioRepository()


def obtener_caso_registrar_coordenadas_destino() -> (
    RegistrarCoordenadasDestinoUseCase
):
    return RegistrarCoordenadasDestinoUseCase(
        obtener_repositorio_destinos(),
        obtener_repositorio_territorios(),
    )


def obtener_caso_consultar_ficha_destino() -> ConsultarFichaDestinoUseCase:
    return ConsultarFichaDestinoUseCase(
        obtener_repositorio_destinos(),
        obtener_repositorio_territorios(),
    )


def obtener_caso_cargar_destinos_geograficos() -> CargarDestinosGeograficosUseCase:
    return CargarDestinosGeograficosUseCase(
        obtener_repositorio_destinos(),
        obtener_repositorio_territorios(),
    )


def obtener_caso_consultar_ubicaciones_dinamicas() -> (
    ConsultarUbicacionesDinamicasUseCase
):
    return ConsultarUbicacionesDinamicasUseCase(
        obtener_repositorio_territorios()
    )


def obtener_caso_consultar_estructura_territorial() -> (
    ConsultarEstructuraTerritorialUseCase
):
    return ConsultarEstructuraTerritorialUseCase(
        obtener_repositorio_territorios()
    )


def obtener_caso_autocompletar_ubicaciones() -> AutocompletarUbicacionesUseCase:
    return AutocompletarUbicacionesUseCase(obtener_repositorio_territorios())


def obtener_caso_actualizar_disponibilidad_municipio() -> (
    ActualizarDisponibilidadMunicipioUseCase
):
    return ActualizarDisponibilidadMunicipioUseCase(
        obtener_repositorio_territorios()
    )


def obtener_caso_consultar_avisos_destino(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
) -> ConsultarAvisosDestinoUseCase:
    return ConsultarAvisosDestinoUseCase(destinos)


def obtener_caso_registrar_destino(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> RegistrarDestinoUseCase:
    return RegistrarDestinoUseCase(destinos, territorios, valores)


def obtener_caso_actualizar_destino(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ActualizarDestinoUseCase:
    return ActualizarDestinoUseCase(destinos, territorios, valores)


def obtener_caso_consultar_destinos_cercanos(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
) -> ConsultarDestinosCercanosUseCase:
    return ConsultarDestinosCercanosUseCase(destinos, territorios)


@lru_cache
def obtener_proveedor_mapa_destino() -> ProveedorMapaDestino:
    """API_GoogleMaps (TEC-05); sin llave configurada se usa el adaptador local."""
    if GOOGLE_MAPS_API_KEY:
        return GoogleMapsMapaDestino(GOOGLE_MAPS_API_KEY, SEGUNDOS_TIMEOUT_GOOGLE_MAPS)
    return MapaDestinoLocal()


def obtener_caso_consultar_mapa_destino(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    mapas: ProveedorMapaDestino = Depends(obtener_proveedor_mapa_destino),
) -> ConsultarMapaDestinoUseCase:
    return ConsultarMapaDestinoUseCase(destinos, mapas)


def obtener_caso_consultar_destinos_por_tipo(
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    territorios: TerritorioRepository = Depends(obtener_repositorio_territorios),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarDestinosPorTipoUseCase:
    return ConsultarDestinosPorTipoUseCase(destinos, territorios, valores)

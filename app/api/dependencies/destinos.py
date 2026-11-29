from functools import lru_cache

from fastapi import Depends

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
from app.domain.interfaces.destino import DestinoRepository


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

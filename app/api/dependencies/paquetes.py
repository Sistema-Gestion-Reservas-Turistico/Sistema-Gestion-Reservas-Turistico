from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.categorias_parametros import (
    obtener_repositorio_categoria_parametro,
)
from app.api.dependencies.destinos import obtener_repositorio_destinos
from app.api.dependencies.transporte_rutas import (
    obtener_repositorio_rutas,
    obtener_repositorio_vehiculos,
)
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import (
    AsignacionAlojamientoRepository,
    DisponibilidadHotelService,
)
from app.config import TASA_IMPUESTO_PAQUETES
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas import TarifaTransporteRepository
from app.domain.interfaces.ruta_transporte import (
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.interfaces.vinculo_transporte import (
    DisponibilidadVehiculoService,
    VinculoTransporteRepository,
)
from app.repositories.adapters.disponibilidad_hotel_interna import (
    DisponibilidadHotelInterna,
)
from app.repositories.adapters.disponibilidad_vehiculo_interna import (
    DisponibilidadVehiculoInterna,
)
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_tarifa_transporte_repository import (
    InMemoryTarifaTransporteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository
from app.repositories.adapters.in_memory_restricciones_categoria_repository import (
    InMemoryRestriccionesCategoriaRepository,
)
from app.domain.interfaces.tarifas_paquete import (
    PlanAlimentacionRepository,
    TarifasPaqueteRepository,
)
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
    InMemoryTarifasPaqueteRepository,
)
from app.api.dependencies.transporte_rutas import obtener_repositorio_documentos_vehiculo
from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia
from app.services.use_cases.registrar_tarifas_paquete import RegistrarTarifasPaqueteUseCase
from app.services.use_cases.cargar_restricciones_demostracion import (
    CargarRestriccionesDemostracion,
)
from app.services.use_cases.consultar_restricciones_categoria import (
    ConsultarRestriccionesCategoriaUseCase,
)
from app.services.use_cases.consultar_distintivos_paquete import (
    ConsultarDistintivosPaqueteUseCase,
)
from app.services.use_cases.consultar_recomendaciones_paquete import (
    ConsultarRecomendacionesPaqueteUseCase,
)
from app.services.use_cases.asignar_vehiculo_paquete_ruta import (
    AsignarVehiculoPaqueteRutaUseCase,
)
from app.services.use_cases.asignar_alojamiento_paquete import (
    AsignarAlojamientoPaqueteUseCase,
)
from app.services.use_cases.cargar_paquetes_demostracion import (
    CargarPaquetesDemostracion,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.cargar_tarifas_demostracion import (
    CargarTarifasDemostracion,
)
from app.services.use_cases.consultar_catalogo_paquetes import (
    ConsultarCatalogoPaquetesUseCase,
)
from app.services.use_cases.estructurar_paquete_turistico import (
    EstructurarPaqueteTuristicoUseCase,
)
from app.services.use_cases.publicar_paquete import PublicarPaqueteUseCase
from app.services.use_cases.vincular_transporte_paquete import (
    VincularTransportePaqueteUseCase,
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


@lru_cache
def obtener_repositorio_vinculos_transporte() -> InMemoryVinculoTransporteRepository:
    return InMemoryVinculoTransporteRepository()


def obtener_disponibilidad_vehiculo(
    vinculos: VinculoTransporteRepository = Depends(
        obtener_repositorio_vinculos_transporte
    ),
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    documentos: DocumentoVehiculoRepository = Depends(obtener_repositorio_documentos_vehiculo),
) -> DisponibilidadVehiculoService:
    """API_INT_DispoVehiculo (se reemplaza en las pruebas)."""
    return DisponibilidadVehiculoInterna(vinculos, vehiculos, documentos, hoy_en_colombia)


def obtener_caso_vincular_transporte(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    vinculos: VinculoTransporteRepository = Depends(
        obtener_repositorio_vinculos_transporte
    ),
    disponibilidad: DisponibilidadVehiculoService = Depends(
        obtener_disponibilidad_vehiculo
    ),
) -> VincularTransportePaqueteUseCase:
    return VincularTransportePaqueteUseCase(
        paquetes, rutas, vehiculos, vinculos, disponibilidad
    )


def obtener_caso_asignar_vehiculo(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    vinculos: VinculoTransporteRepository = Depends(
        obtener_repositorio_vinculos_transporte
    ),
    disponibilidad: DisponibilidadVehiculoService = Depends(
        obtener_disponibilidad_vehiculo
    ),
) -> AsignarVehiculoPaqueteRutaUseCase:
    """HU-25: mismos repositorios que HU-47, para compartir las asignaciones."""
    return AsignarVehiculoPaqueteRutaUseCase(
        paquetes, rutas, vehiculos, vinculos, disponibilidad
    )


@lru_cache
def obtener_repositorio_asignaciones_alojamiento() -> (
    InMemoryAsignacionAlojamientoRepository
):
    return InMemoryAsignacionAlojamientoRepository()


def obtener_disponibilidad_hotel(
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    asignaciones: AsignacionAlojamientoRepository = Depends(
        obtener_repositorio_asignaciones_alojamiento
    ),
) -> DisponibilidadHotelService:
    """API_INT_DispoHotel (se reemplaza en las pruebas)."""
    return DisponibilidadHotelInterna(alojamientos, asignaciones)


def obtener_caso_asignar_alojamiento(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    asignaciones: AsignacionAlojamientoRepository = Depends(
        obtener_repositorio_asignaciones_alojamiento
    ),
    valores: ValoresCategoriaRepository = Depends(
        obtener_repositorio_valores_categoria
    ),
    disponibilidad: DisponibilidadHotelService = Depends(obtener_disponibilidad_hotel),
) -> AsignarAlojamientoPaqueteUseCase:
    return AsignarAlojamientoPaqueteUseCase(
        paquetes, alojamientos, asignaciones, valores, disponibilidad
    )


@lru_cache
def obtener_repositorio_tarifas_transporte() -> InMemoryTarifaTransporteRepository:
    return InMemoryTarifaTransporteRepository()


def obtener_tasa_impuesto_paquetes():
    """Tasa de impuestos de API_INT_CosteoTotal (se reemplaza en las pruebas)."""
    return TASA_IMPUESTO_PAQUETES


# ── NEW-07: tarifas del paquete (las usa también HU-50) ─────────────────


@lru_cache
def obtener_repositorio_tarifas_paquete() -> InMemoryTarifasPaqueteRepository:
    return InMemoryTarifasPaqueteRepository()


@lru_cache
def obtener_repositorio_planes_alimentacion() -> InMemoryPlanAlimentacionRepository:
    return InMemoryPlanAlimentacionRepository()


def obtener_caso_publicar_paquete(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    vinculos: VinculoTransporteRepository = Depends(
        obtener_repositorio_vinculos_transporte
    ),
    asignaciones: AsignacionAlojamientoRepository = Depends(
        obtener_repositorio_asignaciones_alojamiento
    ),
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    tarifas: TarifaTransporteRepository = Depends(obtener_repositorio_tarifas_transporte),
    tasa=Depends(obtener_tasa_impuesto_paquetes),
    tarifas_paquete: TarifasPaqueteRepository = Depends(obtener_repositorio_tarifas_paquete),
) -> PublicarPaqueteUseCase:
    return PublicarPaqueteUseCase(
        paquetes, vinculos, asignaciones, alojamientos, tarifas, tasa, tarifas_paquete
    )


def obtener_caso_cargar_tarifas_demostracion() -> CargarTarifasDemostracion:
    return CargarTarifasDemostracion(obtener_repositorio_tarifas_transporte())


def obtener_caso_consultar_recomendaciones(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
) -> ConsultarRecomendacionesPaqueteUseCase:
    return ConsultarRecomendacionesPaqueteUseCase(paquetes)


def obtener_caso_consultar_distintivos(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarDistintivosPaqueteUseCase:
    return ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores)


@lru_cache
def obtener_repositorio_restricciones() -> InMemoryRestriccionesCategoriaRepository:
    return InMemoryRestriccionesCategoriaRepository()


def obtener_caso_cargar_restricciones_demostracion() -> CargarRestriccionesDemostracion:
    return CargarRestriccionesDemostracion(obtener_repositorio_restricciones())


def obtener_caso_consultar_restricciones(
    restricciones: RestriccionesCategoriaRepository = Depends(obtener_repositorio_restricciones),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarRestriccionesCategoriaUseCase:
    return ConsultarRestriccionesCategoriaUseCase(restricciones, valores)


def obtener_caso_registrar_tarifas(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    vinculos: VinculoTransporteRepository = Depends(obtener_repositorio_vinculos_transporte),
    asignaciones: AsignacionAlojamientoRepository = Depends(
        obtener_repositorio_asignaciones_alojamiento
    ),
    planes: PlanAlimentacionRepository = Depends(obtener_repositorio_planes_alimentacion),
    tarifas: TarifasPaqueteRepository = Depends(obtener_repositorio_tarifas_paquete),
) -> RegistrarTarifasPaqueteUseCase:
    return RegistrarTarifasPaqueteUseCase(paquetes, vinculos, asignaciones, planes, tarifas)

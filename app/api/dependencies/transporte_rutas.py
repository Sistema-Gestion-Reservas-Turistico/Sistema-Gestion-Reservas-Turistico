from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.destinos import obtener_repositorio_destinos
from app.api.dependencies.usuarios import (
    obtener_repositorio_usuarios,
    obtener_servicio_notificacion_correo,
)
from app.api.dependencies.valores_categorias_api import (
    obtener_repositorio_valores_categoria,
)
from collections.abc import Callable
from datetime import datetime

from app.domain.interfaces.viaje_programado import ViajeProgramadoRepository
from app.repositories.adapters.in_memory_viaje_programado_repository import (
    InMemoryViajeProgramadoRepository,
)
from app.services.use_cases.actualizar_estado_vehiculo import (
    ZONA_HORARIA_COLOMBIA,
    ahora_en_colombia,
)
from app.services.use_cases.cargar_viajes_demostracion import CargarViajesDemostracion
from app.services.use_cases.consultar_progreso_trayecto import ConsultarProgresoTrayectoUseCase
from app.config import (
    DIAS_ALERTA_VENCIMIENTO_DOCUMENTOS,
    HORA_SIMULADA_PROGRESO,
    GOOGLE_MAPS_API_KEY,
    SEGUNDOS_TIMEOUT_GOOGLE_MAPS,
)
from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository
from app.repositories.adapters.in_memory_documento_vehiculo_repository import (
    InMemoryDocumentoVehiculoRepository,
)
from app.services.use_cases.enviar_alertas_vencimiento import EnviarAlertasVencimientoUseCase
from app.services.use_cases.registrar_documento_vehiculo import RegistrarDocumentoVehiculoUseCase
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.ruta_transporte import (
    ProveedorMapas,
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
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
from app.services.use_cases.consultar_leyenda_ruta import ConsultarLeyendaRutaUseCase
from app.services.use_cases.consultar_mapa_ruta import ConsultarMapaRutaUseCase
from app.services.use_cases.consultar_paradas_ruta import ConsultarParadasRutaUseCase
from app.services.use_cases.gestionar_ruta_transporte import (
    ActualizarRutaUseCase,
    RegistrarRutaUseCase,
)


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


def obtener_caso_registrar_ruta(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> RegistrarRutaUseCase:
    return RegistrarRutaUseCase(rutas, destinos, valores)


def obtener_caso_actualizar_ruta(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    destinos: DestinoRepository = Depends(obtener_repositorio_destinos),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ActualizarRutaUseCase:
    return ActualizarRutaUseCase(rutas, destinos, valores)


def obtener_caso_consultar_paradas(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
) -> ConsultarParadasRutaUseCase:
    return ConsultarParadasRutaUseCase(rutas)


def obtener_caso_consultar_leyenda(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    valores: ValoresCategoriaRepository = Depends(obtener_repositorio_valores_categoria),
) -> ConsultarLeyendaRutaUseCase:
    return ConsultarLeyendaRutaUseCase(rutas, valores)


# ── HU-24: documentos del vehículo y alertas de vencimiento ─────────────


@lru_cache
def obtener_repositorio_documentos_vehiculo() -> InMemoryDocumentoVehiculoRepository:
    return InMemoryDocumentoVehiculoRepository()


def obtener_caso_registrar_documento(
    vehiculos: VehiculoRepository = Depends(obtener_repositorio_vehiculos),
    documentos: DocumentoVehiculoRepository = Depends(obtener_repositorio_documentos_vehiculo),
) -> RegistrarDocumentoVehiculoUseCase:
    return RegistrarDocumentoVehiculoUseCase(vehiculos, documentos, DIAS_ALERTA_VENCIMIENTO_DOCUMENTOS)


def obtener_caso_enviar_alertas_vencimiento() -> EnviarAlertasVencimientoUseCase:
    """Lo ejecuta la tarea programada del arranque (TEC-08)."""
    return EnviarAlertasVencimientoUseCase(
        obtener_repositorio_documentos_vehiculo(),
        obtener_repositorio_vehiculos(),
        obtener_repositorio_usuarios(),
        obtener_servicio_notificacion_correo(),
        DIAS_ALERTA_VENCIMIENTO_DOCUMENTOS,
    )


# ── HU-30: progreso del trayecto ────────────────────────────────────────


@lru_cache
def obtener_repositorio_viajes() -> InMemoryViajeProgramadoRepository:
    return InMemoryViajeProgramadoRepository()


def obtener_reloj_progreso() -> Callable[[], datetime]:
    """Hora actual de Colombia, o HORA_SIMULADA_PROGRESO si se configuró."""
    if not HORA_SIMULADA_PROGRESO:
        return ahora_en_colombia
    simulada = datetime.fromisoformat(HORA_SIMULADA_PROGRESO).replace(tzinfo=ZONA_HORARIA_COLOMBIA)
    return lambda: simulada


def obtener_caso_consultar_progreso(
    rutas: RutaTransporteRepository = Depends(obtener_repositorio_rutas),
    viajes: ViajeProgramadoRepository = Depends(obtener_repositorio_viajes),
    reloj: Callable[[], datetime] = Depends(obtener_reloj_progreso),
) -> ConsultarProgresoTrayectoUseCase:
    return ConsultarProgresoTrayectoUseCase(rutas, viajes, reloj)


def obtener_caso_cargar_viajes_demostracion() -> CargarViajesDemostracion:
    return CargarViajesDemostracion(obtener_repositorio_viajes())
